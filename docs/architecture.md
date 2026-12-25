---
type: guide
---
# Application architecture and HTTP boundary

By **Vladyslav Pyrch**

## Running inference

The [ASP.NET Core host](../src/backend/Program.cs) loads one verified CPU session before accepting requests. The [ClassifyImage slice](../src/backend/Features/ClassifyImage/ClassifyImage.cs) accepts a single multipart file. The decoder bounds the work, reads stored pixels and converts them to the same RGB tensor as the training pipeline. The [classifier](../src/backend/Features/ClassifyImage/AnimalClassifier.cs) runs ONNX Runtime, checks the distribution and maps the first maximum through the approved class list. The [model guide](../src/model/docs/export.md) owns the tensor specification, label order, model identity and numerical evidence.

The published service needs no Python, Kaggle access or training dataset. It allows two concurrent classifications and four waiting requests. ASP.NET may buffer uploads to temporary storage during a request. The application stores no uploaded images after the request and uses no client filename as a path. Cancellation is checked during reading, resizing and inference.

## POST /api/classify

Send `multipart/form-data` with exactly one file field named `image`. JPEG and PNG are recognized by content. The file limit is 8 MiB, with up to 64 KiB more for multipart framing. Each dimension may be at most 8,192 pixels and the image may contain at most 16,777,216 pixels. The server reads stored orientation and discards alpha without compositing.

A successful request returns HTTP 200 and JSON. This response came from the [synthetic portrait](../tests/fixtures/flip-v1/portrait.png) posted to the published Linux API.

```json
{
  "index": 3,
  "key": "farfalla",
  "label": "butterfly",
  "score": 0.94571304,
  "scores": [
    0.0008086377, 9.492496e-05, 0.00016282011, 0.94571304, 0.023241717,
    0.0004899414, 6.9717566e-06, 5.968084e-06, 0.02713507, 0.0023408907
  ]
}
```

`index` is zero-based. `key` is the stable Italian class key. `label` is the English display label. `score` equals `scores[index]`. All ten softmax values are in [0,1] and sum to approximately one. Display the winning score for this input separately from the model's overall test accuracy. Synthetic patterns test the software path and carry no animal ground truth.

| Status | Meaning |
|---|---|
| 400 | Empty, duplicate or wrong file field, malformed form or incomplete image |
| 413 | Request, file or decoded dimensions exceed limits |
| 415 | Wrong request media type or unsupported image content |
| 429 | Concurrency queue is full |
| 500 | The inference engine failed or returned an invalid distribution |

Handler errors use `application/problem+json` with `status` and `title`. For example, an unrecognized file returns 415 with title `Expected JPEG or PNG.` Clients must also handle empty error bodies from routing, server request limits and rate limiting.

## Readiness and release checks

ASP.NET loads the approved manifest and model before it opens the port. The readiness probe uses `GET /api/ready` to identify the process answering a request. Azure supplies `CONTAINER_APP_REVISION`, with `local` as the fallback outside Container Apps. This endpoint neither accepts a photo nor runs the network. The [release smoke test](../delivery/smoke.py) separately uploads a synthetic portrait and compares the ten scores with the [Keras reference](../tests/fixtures/flip-v1/cases.json). The [deployment guide](deployment.md) explains how traffic reaches a verified revision.

## React client and routing

The [React feature](../src/frontend/src/classify/ClassifyPhoto.tsx) keeps the chosen file in memory for preview or retry. Choosing a local file does not send it. **Classify photo** submits the bytes under `image` with a generic filename. Selecting an example loads its JPEG from the same origin and submits it immediately. Captions describe the source photos. Predicted labels always come from the API.

The [response parser](../src/frontend/src/classify/api.ts) checks ten bounded probabilities, their sum, the first winning index and the exact label map. The model's original index order is preserved for lookup. A separate sorted list drives the top three and expanded score display. One abort controller spans example loading and classification. Replacement, cancellation and unmount abort outstanding work and suppress late updates. Preview object URLs are revoked when their file is replaced or removed.

| Request | Current behavior |
|---|---|
| `GET /api/ready` | 200 after startup, with `revision` and `manifestSha256`. Responses set `Cache-Control: no-store` |
| `POST /api/classify` | Existing inference endpoint |
| `GET /api/classify` | 405 |
| Bare `/api` and unknown API routes | 404 without a client page |
| Existing file such as `/examples/dog.jpg` | Static file with its own MIME type |
| `GET /`, `/classify/new` and `/apiary` | React entry page, including a direct refresh |
| Missing file such as `/assets/missing.js` or `/model/model.onnx` | 404 |

[Program.cs](../src/backend/Program.cs) checks the API path segment before handling static files. Only GET and HEAD outside that segment can reach the SPA. The static provider is rooted in published `wwwroot`, or the local Vite `dist` directory in Development. Missing extensionless client paths use the entry page. In development the JSON endpoint also works before the first local UI build. The [publish target](../src/backend/Svvi.AnimalClassifier.Api.csproj) requires an actual entry page.
