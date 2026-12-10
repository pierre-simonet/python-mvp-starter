---
paths:
  - "**/*.ts"
  - "**/*.mts"
  - "**/*.cts"
  - "**/*.tsx"
---

# TypeScript style and typing

## Typing

- No `any`. Unknown data is `unknown`, then narrowed with a type guard or a zod schema.
- No non-null assertion `!`. No `as` unless a check justifies it, with a comment.
- No `// @ts-ignore`. A `// @ts-expect-error` only with the reason on the same line.
- Exported functions have explicit return types.
- Discriminated unions for states (`{ kind: "ok"; … } | { kind: "error"; … }`), and an exhaustive `switch` ending with a `never` check.
- `satisfies` to check a constant without widening its type.
- Optional parameters: with `exactOptionalPropertyTypes`, `field?: T` rejects an explicit `undefined`; write `field?: T | undefined` when that is intended.

## Errors

- Expected business errors: returned as values (a `Result` discriminated union) rather than thrown.
- Exceptions are for the unexpected only, always instances of `Error` (or of a subclass named after the problem), with `cause` to keep the origin.
- Never an empty `catch`, nor a `catch` that swallows the error without logging or rethrowing it.

## Async

- Every promise is awaited, returned, or handled with `.catch()`. No floating promises.
- No `async` function passed where a synchronous callback is expected (`forEach`, listeners).
- `Promise.all` for independent operations; `for … of` with `await` when order matters.

## Code

- `===` and `!==` only.
- `const` by default, `let` only when the variable is reassigned.
- Dynamic keys from outside: `Map` or `Object.create(null)`, never an object literal `{}`.
- No `console.log` in application code: diagnostics go through `console.error` (stdout may be reserved for a protocol, such as MCP over stdio).
- Short functions, early returns rather than nesting. English names, `camelCase` for values, `PascalCase` for types.
- No class when types and functions are enough.
- Comments only explain a "why", never repeat the code.
