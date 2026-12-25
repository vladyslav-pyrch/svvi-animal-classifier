import { defineConfig } from '@playwright/test'

// Use a published ASP.NET app by default. CI points the same tests at the loopback container.
const port = process.env.SVVI_UI_PORT ?? '5128'
if (!/^\d+$/.test(port)) throw new Error('SVVI_UI_PORT must be a local port number')
// Remote checks send the synthetic portrait to our public Container Apps origin.
const host = process.env.SVVI_APP_HOST
if (host && (process.env.SVVI_UI_PORT || !/^ca-faunalens\.[a-z0-9-]+\.[a-z0-9]+\.azurecontainerapps\.io$/.test(host))) {
  throw new Error('Use either SVVI_UI_PORT or a FaunaLens Container Apps hostname')
}
const baseURL = host ? `https://${host}` : `http://127.0.0.1:${port}`

export default defineConfig({
  testDir: './e2e',
  workers: 1,
  use: { baseURL, viewport: { width: 1440, height: 900 }, trace: 'retain-on-failure' },
  webServer: host || process.env.SVVI_UI_PORT ? undefined : {
    command: `dotnet publish ../backend -c Release -o ../backend/bin/ui-test && cd ../backend/bin/ui-test && dotnet Svvi.AnimalClassifier.Api.dll --urls ${baseURL}`,
    url: baseURL,
    timeout: 120_000,
  },
})
