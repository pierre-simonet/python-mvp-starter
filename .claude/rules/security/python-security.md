---
paths:
  - "**/*.py"
---

# Python security

Summarized in our own words, inspired by the SecureCodeWarrior rules (`backend.md` and the language files): https://github.com/SecureCodeWarrior/ai-security-rules. That repository has no license and forbids commercial use without agreement: do not copy its files. ruff's `S` (bandit) rules check part of this list on every edit.

## General

- Validate every external input at the boundary with Pydantic: type, length, format, closed list of values. Request bodies are strict (`extra="forbid"`).
- No secret in code or committed config: environment variables, read once at startup (`config.py`), never logged. The agent never reads `.env`.
- Errors returned to a client reveal no path, stack trace, SQL or data: the middleware turns the unexpected into a generic 500 and logs the details.
- Log identifiers and closed values, never a whole object: the logger redacts tokens, cookies and keys, and keeps only the first line of an exception message.

## Execution and deserialization

- Never `eval`, `exec`, `pickle`/`marshal` on outside data, `yaml.load` without `SafeLoader`.
- `subprocess` with an argument list, never `shell=True` with input.
- Regular expressions on input: no nested quantifiers, a bounded input length (ReDoS).
- `json.loads` on bounded input only.

## Objects

- Never `**request.model_dump()` into a domain object or an ORM row: map field by field (mass assignment).
- Dynamic keys from outside: a dict built field by field, never `setattr` from input.

## Files

- A path built from input: `(base / name).resolve()`, then `resolved.is_relative_to(base.resolve())`. Never `str.startswith` (`/data` vs `/data-secret`).
- Never write to a file name a user chose: `uuid.uuid4().hex`.

## Secrets and cryptography

- Tokens: `secrets.token_urlsafe()`, never `random`.
- Passwords: `hashlib.scrypt` or Argon2, never a plain hash.
- Encryption: an authenticated mode (AES-GCM), never ECB or CBC alone.
- Comparing secrets: `hmac.compare_digest`, never `==`.

## Network and SQL

- Outgoing calls: a timeout every time, an allowlist of destinations; a URL a user supplies is checked against SSRF (scheme, host, private ranges).
- SQL through SQLAlchemy Core or `text()` with bound parameters, never string formatting. A `LIMIT` on every query a user can trigger.

## Dependencies

- `uv add`, then `uv audit`. uv only installs versions published at least 24 h ago (`exclude-newer`).
