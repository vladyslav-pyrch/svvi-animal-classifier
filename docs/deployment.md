---
type: guide
---
# Packaging and cloud deployment

By **Vladyslav Pyrch**

The [root Dockerfile](../Dockerfile) packages the React client, ASP.NET Core API and approved [ONNX bundle](../src/model/docs/export.md) into one local Linux image. The [workflow](../.github/workflows/ci.yml) tests the combined image and uses Azure Container Registry (ACR) to deliver it to Azure Container Apps. The app pulls by digest. No training data or persistent upload storage is required.

## Current local build

The local Linux AMD64 build uses `deep160-v1`. Its [manifest](../src/model/bundles/deep160-v1/manifest.json) identifies the graph and 160 × 160 input. The Docker context permits only this model pair. On 27 December 2026 the container ran as UID 1654, passed all five Chromium scenarios and returned butterfly at 99.75% for the [current synthetic portrait](../tests/fixtures/deep160-v1/portrait.png). Comparison with Keras covered every test image and all ten scores. The [parity guide](../src/model/docs/export.md) records the measurements.

The exam screenshots and Azure evidence for `2bb5b1f` describe the older `flip-v1` deployment. This change has been verified locally. Release it through the tested-image workflow and record the serving revision and digest before attributing the new accuracy to Azure. For a rollback, run the smoke test and browser suite from the revision corresponding to the restored image. Each version has its own synthetic input and reference scores.

## First verified Azure release

On 25 December 2026 at 19:32 UTC the [public application](https://ca-faunalens.icypebble-9ee46b07.austriaeast.azurecontainerapps.io) and [direct revision](https://ca-faunalens--r9e534ba3d295.icypebble-9ee46b07.austriaeast.azurecontainerapps.io) both served the original `flip-v1` application and classified its synthetic portrait as butterfly at 94.57%. The initial release used a manual push from the tested working tree based on `c44b0c9`. It had no previous revision.

| Azure observation | Value |
|---|---|
| Resource group and region | `rg-svvi-faunalens` in Austria East |
| Environment and app | `cae-faunalens` and `ca-faunalens` |
| Traffic at verification | 100% pinned to `ca-faunalens--r9e534ba3d295` |
| Registry reference | `acrsvvidilp7zoxgoyj4.azurecr.io/faunalens@sha256:9e534ba3d29587f4363a726cd3a144970a8a96b929d250d747134cee1c1341c4` |
| Runtime | External HTTPS to port 8080, 0.5 CPU, 1 GiB RAM, 0–1 replicas per revision |

Use the Azure traffic and image commands below to identify the current release. A new successful deployment changes the serving revision.

## Build and run

From the repository root, with Docker running in Linux container mode, use the following commands. No local Node, Python or .NET installation is needed for this path.

```powershell
docker build -t svvi-classifier:ui .
docker run --rm -p 127.0.0.1:8080:8080 svvi-classifier:ui
```

Open [the local app](http://127.0.0.1:8080). Select an example and check the returned class and scores. The host listens on port 8080 inside the container. Stop it with Ctrl+C.

The Node stage installs locked dependencies and builds TypeScript and Vite. Its type check uses the class manifest. The SDK stage publishes for its current Linux runtime, taking the compiled UI from `/ui/dist` via `FrontendDist`. The final non-root ASP.NET stage receives only publish output. The [build context](../.dockerignore) allows the required source and model files and excludes local data, virtual environments, run histories, screenshots and secrets. Keep the two runtime files outside the public web root. No user uploads need a persistent volume.

## Verify the candidate

The [CI workflow](../.github/workflows/ci.yml) runs frontend tests and builds the image. Its Chromium suite checks keyboard operation, small screens, every gallery upload, server error recovery, static content and API routing against that container. For a local repeat, install the browser as described in the [client guide](../src/frontend/README.md). Leave the container running and use a second terminal.

```powershell
$env:SVVI_UI_PORT = '8080'
npm --prefix src/frontend run test:e2e
Remove-Item Env:SVVI_UI_PORT
```

Run the [real-image parity check](../src/model/docs/export.md) with `SVVI_PARITY_PORT` set to the same loopback port and the private reference set available. In local Linux x64 testing all 2,618 test images and 15 synthetic fixtures matched the selected model within the original limits. Keep cloud readiness and the live revision check separate from these local results.

## Set up the Azure resources

Use a **dedicated** resource group. The [foundation template](../delivery/foundation.bicep) creates a Basic registry, a standard workload profiles environment with only Consumption compute, two managed identities and four scoped role assignments. Use the same region for the group and resources. The registry continues to incur charges when the application scales to zero. No Log Analytics workspace is provisioned. Check your subscription policy, regional availability and [prerequisites](environment.md) first.

The following PowerShell example reproduces the setup for this repository. Run the group creation only for a new target. For an existing target verify its owner and contents before deploying changes. Use `az account show` to confirm the subscription. Allow initial provider registration and role propagation to finish.

```powershell
az login
$group = 'rg-svvi-faunalens'
$location = 'austriaeast'
foreach ($provider in 'Microsoft.App','Microsoft.ContainerRegistry','Microsoft.ManagedIdentity') {
    az provider register --namespace $provider --wait
}
az group create --name $group --location $location --tags project=svvi-animal-classifier
$repo = gh api repos/vladyslav-pyrch/svvi-animal-classifier | ConvertFrom-Json
$subject = "repo:$($repo.owner.login)@$($repo.owner.id)/$($repo.name)@$($repo.id):ref:refs/heads/main"
az deployment group create --resource-group $group --name faunalens-foundation --template-file delivery/foundation.bicep --parameters "githubSubject=$subject"
./delivery/configure-github.ps1 -Group $group
```

GitHub CLI must be signed in before `gh api`. The [configuration script](../delivery/configure-github.ps1) reads deployment outputs, checks repository ownership and the exact main-branch subject, writes the six [Actions variables](environment.md) and reads them back. This repository uses [GitHub's immutable OIDC subject](https://docs.github.com/en/actions/reference/security/oidc) with both numeric IDs. Recheck the subject after renaming or transferring a repository. The deployment identity has Container Apps Contributor in this dedicated group, AcrPush on this registry and Managed Identity Operator on the pull identity only. The app has [AcrPull through its own identity](https://learn.microsoft.com/en-us/azure/container-apps/managed-identity-image-pull). Registry admin access and anonymous pulls are disabled.

## Release from GitHub Actions

1. A pull request, push to `main` or manual dispatch runs the workspace, dataset, model, backend, frontend and delivery jobs. They run without Azure access. The frontend job checks the candidate with [HTTP smoke tests](../delivery/smoke.py) and Chromium before archiving the image for one day.
2. On configured main runs the deploy job waits for all six checks. It serializes promotions, rejects a stale commit and compares the downloaded image ID with the one that passed browser testing. Only this job can request an OIDC token. No Azure publish profile or password is stored.
3. The job pushes an image tagged with the commit, run ID and attempt. The [release script](../delivery/release.py) accepts only a `faunalens@sha256:…` reference. The digest printed by Docker is the release identity. A local Docker image ID can differ from a registry manifest digest.
4. The script checks app ownership and records the existing traffic target. In [multiple revision mode](https://learn.microsoft.com/en-us/azure/container-apps/blue-green-deployment) it keeps traffic pinned to that revision while testing the new revision URL. Azure probes `GET /` on port 8080. The script checks the revision's image digest in Azure, then tests the client routes, JavaScript, missing assets, invalid upload and all ten scores for a synthetic portrait. After switching traffic it repeats the checks through the public host. The Actions summary records both revisions and the digest.
5. For a first release Azure can serve the first ready revision immediately. A failed check disables ingress on the newly created app. On subsequent failures the script restores the previous traffic target, checks it and fails the job. Inspect the active route manually after an interrupted job or an Azure control-plane failure.

The first request can be reset while the container loads the model. CI retries only the startup GET, with a 60-second retry budget. If the app stays unavailable, inspect the container logs in the frontend job. The workflow stops before saving the image. Upload and browser assertions still fail immediately.

Keep `main` restricted to trusted changes. To pause delivery remove `AZURE_CLIENT_ID`. Re-run the configuration script to enable it. Run the workflow manually on the current main commit after fixing credentials or infrastructure.

## Manual promotion

Use this route if the source is still local. Run all checks in [verification](../_shared/verification.md) against the exact image first. The example uses the local tag from the build commands above. Keep the image digest and time in the release record. Never rebuild between the final browser check and the push.

```powershell
$registry = az deployment group show -g $group -n faunalens-foundation --query properties.outputs.registryName.value -o tsv
$repository = "$registry.azurecr.io/faunalens"
$suffix = 'r' + [DateTime]::UtcNow.ToString('yyyyMMddHHmmss')
$tag = "$($repository):manual-$suffix"
az acr login --name $registry
if ($LASTEXITCODE) { throw 'Sign in to the target registry first' }
try {
    docker tag svvi-classifier:ui $tag
    if ($LASTEXITCODE) { throw 'Tag failed' }
    $push = docker push $tag
    if ($LASTEXITCODE) { throw 'Push failed' }
    $digest = [regex]::Match(($push -join ' '), 'digest: (sha256:[a-f0-9]{64})').Groups[1].Value
    python -m delivery.release --group $group --location $location --image "$repository@$digest" --suffix $suffix
    if ($LASTEXITCODE) { throw 'Release failed' }
} finally {
    docker logout "$registry.azurecr.io"
}
```

If local `az acr login` asks for a username, cancel it and refresh the Azure session. Keep the registry admin user disabled. The initial local push used the [documented Entra token exchange](https://github.com/Azure/acr/blob/main/docs/AAD-OAuth.md) with the registry's HTTPS endpoint, a temporary token passed to Docker on standard input, and immediate logout. Do not copy tokens to log files, workflow variables or source.

## Verify the public revision

```powershell
$app = az containerapp show -g $group -n ca-faunalens -o json | ConvertFrom-Json
$ingress = $app.properties.configuration.ingress
$ingress.traffic
$revision = ($ingress.traffic | Where-Object weight -EQ 100).revisionName
az containerapp revision show -g $group -n ca-faunalens --revision $revision --query properties.template.containers[0].image -o tsv
python -m delivery.smoke "https://$($ingress.fqdn)"
$env:SVVI_APP_HOST = $ingress.fqdn
try { npm --prefix src/frontend run test:e2e } finally { Remove-Item Env:SVVI_APP_HOST }
```

Use a fresh shell with no `SVVI_UI_PORT` override. The [browser suite](../src/frontend/e2e/classifier.spec.ts) sends only test data and gallery examples. Check the ingress target, serving revision and digest together. Preserve sanitized screenshots from the same revision for the exam report.

## Roll back and clean up

Read the previous verified revision from the job summary. If necessary reactivate it with `az containerapp revision activate`. Check its image and revision URL before restoring traffic, then repeat the public checks above. Use the previous matching fixture revision if a model changed.

```powershell
az containerapp ingress traffic set -g $group -n ca-faunalens --revision-weight "$previous=100"
```

Leave the last known-good revision available. Old active revisions have separate addresses and can still serve direct requests. Deactivate obsolete revisions once their rollback window ends. On retirement disable deployment, inspect `az resource list -g $group -o table` and confirm that all group contents can be discarded. Only then run `az group delete --name $group`. This also removes the registry, managed identities and rollback images. Remove the remaining Azure variables from GitHub.
