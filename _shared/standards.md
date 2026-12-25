---
type: reference
---
# Code standards · review with every implementation

Follow [.editorconfig](../.editorconfig) and the existing component tools. Keep names, comments, tests and engineering Markdown in English. Use descriptive names, explicit units and the smallest abstraction that expresses a real rule. Keep generated files out of manual edits.

## Documentation in code

Document public contracts, non-obvious invariants, units, invalid input, side effects, errors and shape or ordering assumptions. Explain why a decision matters where it is made. Keep examples executable and update comments with behavior. Avoid repeating a statement in a comment. Link the owning guide for setup or a multi-step procedure.

## Python and CNN work

- Use PEP 8, four spaces, `snake_case` functions, `PascalCase` types, typed boundaries and concise module and function docstrings. Document array dimensions, ranges, label mapping, random sources and files written.
- Separate download, split, training, evaluation and export into callable operations. Keep imports free of I/O or training. Use a guarded entry point and explicit paths, seeds and saved configurations. Fail clearly on missing files, inconsistent classes or incompatible weights.
- Prefer readable, deterministic code and small fixtures. Keep notebook steps runnable in order from a fresh kernel if a notebook is submitted. Pin and test an isolated model environment.

## C# and ASP.NET Core

- Keep nullable analysis on. Use idiomatic `PascalCase` types and methods, `camelCase` locals and parameters, explicit dependency lifetimes and asynchronous I/O with cancellation. Use XML `<summary>`, `<param>`, `<returns>` and `<exception>` where they convey the contract.
- Use vertical slices. Start with one feature-named file, for example `Features/ClassifyImage.cs`. If the slice grows, use one feature-named folder for its endpoint, request, validation, handler, response and rules. Keep `Program.cs` for composition and routing. No dependency on another feature's internals.
- Apply DDD to actual invariants such as a valid class index or bounded score. Keep HTTP, file access and runtime-specific tensor operations outside pure rules. Share a type only for a demonstrated shared concept. Avoid speculative layers or a mediator requirement.
- Bound image and inference work. Validate decoded content, dimensions, size and format. Dispose owned streams, image buffers and runtime resources. Never log uploaded bytes, private filenames, secrets or stack traces to clients.

## React, TypeScript, Vite and Oxlint

- Prefer typed function components, named props, hooks with clear ownership and discriminated request states. Use strict TypeScript checks, validate untrusted JSON at the boundary, avoid `any`, unchecked casts and blanket lint suppressions. Keep Oxlint and React hook checks active.
- Co-locate feature components, styles, API access and tests. Use relative same-origin API paths. Keep transport errors distinct from rejected input. Revoke preview URLs and cancel or ignore stale requests.
- Use native labeled controls, keyboard interaction, visible focus, announced loading and error states, useful alternative text and responsive layouts. Use TSDoc for shared types, hooks, adapters and non-obvious effects. Never expose a secret in a client build.

## Delivery and tests

Use one root Dockerfile with isolated build stages. Keep configuration out of code. Use explicit tool and dependency versions, least-privilege jobs and reproducible artifacts. Explain non-obvious workflow conditions, cache boundaries and rollback steps in English. Read [test standards](../tests/CONTEXT.md) before changing any expectation.
