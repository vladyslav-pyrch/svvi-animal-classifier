---
type: component
---
# Delivery · check, package and release one image

## Inputs
- Working `../docs/deployment.md`, `../Svvi.AnimalClassifier.slnx`, `../src/frontend/package.json` and the selected artifact identity in the change.
- Reference `../TASK.md`, `../src/model/docs/export.md`, `../tests/coverage.md` and `../_shared/verification.md`.
- Read the actual root Dockerfile and affected GitHub Actions jobs once created. Skip raw training inputs.

## Process
1. Establish whether the request covers CI, local packaging or an authorized release. Verify the serving bundle and real tests before packaging for release.
2. Follow the [deployment guide](../docs/deployment.md). Maintain one root Dockerfile, a small build context, and CI jobs that fail on missing inputs, failed checks or missing test discovery.
3. Start the resulting image, smoke test UI and API and run E2E on the same image. For authorized CD or manual deployment, promote the tested digest and check the new revision. Record the previous working revision first.
4. Update English environment and deployment notes. Trace the revision, screenshots and outcomes into the [exam paper and demo](../submission/CONTEXT.md).

## Outputs
Repository-root Dockerfile and ignore file, workflows in `.github/workflows/` and release evidence in the change. Production artifacts stay in their registry.

## Check
For CI, demonstrate discovery and a blocking failure path. For a container, prove the running image serves the expected build and model. For a release, verify the live revision and a real upload against the recorded digest or roll back. Record only the level actually exercised.
