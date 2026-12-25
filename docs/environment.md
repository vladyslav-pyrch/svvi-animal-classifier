---
type: guide
---
# Local environment and inference API

By **Vladyslav Pyrch**

Run commands from the repository root. The current [project](../src/backend/Svvi.AnimalClassifier.Api.csproj) targets `net11.0`. Use a compatible .NET SDK, Node.js and npm for the [locked frontend](../src/frontend/package-lock.json), and Python 3.10+ for the standard-library ICM tools. Use `npm.cmd` on Windows if the shell blocks the PowerShell shim.

## Check a checkout

```powershell
dotnet --version
node --version
npm --version
python --version
npm --prefix src/frontend ci
```

`npm ci` replaces installed packages in that frontend directory. The [verification guide](../_shared/verification.md) lists the build and lint commands. No cloud account, Kaggle credentials or training data are required for these checks.

## Run the integrated application

Use .NET 11, Node.js 24 and the dependencies installed above. The integrated build serves React and the classifier on the same origin. Build the client once before starting the development host.

```powershell
npm --prefix src/frontend run build
dotnet run --project src/backend --launch-profile http
```

The [HTTP launch profile](../src/backend/Properties/launchSettings.json) serves the app at [localhost:5296](http://localhost:5296). Try an example or upload a file and select **Classify photo**. The reviewed graph and manifest are included by the project. Missing or modified bundle files prevent startup. No Python runtime is needed to classify an image.

From a second PowerShell 7 terminal at the repository root, send a synthetic portrait through the [classification endpoint](architecture.md).

```powershell
$form = @{ image = Get-Item tests/fixtures/flip-v1/portrait.png }
Invoke-RestMethod -Method Post -Uri http://localhost:5296/api/classify -Form $form
```

Expect key `farfalla`, index 3 and a score near 0.945713. Substitute a JPEG or PNG to try another image. The [parity guide](../src/model/docs/export.md) explains the portable .NET tests, full private test set and optional loopback checks. The `SVVI_PARITY_DATA` directory and `SVVI_PARITY_PORT` are test-only overrides. Both default to unset.

## Edit the UI with live reload

Keep the API running with the HTTP profile. In a separate terminal start Vite.

```powershell
npm --prefix src/frontend run dev
```

Open the URL Vite prints. The [development proxy](../src/frontend/vite.config.ts) forwards the `/api` segment to port 5296. If the HTTP profile changes, update the proxy target too. Production requests stay on the ASP.NET origin.

## Publish without Docker

After `npm ci` in the frontend, run these from the repository root.

```powershell
dotnet publish src/backend -c Release -o src/backend/bin/ui-test
dotnet src/backend/bin/ui-test/Svvi.AnimalClassifier.Api.dll --urls http://127.0.0.1:5128
```

The publish target runs the Vite build. Output includes `wwwroot/index.html`, browser assets, local example photos and a separate `model/` directory. For isolated tests stop this server first or set `SVVI_UI_PORT=5128` so the [browser suite](../src/frontend/README.md) connects to it. See [Docker packaging](deployment.md) for a single-command build in an isolated environment.

## Cloud delivery prerequisites

The live deployment uses Linux AMD64, the existing root Dockerfile and an Azure subscription with access to the selected region. Local rollout uses Azure CLI, Bicep, Python 3.10+ and Docker. Provisioning needs permission to register providers, create the dedicated group, deploy resources and assign roles. Configuring Actions uses PowerShell 7.3+ and GitHub CLI signed in as a repository administrator. See the [deployment runbook](deployment.md) for the setup sequence and cleanup.

| Setting | Owner and meaning |
|---|---|
| `AZURE_CLIENT_ID` | Client ID of the federated deployment identity. Leaving this repository variable empty disables deployment while keeping CI enabled |
| `AZURE_TENANT_ID` and `AZURE_SUBSCRIPTION_ID` | Azure directory and subscription selected for Actions sign-in |
| `AZURE_REGISTRY` | Registry resource name. The workflow adds `.azurecr.io` |
| `AZURE_RESOURCE_GROUP` and `AZURE_LOCATION` | Dedicated group and Azure region code, shared with the environment |
| `CONTAINER_APP_REVISION` | Set automatically by Azure. The server reports it in readiness responses |
| `SVVI_APP_HOST` | Optional public FaunaLens hostname for browser verification. Use it without `SVVI_UI_PORT` |
| `SVVI_SCREENSHOTS` | Optional absolute path for browser evidence. Save only public examples |

The first six names are repository variables. No registry admin password or client secret is needed. A missing target, rejected federation or failed image check must stop a configured deployment.

## Configuration ownership

- The [model guide](../src/model/docs/README.md) owns Python training dependencies, dataset access and run commands. Its interpreter may differ from the workspace tools.
- Keep credentials in local or CI secret stores. Document the names, purposes, defaults, required scopes and failure behavior of configured variables here as they are introduced. Never include secret values or screenshots showing them.
- Use the [deployment guide](deployment.md) for image and Azure prerequisites. Introduce release-specific requirements only after testing them.
