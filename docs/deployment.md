---
type: guide
---
# Packaging and cloud deployment

**Target** — One Dockerfile and one runtime image. Azure Container Registry (ACR) and Azure Container Apps are the preferred exam path. The exam requires cloud deployment. Record any selected alternative and update the report and demo consistently. There is no verified application image or deployment yet.

## Build and check

1. In GitHub Actions run [workspace and code checks](../_shared/verification.md) on pull requests and pushes. Restore from locked dependencies. Include deterministic model units, .NET unit, architecture and HTTP suites, frontend tests, lint and build. Store actionable test results. Keep full CNN training separate.
2. Fetch the specific approved [model bundle](../src/model/docs/export.md) by version and verify its integrity. Keep the download independent of untrusted pull request code and credentials. If a PR can only access a fixture, label that job explicitly. Gate real release on full parity and real-image tests.
3. Build from the repository root. Use a Node stage for Vite, a .NET SDK stage for publish and an ASP.NET runtime stage with published API, static build and selected runtime artifacts. Use `.dockerignore` to exclude local environments, raw data, runs, reports, secrets and build outputs while retaining explicit build inputs.
4. Run as a non-root identity with the intended port and readiness configuration. Run [HTTP, browser and parity checks](../tests/coverage.md) on the candidate. Verify readiness fails with an invalid model. Capture image identity, source revision and model digest.

## Manual or automated promotion

For a requested deployment record the existing environment, region, resource names, ingress port, identity, registry and known-good revision. Use the same tested artifact for manual and CD paths. Scope deployment credentials to the target, keep untrusted jobs unprivileged and use federated identity when available.

1. Publish with an immutable revision tag and record the registry digest. Deploy that digest to a new Container Apps revision with registry pull access, runtime configuration, resource limits and readiness checks.
2. Check the revision URL, static assets, refreshed client route, API miss, successful known image and invalid upload. Compare the returned prediction with the expected fixture. Check logs for startup errors and unintentional image or credential disclosure.
3. Promote traffic only after these checks. On failure keep traffic on, or restore it to, the recorded working revision and repeat smoke tests. For a first failed deployment with no prior revision, withhold traffic and report the failure.
4. Record the revision, digest, sanitized commands, UTC time, test results, rollback target and safe screenshots. Update configuration and teardown instructions for the environment actually used. Do not claim cloud delivery from a local run.

Add verified build, run, publish and rollback commands here when the Dockerfile and cloud resources exist.
