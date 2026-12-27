"""Promote a tested ACR digest, verify the revision, and restore traffic on failure."""

import argparse
import http.client
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from delivery.smoke import FIXTURES, CheckFailed, require, smoke

APP = "ca-faunalens"
API = "2025-07-01"
PROJECT = "svvi-animal-classifier"


def az(*args: str):
    """Use the current Azure CLI login without obtaining credentials in Python."""
    command = [shutil.which("az") or "az", *args, "--only-show-errors", "--output", "json"]
    output = subprocess.check_output(command, timeout=300)
    return json.loads(output) if output.strip() else None


def current_revision(app: dict | None) -> str | None:
    """Refuse to replace an unrelated app or silently overwrite manual traffic splitting."""
    if app is None:
        return None
    require(app.get("tags", {}).get("project") == PROJECT, "App belongs to another project")
    props = app["properties"]
    ingress = props["configuration"].get("ingress")
    if not ingress:
        return None
    routes = [route for route in ingress["traffic"] if route.get("weight", 0) > 0]
    require(len(routes) == 1 and routes[0]["weight"] == 100, "Resolve the current traffic split first")
    route = routes[0]
    return props["latestReadyRevisionName"] if route.get("latestRevision") else route["revisionName"]


def app_body(group_id: str, location: str, image: str, suffix: str, previous: str | None) -> dict:
    """Declare one CPU-only Consumption app. A new revision cannot take pinned traffic."""
    pull = f"{group_id}/providers/Microsoft.ManagedIdentity/userAssignedIdentities/id-faunalens-pull"
    environment = f"{group_id}/providers/Microsoft.App/managedEnvironments/cae-faunalens"
    route = {"revisionName": previous} if previous else {"latestRevision": True}
    return {
        "location": location,
        "tags": {"project": PROJECT},
        "identity": {"type": "UserAssigned", "userAssignedIdentities": {pull: {}}},
        "properties": {
            "environmentId": environment,
            "workloadProfileName": "Consumption",
            "configuration": {
                "activeRevisionsMode": "Multiple",
                "maxInactiveRevisions": 5,
                "registries": [{"server": image.split("/")[0], "identity": pull}],
                "ingress": {
                    "external": True, "targetPort": 8080, "transport": "auto",
                    "allowInsecure": False, "traffic": [{**route, "weight": 100}],
                },
            },
            "template": {
                "revisionSuffix": suffix,
                "containers": [{
                    "name": "faunalens", "image": image,
                    "resources": {"cpu": 0.5, "memory": "1Gi"},
                    "probes": [{
                        "type": "Readiness", "httpGet": {"path": "/", "port": 8080},
                        "periodSeconds": 5, "timeoutSeconds": 3, "failureThreshold": 6,
                    }],
                }],
                "scale": {"minReplicas": 0, "maxReplicas": 1},
            },
        },
    }


def wait_for(check, attempts: int = 24):
    """Allow for a cold start or traffic propagation, with a bounded retry count."""
    for attempt in range(attempts):
        try:
            return check()
        except (OSError, http.client.HTTPException, CheckFailed):
            if attempt + 1 == attempts:
                raise
            time.sleep(5)


def verify_rollback(direct: str, public: str) -> None:
    """Identify the restored model on its direct URL and require the same one on public ingress."""
    fixtures = FIXTURES
    try:
        smoke(direct, fixtures=fixtures)
    except CheckFailed:
        # The previous revision can still serve the 64 px model during a deep160 rollout.
        fixtures = FIXTURES.parent / "flip-v1"
        smoke(direct, fixtures=fixtures)
    smoke(public, fixtures=fixtures)


def promote(candidate: str, previous: str | None, provision, verify, route) -> None:
    """An existing revision stays pinned until its replacement passes direct checks."""
    try:
        provision()
        verify(candidate, True)
        route(candidate)
        verify(candidate, False)
    except Exception:
        print(f"Release failed. Restoring {previous or 'disabled ingress'}.", flush=True)
        route(previous)
        if previous:
            verify(previous, False)
        raise


def release(group: str, location: str, image: str, suffix: str) -> None:
    """Deploy only to the dedicated group in the selected subscription."""
    require(bool(re.fullmatch(r"[a-z0-9]{5,50}\.azurecr\.io/faunalens@sha256:[0-9a-f]{64}", image)),
            "Expected an ACR digest, never a mutable tag")
    require(bool(re.fullmatch(r"r[a-z0-9]{1,28}", suffix)), "Use a unique r-prefixed revision suffix")
    require(bool(re.fullmatch(r"rg-[a-z0-9-]+", group)), "Expected a dedicated resource group")
    subscription = az("account", "show", "--query", "id")
    group_id = f"/subscriptions/{subscription}/resourceGroups/{group}"
    collection = f"{group_id}/providers/Microsoft.App/containerApps"
    resource = f"{collection}/{APP}"
    candidate = f"{APP}--{suffix}"
    flags = ["--resource-group", group, "--name", APP]

    def read(path: str) -> dict:
        return az("rest", "--method", "get", "--url", f"{path}?api-version={API}")

    def find_app() -> dict | None:
        apps = read(collection)
        require(not apps.get("nextLink"), "Use a dedicated group")
        return next((app for app in apps["value"] if app["name"] == APP), None)

    existing = find_app()
    previous = current_revision(existing)
    require(candidate != previous, "Revision already serves traffic")
    print(f"Previous revision {previous or 'none'}. Candidate {candidate} using {image}", flush=True)

    def provision() -> None:
        body = app_body(group_id, location, image, suffix, previous)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "app.json"
            path.write_text(json.dumps(body), encoding="utf-8")
            az("rest", "--method", "put", "--url", f"{resource}?api-version={API}", "--body", f"@{path}")

        def ready():
            app = read(resource)["properties"]
            if app.get("provisioningState") in ("Failed", "Canceled"):
                raise RuntimeError("Azure could not provision the revision. Inspect the Container Apps system log.")
            require(app.get("latestReadyRevisionName") == candidate, "Candidate did not become ready")

        wait_for(ready, attempts=60)

    def route(revision: str | None) -> None:
        if revision is None:
            # A rejected first PUT may have left no app or ingress to disable.
            created = find_app()
            if created and created.get("tags", {}).get("project") == PROJECT and (
                created["properties"]["configuration"].get("ingress")
            ):
                az("containerapp", "ingress", "disable", *flags)
        else:
            az("containerapp", "ingress", "traffic", "set", *flags, "--revision-weight", f"{revision}=100")

    def verify(revision: str, direct: bool) -> None:
        app = read(resource)
        rev = read(f"{resource}/revisions/{revision}")["properties"]
        if revision == candidate:
            actual = rev["template"]["containers"][0]["image"]
            require(actual == image, "Provisioned digest differs from the tested image")
        if direct:
            host = rev["fqdn"]
        else:
            require(current_revision(app) == revision, "Public traffic does not target the expected revision")
            host = app["properties"]["configuration"]["ingress"]["fqdn"]
        if revision == previous:
            wait_for(lambda: verify_rollback(f"https://{rev['fqdn']}", f"https://{host}"))
        else:
            wait_for(lambda: smoke(f"https://{host}"))

    promote(candidate, previous, provision, verify, route)
    host = read(resource)["properties"]["configuration"]["ingress"]["fqdn"]
    report = (f"### Verified FaunaLens release\n\nhttps://{host}\n\n"
              f"- Revision `{candidate}`\n- Previous `{previous or 'none'}`\n- Image `{image}`\n")
    print(report)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
            summary.write(report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("group", "location", "image", "suffix"):
        parser.add_argument("--" + name, required=True)
    release(**vars(parser.parse_args()))
