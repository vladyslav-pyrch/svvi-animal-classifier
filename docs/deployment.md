---
type: guide
---
# Packaging and cloud deployment

By **Vladyslav Pyrch**

The [root Dockerfile](../Dockerfile) packages the React client, ASP.NET Core API and approved [ONNX bundle](../src/model/docs/export.md) into one local Linux image. The [workflow](../.github/workflows/ci.yml) tests the combined image and uses Azure Container Registry (ACR) to deliver it to Azure Container Apps. The app pulls by digest. No training data or persistent upload storage is required.

## Verified CI run without a deployment

[Run #7](https://github.com/vladyslav-pyrch/svvi-animal-classifier/actions/runs/53005407426/attempts/1) checked [491d84f](https://github.com/vladyslav-pyrch/svvi-animal-classifier/commit/491d84fb0b31ba0d0848e5df7a45d575ca7aa9ad) on 31 December 2026. All six CI jobs passed on the first attempt with **119 passing tests**. The totals were workspace (7), data (14), model and export (32), backend (18), frontend (20 unit and 5 browser tests) and delivery (23).

The [change](https://github.com/vladyslav-pyrch/svvi-animal-classifier/compare/b6da8bd...491d84f) updated the workflow, its input check, tests and documentation. No production image input changed. The [frontend job](https://github.com/vladyslav-pyrch/svvi-animal-classifier/actions/runs/53005407426/job/164121719122) built and tested the image locally on the runner. It skipped saving and uploading the image. GitHub recorded zero artifacts and [skipped deployment](https://github.com/vladyslav-pyrch/svvi-animal-classifier/actions/runs/53005407426/job/164122483273).

At 17:38 UTC, Azure still reported `ca-faunalens--r52150339227a1` as latest, ready and healthy, serving 100% of public traffic with the same digest as run #6. See [when a run deploys](#when-a-run-deploys).

## Verified deep160 release

On 27 December 2026, [GitHub Actions run #6](https://github.com/vladyslav-pyrch/svvi-animal-classifier/actions/runs/52150339227/attempts/1) deployed [commit b6da8bd](https://github.com/vladyslav-pyrch/svvi-animal-classifier/commit/b6da8bd1d2ffbe2b63ff5d705d495fd653547270) on the first attempt. All seven jobs passed. The six CI jobs ran **113 tests** across workspace (7), data (14), model and export (26 + 6), backend (18), frontend (20 + 5 browser scenarios) and delivery (17). The seventh job deployed the tested image.

On 30 December 2026 at 14:31 UTC, Azure Container Apps routed **100% of public traffic** to the healthy, active revision `ca-faunalens--r52150339227a1` in Austria East.

| Evidence | Observed value |
|---|---|
| Production and revision URLs | [Public application](https://ca-faunalens.icypebble-9ee46b07.austriaeast.azurecontainerapps.io) and [direct deep160 revision](https://ca-faunalens--r52150339227a1.icypebble-9ee46b07.austriaeast.azurecontainerapps.io) |
| ACR image pinned by Azure | `acrsvvidilp7zoxgoyj4.azurecr.io/faunalens@sha256:bb3615eeb27bbe30daf2cf9bfeac980dddaed08544c0b4cae03543502d3bbe00` |
| Model | [deep160-v1](../src/model/docs/export.md), 160 × 160 RGB, 10 classes |
| Ingress and compute | HTTPS to port 8080, 0.5 CPU, 1 GiB RAM, 0–1 replicas |
| Previous traffic target | `ca-faunalens--r52064825714a1` serving `deep160-v1` from [e28fab6](https://github.com/vladyslav-pyrch/svvi-animal-classifier/commit/e28fab6919858c4733177c730411c7c5eba33a36), active at 0% |

The [tested build](https://github.com/vladyslav-pyrch/svvi-animal-classifier/actions/runs/52150339227/job/161259545908) and [deployment](https://github.com/vladyslav-pyrch/svvi-animal-classifier/actions/runs/52150339227/job/161260666084) reported the same image index digest. The ACR tag `b6da8bd1d2ffbe2b63ff5d705d495fd653547270-r52150339227a1` resolved to that digest. The Linux AMD64 manifest and configuration also matched the build. Azure reported the same image on its latest ready revision.

Both URLs passed the smoke test, including the deep link, missing asset (404), invalid image (415) and portrait (butterfly at 99.75%). An independent check sent all [15 synthetic fixtures](../tests/fixtures/deep160-v1/cases.json) to each URL. Both returned identical predictions across all ten winning classes. All 150 scores per host matched Keras within tolerance, with a maximum absolute difference of 0.000000632 or less. All five Chromium scenarios passed on the public host, including the ten gallery photos. The [74.94% accuracy](../src/model/docs/resolution.md) comes from the held-out test set evaluated locally.

## Local verification

The local Linux AMD64 build uses `deep160-v1`. Its [manifest](../src/model/bundles/deep160-v1/manifest.json) identifies the graph and 160 × 160 input. The Docker context permits only this model pair. On 27 December 2026 the container ran as UID 1654, passed all five Chromium scenarios and returned butterfly at 99.75% for the [current synthetic portrait](../tests/fixtures/deep160-v1/portrait.png). Comparison with Keras covered every test image and all ten scores. The [parity guide](../src/model/docs/export.md) records the measurements.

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

1. A pull request, push to `main` or manual dispatch runs the workspace, dataset, model, backend, frontend and delivery jobs without Azure access. The frontend job builds the image and checks it with [HTTP smoke tests](../delivery/smoke.py) and Chromium. It only archives the tested image for a release, with one day of retention.
2. The deploy job requires the image ID and all six checks to pass. It serializes promotions, rejects a stale commit and compares the downloaded image ID with the one that passed browser testing. Only this job can request an OIDC token. No Azure publish profile or password is stored.
3. The job pushes an image tagged with the commit, run ID and attempt. The [release script](../delivery/release.py) accepts only a `faunalens@sha256:…` reference. The digest printed by Docker is the release identity. A local Docker image ID can differ from a registry manifest digest.
4. The script checks app ownership and records the existing traffic target. In [multiple revision mode](https://learn.microsoft.com/en-us/azure/container-apps/blue-green-deployment) it keeps traffic pinned to that revision while testing the new revision URL. Azure probes `GET /` on port 8080. The script checks the revision's image digest in Azure, then tests the client routes, JavaScript, missing assets, invalid upload and all ten scores for a synthetic portrait. After switching traffic it repeats the checks through the public host. The Actions summary records both revisions and the digest.
5. For a first release Azure can serve the first ready revision immediately. A failed check disables ingress on the newly created app. On subsequent failures the script restores the previous traffic target, checks it and fails the job. Inspect the active route manually after an interrupted job or an Azure control-plane failure.

The first request can be reset while the container loads the model. CI retries only the startup GET, with a 60-second retry budget. If the app stays unavailable, inspect the container logs in the frontend job. The workflow stops before saving the image. Upload and browser assertions still fail immediately.

### When a run deploys

| Event | Result with Azure configured |
|---|---|
| Push to `main` that changes the shipped frontend, backend, selected ONNX graph or manifest, `Dockerfile` or `.dockerignore` | Test and deploy the image |
| Only documentation, submissions, Task 2, tests, training scripts, unused bundles, workflow or deployment tooling changed | Run CI, skip the image archive, registry push and Azure deployment |
| Pull request or ordinary manual run | Run CI only |
| Manual run on `main` with **Redeploy the tested image** checked | Test and deploy even if the image inputs are unchanged |

The [image check](../delivery/image_inputs.py) compares the [before and after commits](https://docs.github.com/en/webhooks/webhook-events-and-payloads#push) of the entire push. A code commit followed by a documentation commit still qualifies. A change reverted in the same push does not. The check uses the [Docker build allowlist](../.dockerignore) and excludes browser configuration, frontend test files and Markdown under `src/frontend/src`. A failed comparison stops the job. To preview a push from the repository root, run `python -m delivery.image_inputs origin/main HEAD` with an up-to-date remote reference.

Keep `main` restricted to trusted changes. To pause delivery remove `AZURE_CLIENT_ID`. Re-run the configuration script to enable it. If a release was blocked by a newer commit or failed before deployment, select **Run workflow** on the current `main` and check the redeploy option after fixing the issue.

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

Use the Azure connection for the target subscription. Set `$group` here even if you skipped the provisioning steps. Compare the image with the digest in the successful deploy job.

```powershell
$group = 'rg-svvi-faunalens'
$app = az containerapp show -g $group -n ca-faunalens -o json | ConvertFrom-Json
$ingress = $app.properties.configuration.ingress
$ingress.traffic
$revision = ($ingress.traffic | Where-Object weight -EQ 100).revisionName
if (!$revision) { throw 'Expected one pinned revision with 100% of public traffic' }
$rev = az containerapp revision show -g $group -n ca-faunalens --revision $revision -o json | ConvertFrom-Json
if (!$rev -or !$rev.properties.active -or $rev.properties.healthState -ne 'Healthy') { throw 'Revision is not healthy' }
$rev.properties.template.containers[0].image
python -m delivery.smoke "https://$($rev.properties.fqdn)"
if ($LASTEXITCODE) { throw 'Direct revision check failed' }
python -m delivery.smoke "https://$($ingress.fqdn)"
if ($LASTEXITCODE) { throw 'Public check failed' }
$env:SVVI_APP_HOST = $ingress.fqdn
try {
    npm --prefix src/frontend run test:e2e
    if ($LASTEXITCODE) { throw 'Browser checks failed' }
} finally { Remove-Item Env:SVVI_APP_HOST }
```

Use a fresh shell with no `SVVI_UI_PORT` override. The [browser suite](../src/frontend/e2e/classifier.spec.ts) sends only test data and gallery examples. Check the ingress target, serving revision and digest together. Preserve sanitized screenshots from the same revision for the exam report.

## Roll back and clean up

During a model change the two images can have different portrait bytes and expected probabilities. Candidate checks always require the current deep160 fixture. After restoring traffic, [the rollback check](../delivery/release.py) identifies the working reference on the previous revision's own URL, trying deep160 then flip. The public URL must pass that same reference. A mismatch fails verification. This recovery check was exercised against the two live revision URLs without changing production traffic. The successful run above did not require a rollback.

Set `$previous` to the previous verified revision from the job summary. If necessary reactivate it with `az containerapp revision activate`. Check its image and revision URL before restoring traffic, then repeat the public checks above from a checkout of the restored commit. That checkout supplies the matching smoke and browser expectations.

```powershell
az containerapp ingress traffic set -g $group -n ca-faunalens --revision-weight "$previous=100"
```

Leave the last known-good revision available. Old active revisions have separate addresses and can still serve direct requests. Deactivate obsolete revisions once their rollback window ends. On retirement disable deployment, inspect `az resource list -g $group -o table` and confirm that all group contents can be discarded. Only then run `az group delete --name $group`. This also removes the registry, managed identities and rollback images. Remove the remaining Azure variables from GitHub.
