---
type: guide
---
# Local environment and starter applications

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

## Run the two starters

Start a separate terminal for each command.

```powershell
dotnet run --project src/backend --launch-profile http
```

The [HTTP launch profile](../src/backend/Properties/launchSettings.json) supplies the local URL. Open the root to check the greeting.

```powershell
npm --prefix src/frontend run dev
```

Open the URL Vite prints. The current development setup runs independently of the API. Document proxy settings or integrated hosting here when implemented. For port conflicts use the actual listening URLs from the logs.

## Configuration ownership

- The [model guide](../src/model/docs/README.md) owns Python training dependencies, dataset access and run commands. Its interpreter may differ from the workspace tools.
- Keep credentials in local or CI secret stores. Document the names, purposes, defaults, required scopes and failure behavior of configured variables here as they are introduced. Never include secret values or screenshots showing them.
- Use the [deployment guide](deployment.md) for image and Azure prerequisites. Introduce release-specific requirements only after testing them.
