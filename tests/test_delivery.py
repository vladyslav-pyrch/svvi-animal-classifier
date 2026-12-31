"""Offline release gates. Live checks run separately against the packaged application."""

import copy
import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

from delivery.image_inputs import image_changed
from delivery.release import APP, app_body, current_revision, promote, release, verify_rollback
from delivery.smoke import FIXTURES, CheckFailed, check_prediction, smoke

ROOT = Path(__file__).resolve().parents[1]
IMAGE = "acrsvvitest.azurecr.io/faunalens@sha256:" + "a" * 64
OLD = f"{APP}--r1"
NEW = f"{APP}--r2"


class ImageInputTests(unittest.TestCase):
    """Use real Git trees so the production path globs and exclusions are exercised."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.git("init", "--quiet")
        (self.root / ".dockerignore").write_bytes((ROOT / ".dockerignore").read_bytes())
        self.base = self.snapshot()

    def git(self, *args: str) -> str:
        return subprocess.check_output(["git", "-c", "core.autocrlf=false", *args], cwd=self.root, text=True).strip()

    def snapshot(self, *names: str) -> str:
        for name in names:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("ab") as file:
                file.write(b"# fixture")
        self.git("add", "-A")
        return self.git("write-tree")

    def test_each_runtime_input_triggers_promotion_including_assets_and_selected_weights(self):
        previous = self.base
        for path in (
            "Dockerfile", ".dockerignore", "src/backend/Program.cs", "src/backend/appsettings.json",
            "src/backend/Features/ClassifyImage/ImageInput.cs", "src/backend/Api.csproj",
            "src/frontend/src/App.tsx", "src/frontend/src/classify/api.ts",
            "src/frontend/public/examples/white cat.jpg", "src/frontend/package-lock.json",
            "src/frontend/vite.config.ts", f"src/model/bundles/{FIXTURES.name}/manifest.json",
            f"src/model/bundles/{FIXTURES.name}/model.onnx",
        ):
            with self.subTest(path=path):
                current = self.snapshot(path)
                self.assertTrue(image_changed(previous, current, self.root))
                previous = current

    def test_docs_tests_training_infrastructure_and_independent_assignment_are_ci_only(self):
        after = self.snapshot(
            "README.md", "docs/deployment.md", "submission/report/CONTEXT.md", "task-2/train.py",
            "tests/test_delivery.py", "delivery/release.py", ".github/workflows/ci.yml",
            "src/backend/AGENTS.md", "src/frontend/README.md", "src/frontend/src/App.test.tsx",
            "src/frontend/src/classify/api.test.ts", "src/frontend/playwright.config.ts",
            "src/frontend/e2e/classifier.spec.ts", "src/model/train.py", "src/model/bundles/old/model.onnx",
        )
        self.assertFalse(image_changed(self.base, after, self.root))

    def test_push_uses_net_change_even_if_last_commit_only_touches_docs(self):
        first = self.snapshot("src/frontend/src/main.tsx")
        last = self.snapshot("docs/guide.md")
        self.assertFalse(image_changed(first, last, self.root))
        self.assertTrue(image_changed(self.base, last, self.root))
        (self.root / "src/frontend/src/main.tsx").unlink()
        reverted = self.snapshot()
        self.assertTrue(image_changed(last, reverted, self.root))
        self.assertFalse(image_changed(self.base, reverted, self.root))

    def test_move_out_of_the_build_context_removes_a_shipped_file(self):
        first = self.snapshot("src/frontend/public/icon.svg")
        (self.root / "src/frontend/public/icon.svg").rename(self.root / "icon.svg")
        self.assertTrue(image_changed(first, self.snapshot(), self.root))

    def test_unrecognized_docker_rules_fail_the_check_instead_of_skipping_a_release(self):
        (self.root / ".dockerignore").write_text("*.md\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "deployment filter"):
            image_changed(self.base, self.base, self.root)


class SmokeTests(unittest.TestCase):
    def setUp(self):
        self.cases = json.loads((FIXTURES / "cases.json").read_text(encoding="utf-8"))
        self.portrait = next(c for c in self.cases["cases"] if c["image"] == "portrait.png")
        self.reply = dict(self.portrait, score=self.portrait["scores"][self.portrait["index"]])

    def test_docker_context_and_smoke_fixture_select_only_the_reviewed_bundle(self):
        bundle = f"src/model/bundles/{FIXTURES.name}"
        manifest = ROOT / bundle / "manifest.json"
        self.assertEqual(self.cases["manifestSha256"], hashlib.sha256(manifest.read_bytes()).hexdigest())
        allowed = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
        self.assertEqual(
            {line for line in allowed if line.startswith("!src/model/")},
            {f"!{bundle}/manifest.json", f"!{bundle}/model.onnx"},
        )
        dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn(f"COPY {bundle}/ ../model/bundles/{FIXTURES.name}/", dockerfile)

    def test_portrait_requires_the_right_winner_and_all_ten_keras_scores(self):
        check_prediction(self.reply, self.portrait, self.cases)
        for key, bad in (("score", 1), ("label", "dog"), ("index", 5), ("key", "cane"),
                         ("scores", []), ("scores", [float("nan")] * 10)):
            with self.subTest(key=key), self.assertRaises(CheckFailed):
                check_prediction({**self.reply, key: bad}, self.portrait, self.cases)
        drift = copy.deepcopy(self.reply)
        drift["scores"][0] += 0.0002
        drift["scores"][1] -= 0.0002
        with self.assertRaisesRegex(CheckFailed, "differs from Keras"):
            check_prediction(drift, self.portrait, self.cases)

    @patch("delivery.smoke.request")
    def test_broken_spa_fallback_blocks_release_before_upload(self, request):
        request.side_effect = [b"<title>FaunaLens</title>", b"missing client route"]
        with self.assertRaisesRegex(CheckFailed, "refresh route"):
            smoke("https://test.invalid")

    @patch("delivery.smoke.request")
    def test_flip_rollback_uses_its_own_portrait_and_never_relaxes_candidate_checks(self, request):
        old = FIXTURES.parent / "flip-v1"
        cases = json.loads((old / "cases.json").read_text(encoding="utf-8"))
        portrait = next(c for c in cases["cases"] if c["image"] == "portrait.png")
        previous = dict(portrait, score=max(portrait["scores"]))
        uploads = []

        def serve_previous(origin, path, status, mime="", photo=None):
            if status == 200 and photo is not None:
                uploads.append((origin, photo))
                return json.dumps(previous).encode()
            return b'<title>FaunaLens</title><script src="/assets/app.js"></script>'

        request.side_effect = serve_previous
        direct, public = "https://previous.example", "https://public.example"
        with self.assertRaisesRegex(CheckFailed, "differs from Keras"):
            smoke(direct)
        with patch("builtins.print"):
            verify_rollback(direct, public)
        image = (old / "portrait.png").read_bytes()
        self.assertEqual(uploads[-2:], [(direct, image), (public, image)])

    @patch("delivery.release.smoke")
    def test_rollback_rejects_a_public_model_different_from_the_restored_revision(self, check):
        for direct_is_current in (True, False):
            with self.subTest(direct_is_current=direct_is_current):
                check.reset_mock()
                mismatch = CheckFailed("public model mismatch")
                check.side_effect = [None, mismatch] if direct_is_current else [
                    CheckFailed("previous model"), None, mismatch,
                ]
                with self.assertRaisesRegex(CheckFailed, "public model mismatch"):
                    verify_rollback("https://previous.example", "https://public.example")
                fixtures = FIXTURES if direct_is_current else FIXTURES.parent / "flip-v1"
                self.assertEqual(check.call_args_list[-2:], [
                    call("https://previous.example", fixtures=fixtures),
                    call("https://public.example", fixtures=fixtures),
                ])


class ReleaseTests(unittest.TestCase):
    def test_app_pins_existing_traffic_and_pulls_by_identity(self):
        app = app_body("/group", "austriaeast", IMAGE, "r2", OLD)
        self.assertEqual(current_revision(app), OLD)
        config = app["properties"]["configuration"]
        template = app["properties"]["template"]
        self.assertEqual(config["activeRevisionsMode"], "Multiple")
        self.assertFalse(config["ingress"]["allowInsecure"])
        self.assertEqual(config["ingress"]["targetPort"], 8080)
        self.assertEqual(template["scale"], {"minReplicas": 0, "maxReplicas": 1})
        self.assertEqual(template["containers"][0]["image"], IMAGE)
        self.assertEqual(template["containers"][0]["probes"][0]["httpGet"]["path"], "/")
        self.assertEqual(config["registries"], [
            {"server": "acrsvvitest.azurecr.io", "identity": next(iter(app["identity"]["userAssignedIdentities"]))}
        ])

    def test_first_deployment_can_recover_latest_revision_from_azure(self):
        app = app_body("/group", "austriaeast", IMAGE, "r2", None)
        app["properties"]["latestReadyRevisionName"] = NEW
        self.assertEqual(current_revision(app), NEW)
        self.assertIsNone(current_revision(None))

    def test_unknown_owner_or_manual_split_prevents_replacement(self):
        app = app_body("/group", "austriaeast", IMAGE, "r2", OLD)
        with self.assertRaises(CheckFailed):
            current_revision({**app, "tags": {}})
        app["properties"]["configuration"]["ingress"]["traffic"] = [
            {"weight": 50, "revisionName": OLD}, {"weight": 50, "revisionName": NEW}
        ]
        with self.assertRaises(CheckFailed):
            current_revision(app)

    @patch("delivery.release.az")
    def test_rejects_mutable_tag_or_invalid_revision_before_azure_access(self, az):
        for bad, suffix in (("acrsvvitest.azurecr.io/faunalens:latest", "r2"), (IMAGE, "a/b"),
                            (IMAGE[:-1], "r3"), ("docker.io/faunalens@sha256:" + "a" * 64, "r2")):
            with self.assertRaises(CheckFailed):
                release("rg-test", "austriaeast", bad, suffix)
        az.assert_not_called()

    def test_candidate_check_precedes_traffic_and_public_check_follows(self):
        events = []
        promote(NEW, OLD, lambda: events.append("created"),
                lambda rev, direct: events.append((rev, direct)), events.append)
        self.assertEqual(events, ["created", (NEW, True), NEW, (NEW, False)])

    def test_bad_candidate_or_public_check_restores_and_verifies_previous_revision(self):
        for fail_direct in (True, False):
            with self.subTest(fail_direct=fail_direct):
                routes = []
                checked = []

                def verify(revision, direct):
                    checked.append((revision, direct))
                    if revision == NEW and direct == fail_direct:
                        raise CheckFailed("bad upload")

                with self.assertRaisesRegex(CheckFailed, "bad upload"):
                    promote(NEW, OLD, Mock(), verify, routes.append)
                self.assertEqual(routes, [OLD] if fail_direct else [NEW, OLD])
                self.assertEqual(checked[-1], (OLD, False))

    def test_first_release_failure_disables_ingress_and_fails_the_job(self):
        route = Mock()
        with self.assertRaises(CheckFailed):
            promote(NEW, None, Mock(), Mock(side_effect=CheckFailed("bad upload")), route)
        route.assert_called_once_with(None)

    @patch("delivery.release.verify_rollback")
    @patch("delivery.release.az")
    def test_failed_provision_checks_restored_hosts_and_preserves_original_failure(self, az, verify):
        state = app_body("/group", "austriaeast", IMAGE, "r1", OLD)
        state["name"] = APP
        state["properties"]["configuration"]["ingress"]["fqdn"] = "app.example"
        az.side_effect = [
            "subscription", {"value": [state]}, RuntimeError("provision failed"),
            None, state, {"properties": {"fqdn": "previous.example"}},
        ]
        with patch("builtins.print"), self.assertRaisesRegex(RuntimeError, "provision failed"):
            release("rg-test", "austriaeast", IMAGE, "r2")
        self.assertEqual(az.call_args_list[3].args[-2:], ("--revision-weight", f"{OLD}=100"))
        verify.assert_called_once_with("https://previous.example", "https://app.example")

    @patch("delivery.release.smoke")
    @patch("delivery.release.az")
    def test_rollout_checks_the_live_digest_and_uses_both_azure_origins(self, az, smoke):
        state = app_body("/group", "austriaeast", IMAGE, "r1", OLD)
        state["name"] = APP
        props = state["properties"]
        ingress = props["configuration"]["ingress"]
        ingress["fqdn"] = "app.example"

        def azure(*args):
            if args[0] == "account":
                return "subscription"
            if args[0] == "containerapp":
                self.assertEqual(args[-1], f"{NEW}=100")
                ingress["traffic"] = [{"revisionName": NEW, "weight": 100}]
                return
            if "put" in args:
                body = json.loads(Path(args[-1].removeprefix("@")).read_bytes())
                self.assertEqual(current_revision(body), OLD)
                self.assertEqual(body["properties"]["template"]["containers"][0]["image"], IMAGE)
                props["latestReadyRevisionName"] = NEW
                return
            url = args[-1].split("?")[0]
            if url.endswith("/containerApps"):
                return {"value": [state]}
            if url.endswith("/revisions/" + NEW):
                return {"properties": {"fqdn": "revision.example", "template": props["template"]}}
            self.assertTrue(url.endswith("/" + APP))
            return state

        az.side_effect = azure
        with patch.dict("os.environ", {"GITHUB_STEP_SUMMARY": ""}), patch("builtins.print"):
            release("rg-test", "austriaeast", IMAGE, "r2")
        self.assertEqual(smoke.call_args_list, [
            call("https://revision.example"), call("https://app.example")
        ])

    def test_foundation_enables_revision_traffic_and_excludes_registry_passwords(self):
        template = (ROOT / "delivery/foundation.bicep").read_text(encoding="utf-8")
        self.assertIn("environmentMode: 'WorkloadProfiles'", template)
        self.assertIn("workloadProfileType: 'Consumption'", template)
        self.assertIn("adminUserEnabled: false", template)
        self.assertIn("anonymousPullEnabled: false", template)
        self.assertIn("issuer: 'https://token.actions.githubusercontent.com'", template)
        self.assertNotIn("listCredentials(", template)

    def test_startup_retries_connection_resets_and_fails_before_smoke_on_timeout(self):
        workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        startup = workflow.split("container=$(docker run", 1)[1].split("python3 -m delivery.smoke", 1)[0]
        self.assertIn("--retry-all-errors", startup)
        self.assertIn("--retry-max-time", startup)
        self.assertIn("--fail", startup)
        self.assertIn("exit 1", startup)

    def test_ci_only_runs_cannot_archive_an_image_or_enter_the_azure_job(self):
        workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        checks, deploy = workflow.split("\n  deploy:\n")
        self.assertIn("default: false", checks.split("permissions:", 1)[0])
        self.assertIn("BEFORE: ${{ github.event.before }}", checks)
        self.assertIn('git fetch --no-tags --depth=1 origin "$BEFORE"', checks)
        self.assertIn('python3 -m delivery.image_inputs "$BEFORE" "$GITHUB_SHA" >> "$GITHUB_OUTPUT"', checks)
        package = checks.split("id: package", 1)[1].split("run:", 1)[0]
        self.assertIn("steps.image.outputs.changed == 'true'", package)
        self.assertIn("github.event_name == 'workflow_dispatch' && inputs.deploy", package)
        self.assertIn("if: steps.package.outcome == 'success'", checks)
        self.assertIn("needs.frontend.outputs.image-id != ''", deploy.split("runs-on:", 1)[0])

    def test_workflow_gates_azure_access_and_promotes_only_the_tested_artifact(self):
        workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        checks, deploy = workflow.split("\n  deploy:\n")
        self.assertNotIn("id-token: write", checks)
        self.assertIn("needs: [workspace, model-data, model-baseline, backend, frontend, delivery]", deploy)
        self.assertIn("github.event_name != 'pull_request' && github.ref == 'refs/heads/main'", deploy)
        self.assertIn("cancel-in-progress: false", deploy)
        self.assertLess(checks.index("run test:e2e"), checks.index("docker save"))
        self.assertLess(deploy.index("docker load"), deploy.index("azure/login"))
        self.assertIn("needs.frontend.outputs.image-id", deploy)
        self.assertNotIn("docker build", deploy)
        self.assertIn('--image "$repo@$digest"', deploy)
        self.assertEqual([p.name for p in ROOT.glob("Dockerfile*")], ["Dockerfile"])
        for directory in ("src/frontend", "src/backend", "src/model", "delivery"):
            self.assertFalse(list((ROOT / directory).glob("Dockerfile*")))


if __name__ == "__main__":
    unittest.main()
