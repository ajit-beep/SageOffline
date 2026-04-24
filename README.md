# SageOffline

An offline AI assistant that answers questions from a local knowledge base.
No internet. No cloud. No API costs. Runs on a phone.

## What it does
- Takes a question from the user
- Searches local knowledge base (Wikipedia, Medical, Science, Books)
- Sends relevant content to a local LLM as context
- Returns an AI answer grounded in actual library content

## Tech Stack
- **LLM**: Ollama + Phi-3 Mini (runs locally)
- **Knowledge Base**: Kiwix + ZIM files (~26GB)
  - Wikipedia Medical
  - English Wikibooks
  - Gutenberg Medical ebooks
  - Gutenberg Science ebooks
- **Backend**: Pure Python (no external dependencies)
- **Frontend**: HTML + JavaScript
- **Hardware**: Samsung Galaxy S24 Ultra (Android + Termux)

## Why this exists
Most AI tools require internet and send your data to the cloud.
SageOffline works anywhere — rural clinics, remote fields,
low connectivity regions, or simply when you want privacy.

## Status
- [x] Kiwix serving ZIM files locally
- [x] Ollama running Phi-3 Mini
- [x] RAG pipeline connecting search to LLM
- [x] Basic chat frontend
- [ ] Auto-start on boot
- [ ] Wi-Fi hotspot access for other devices
- [ ] Expanded knowledge base (Technology, Agriculture)

## Setup
Coming soon.

## Use Cases
- Medical reference in low connectivity areas
- Offline research assistant
- Privacy-first AI — your data never leaves your device