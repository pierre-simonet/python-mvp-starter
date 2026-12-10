---
paths:
  - "**/*.ts"
  - "**/*.mts"
  - "**/*.cts"
  - "**/*.tsx"
---

# TypeScript and Node security

Summarized in our own words, inspired by the SecureCodeWarrior rules (`backend.md` and `language-specific/javascript.md`): https://github.com/SecureCodeWarrior/ai-security-rules. That repository has no license and forbids commercial use without agreement: do not copy its files.

## General

- Validate every external input at the boundaries with zod: type, length, format, closed list of values.
- No secret in code or in committed config: environment variables, read once at startup.
- Errors returned to the user reveal no path, no stack trace, no sensitive data. The details go to the logs.
- Before logging an object, explicitly remove sensitive fields (tokens, personal data): never `JSON.stringify(wholeObject)`.

## Execution

- Never `eval`, `new Function`, nor `setTimeout`/`setInterval` with a string.
- `child_process`: `execFile` or `spawn` with an argument list, without `shell: true` on external input.

## Untrusted objects and data

- Dynamic keys from outside: `Map` or `Object.create(null)`, never `{}` (prototype pollution through `__proto__`).
- No home-made deep merge that does not filter `__proto__`, `constructor` and `prototype`.
- No `Object.assign(target, input)` nor `{ ...input }` into a domain or sensitive object: copy field by field, or go through a zod schema (mass assignment).
- Iterate over an object with `Object.keys` or `Object.entries`.
- Regular expressions applied to input: no nested quantifiers (`(a+)+`), and a bounded input length (ReDoS).
- Deserialization: `JSON.parse` only, on input of bounded size; no library that recreates arbitrary functions or types.

## Files

- A path built from input: `path.resolve(base, input)`, then check that `path.relative(base, resolved)` does not start with `..` and is not absolute. A plain `startsWith(base)` can be bypassed (`/data` versus `/data-secret`).
- Never write to a file name supplied by the user: use `crypto.randomUUID()`.

## Secrets and cryptography

- Identifiers and tokens: `crypto.randomUUID()` or `crypto.getRandomValues()`, never `Math.random()`.
- Passwords: `crypto.scrypt` (or Argon2), never a plain SHA-256 or MD5 hash.
- Encryption: an authenticated mode (`aes-256-gcm`), never CBC, ECB or CTR alone.
- Comparing two secrets: `crypto.timingSafeEqual`, never `===`.

## Network and SQL

- Outgoing requests: an allowlist of destinations, a timeout every time. A user-supplied URL is validated (scheme, host, private IPs rejected) against SSRF.
- SQL: parameterized queries (`db.query(sql, [value])`) or the query builder's methods, never a template literal. A `LIMIT` on every query exposed to the user.

## Dependencies

- `pnpm audit` after each addition. pnpm only installs versions published at least 24 h ago, and only the packages listed in `pnpm-workspace.yaml` run their install scripts.
