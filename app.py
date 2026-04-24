import json
import re
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.request import urlopen, Request
from urllib.parse import quote, urlencode
from urllib.error import URLError

KIWIX_URL = "http://localhost:8080"
OLLAMA_URL = "http://localhost:11434"
OLLAMA_MODEL = "phi3:mini"
MAX_CONTEXT_CHARS = 3000

class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text = []
        self.skip = False
        self.skip_tags = {"script", "style", "nav", "header", "footer", "noscript"}

    def handle_starttag(self, tag, attrs):
        if tag in self.skip_tags:
            self.skip = True

    def handle_endtag(self, tag):
        if tag in self.skip_tags:
            self.skip = False
        if tag in ("p", "div", "li", "h1", "h2", "h3", "h4", "br", "tr"):
            self.text.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.text.append(data.strip())

    def get_text(self):
        raw = " ".join(self.text)
        raw = re.sub(r'\n\s*\n', '\n\n', raw)
        raw = re.sub(r' +', ' ', raw)
        return raw.strip()


def fetch_url(url):
    try:
        req = Request(url, headers={"User-Agent": "KnowledgeBox/1.0"})
        with urlopen(req, timeout=15) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except URLError as e:
        print(f"Error fetching {url}: {e}")
        return None


def search_kiwix(query, limit=5):
    params = urlencode({"pattern": query, "pageLength": limit, "format": "xml"})
    url = f"{KIWIX_URL}/search?{params}"
    xml_text = fetch_url(url)
    if not xml_text:
        return []

    results = []
    try:
        # Try parsing as XML first
        root = ET.fromstring(xml_text)
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        for entry in root.findall(".//atom:entry", ns):
            title_el = entry.find("atom:title", ns)
            link_el = entry.find("atom:link", ns)
            if title_el is not None and link_el is not None:
                title = title_el.text or ""
                href = link_el.get("href", "")
                results.append({"title": title, "url": href})
    except ET.ParseError:
        # Fallback: parse as HTML and extract links
        link_pattern = re.compile(r'href="(/content/[^"]+)"[^>]*>([^<]+)<')
        for match in link_pattern.finditer(xml_text):
            href, title = match.group(1), match.group(2)
            results.append({"title": title.strip(), "url": href})

    return results[:limit]


def fetch_article_text(path):
    if path.startswith("/"):
        url = f"{KIWIX_URL}{path}"
    else:
        url = f"{KIWIX_URL}/{path}"

    html = fetch_url(url)
    if not html:
        return ""

    extractor = TextExtractor()
    extractor.feed(html)
    return extractor.get_text()


def ask_ollama(question, context):
    prompt = f"""You are a helpful offline knowledge assistant. Answer the user's question based ONLY on the provided reference text. If the reference text doesn't contain enough information, say so clearly. Keep your answer concise and practical.

REFERENCE TEXT:
{context[:MAX_CONTEXT_CHARS]}

USER QUESTION: {question}

ANSWER:"""

    payload = json.dumps({
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.3, "num_predict": 500}
    })

    try:
        req = Request(
            f"{OLLAMA_URL}/api/generate",
            data=payload.encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urlopen(req, timeout=120) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            return result.get("response", "No response from model.")
    except URLError as e:
        return f"Error connecting to Ollama: {e}"


def process_question(question):
    print(f"\n--- Question: {question}")

    # Step 1: Search Kiwix
    results = search_kiwix(question, limit=3)
    if not results:
        # Fallback to Ollama general knowledge
        answer = ask_ollama(question, "No reference articles found in the offline library.")
        return {
            "answer": answer,
            "sources": [],
            "note": "No matching articles found in offline library. Answer is from AI general knowledge."
        }

    # Step 2: Fetch top articles text
    combined_text = ""
    sources = []
    for r in results:
        text = fetch_article_text(r["url"])
        if text:
            combined_text += f"\n\n=== {r['title']} ===\n{text}"
            sources.append({"title": r["title"], "url": r["url"]})
            if len(combined_text) > MAX_CONTEXT_CHARS:
                break

    # Step 3: Ask Ollama with context
    answer = ask_ollama(question, combined_text)

    return {
        "answer": answer,
        "sources": sources,
        "note": "Answer based on offline library content."
    }


class ChatHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/" or self.path == "/index.html":
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            with open("index.html", "rb") as f:
                self.wfile.write(f.read())
        elif self.path == "/health":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok"}).encode())
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        if self.path == "/ask":
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length).decode("utf-8")
            try:
                data = json.loads(body)
                question = data.get("question", "").strip()
            except (json.JSONDecodeError, AttributeError):
                question = ""

            if not question:
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": "No question provided"}).encode())
                return

            result = process_question(question)

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(result).encode())
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        print(f"[HTTP] {args[0]}" if args else "")


if __name__ == "__main__":
    port = 5000
    print(f"KnowledgeBox starting on port {port}")
    print(f"Kiwix: {KIWIX_URL}")
    print(f"Ollama: {OLLAMA_URL} ({OLLAMA_MODEL})")
    print(f"Open http://localhost:{port} in your browser")
    print("---")
    server = HTTPServer(("0.0.0.0", port), ChatHandler)
    server.serve_forever()
