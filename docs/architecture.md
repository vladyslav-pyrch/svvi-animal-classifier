---
type: guide
---
# Application architecture and HTTP boundary

## What exists

[The solution](../Svvi.AnimalClassifier.slnx) includes a single [ASP.NET Core project](../src/backend/Svvi.AnimalClassifier.Api.csproj). [Program.cs](../src/backend/Program.cs) maps a greeting at the root. The [React entry](../src/frontend/src/main.tsx) renders a [Vite example](../src/frontend/src/App.tsx). The starter frontend README describes that template. There is no classifier endpoint or integrated SPA hosting yet.

## Target request path

1. A browser loads the built React app from ASP.NET Core. The user selects an image and submits it to a same-origin API under `/api/`.
2. A feature-named vertical slice checks the multipart request, upload size, decodability, permitted formats and dimensions. Bound resources before expensive operations. Avoid retaining user images.
3. The backend prepares the image and invokes the chosen ONNX graph through ONNX Runtime for C#. The [model handoff](../src/model/docs/export.md) owns tensor semantics and class order. The service can load and validate its model without Python, Kaggle or the training dataset.
4. The slice returns the mapped prediction and documented score. React presents the result or an actionable error. A model score describes that prediction. Test accuracy describes performance across a dataset.

Keep the app small. Feature rules that need no framework should run in unit tests without a web host. The [coding standard](../_shared/standards.md) describes the vertical slice boundary.

## Routing acceptance table

| Request | Expected production behavior |
|---|---|
| Known API operation | The endpoint owns its success or error status and documented response format |
| Bare `/api`, unknown `/api/**`, unsupported API method | An API response with an appropriate non-success status, such as 404 or 405. Never serve `index.html` |
| Existing frontend asset | Serve the built file with its own content type |
| Root or other non-API client navigation, including direct refresh | Fall back to the built `index.html` and allow React to resolve the view |

Test segment boundaries, including a non-API route starting with similar letters. Make the API boundary explicit before SPA fallback. Serve the production UI and API on one origin.

## Decisions for the first feature

Record the concrete method, path, multipart field, supported image formats, byte and pixel limits, status codes, response examples, score range and error schema here when agreed. Derive tests and TypeScript types from the same boundary. Keep deployment assumptions in the [deployment guide](deployment.md).
