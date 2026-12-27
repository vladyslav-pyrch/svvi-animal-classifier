# FaunaLens · React animal classifier

By **Vladyslav Pyrch**

## Use the app

Select **Choose photo** or drop one JPEG or PNG onto the upload panel. The browser previews the file locally. **Classify photo** submits the image. Choose a gallery example to try the same service immediately. The display shows the top match, three ranked scores and an option to see all ten. The model always picks one of its known classes, including for unfamiliar subjects. **How it works** reports the [deep160 test accuracy](../model/docs/resolution.md) of 74.94% across 2,618 test photos. Gallery images and individual confidence scores are separate from that measurement.

Replace an image, remove it or cancel a pending request to dismiss its results. A failed request keeps the preview so you can retry. If your file is rejected for its size or format, replace it. The [API guide](../../docs/architecture.md) specifies supported dimensions and error statuses.

## Develop and verify

Use Node 24, npm and .NET 11. From the repository root run `npm --prefix src/frontend ci`. Start the API with `dotnet run --project src/backend --launch-profile http`, then run `npm --prefix src/frontend run dev` in another terminal. Vite proxies `/api` to the development host. See the [environment guide](../../docs/environment.md) for running the integrated build.

Run the following checks from this frontend directory.

```powershell
npm run lint
npm test
npm run build
npx playwright install chromium --only-shell
npm run test:e2e
```

Vitest runs the [interaction suite](src/App.test.tsx) and [response checks](src/classify/api.test.ts) in jsdom. The contract test reads the [model manifest](../model/bundles/deep160-v1/manifest.json) to verify all ten labels and positions. The browser never loads the model or Keras dependencies.

[Playwright](playwright.config.ts) normally publishes and starts ASP.NET on loopback port 5128, then stops it after testing. Set `SVVI_UI_PORT` to a local container port to target an existing instance. For the live deployment, clear `SVVI_UI_PORT` and set `SVVI_APP_HOST` to the public FaunaLens hostname without a scheme. This sends the synthetic portrait and gallery examples to Azure. The [browser tests](e2e/classifier.spec.ts) post the portable portrait, run all ten examples and check narrow viewports. Set `SVVI_SCREENSHOTS` to an absolute directory to save desktop and mobile captures of the public samples. Use only these samples for shareable evidence.

## Source and assets

- [ClassifyPhoto](src/classify/ClassifyPhoto.tsx) owns file selection and the request lifecycle. [api.ts](src/classify/api.ts) handles multipart requests and response validation. [App](src/App.tsx) contains the help and credit dialogs.
- [Animal metadata and photo credits](src/classify/animals.json) record the source page, author and license for each Wikimedia Commons example. Keep the credits with the [local JPEG thumbnails](public/examples/). CSS frames them for the gallery. The source bytes sent to the server are unchanged. These examples demonstrate the interface and are excluded from model evaluation.
- The elephant banner was generated for this app with OpenAI image generation and encoded as WebP. The paw logo is an original SVG. DM Sans and Fraunces are served locally through Fontsource. The controls use Lucide icons.
- The [root Dockerfile](../../Dockerfile) builds the same production UI as `npm run build`. Rebuild after changing an asset or the API contract and rerun the [container checks](../../docs/deployment.md).
