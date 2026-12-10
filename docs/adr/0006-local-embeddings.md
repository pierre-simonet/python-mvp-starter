# 0006 — Optional local embeddings (Ollama + bge-m3)

- Status: accepted
- Date: 2026-12-10

## Context

Claude has no embeddings endpoint. Semantic search is sometimes worth it; full text and trigrams cover most MVPs.

## Decision

- Optional: `uv run poe embeddings-up` runs Ollama with `bge-m3` (multilingual, 1024 dimensions) in Docker on 127.0.0.1:11434. No key, data stays on the machine.
- `/slice` § 4 brings the port, a standard-library HTTP adapter with an injectable transport, and its tests (`templates/embeddings/`). Without `EMBEDDINGS_URL`, an `UnavailableEmbedder` stands in and search falls back to full text.
- A provider key (Voyage AI, say) is the alternative: the same port, another adapter.

## Consequences

- About 1.2 GB downloaded once; CPU inference, a few tens of milliseconds per call.
