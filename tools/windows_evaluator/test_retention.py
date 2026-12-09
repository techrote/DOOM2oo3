"""Exercise delivery identity gates with synthetic files; no renderer or network."""
from contextlib import contextmanager, redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
SOURCE = "a" * 40
TREE = "b" * 40
HARNESS = "c" * 40
REPO = "fixture/evaluator"
LINUX_NAMES = (
    "Build Linux runtime", "Vulkan smoke (MAP01)", "Vulkan smoke (MAP02)",
    "Original-map captures and matched CPU measurements",
    "Native flashlight continuity and material emission", "Linux Vulkan result",
)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


@contextmanager
def current_directory(path):
    previous = Path.cwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(previous)


class RetainedEvaluatorTests(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.input = self.root / "delivery-input"
        self.input.mkdir()
        self.output = self.root / "delivery"
        self.env = {
            "EVALUATOR_SOURCE": SOURCE, "WINDOWS_RUN": "10", "LINUX_RUN": "20",
            "GH_REPO": REPO, "GITHUB_SHA": HARNESS, "GITHUB_RUN_ID": "30",
            "RETAINED_ARTIFACT_ID": "40",
            "RETAINED_ARTIFACT_URL": f"https://github.com/{REPO}/actions/runs/30/artifacts/40",
            "RETAINED_ARTIFACT_DIGEST": "d" * 64,
        }
        self.source = {"commit": SOURCE, "tree": TREE}
        self.payload = {
            "tools/material-generator/Build-Materials.exe": b"synthetic executable fixture",
            "README-WINDOWS.md": b"synthetic package fixture",
        }
        self.manifest = {
            "source": dict(self.source), "physical_gpu_acceptance": "PENDING",
            "game_iwad_included": False, "standalone_material_generator": True,
            "flashlight_initial_shadow_mode": "off", "files": {},
        }
        self.qualification = {
            "status": "PASS_FULL_FROZEN_GENERATION", "source_commit": SOURCE,
            "source": dict(self.source), "physical_gpu_acceptance": "PENDING",
            "frozen_executable_sha256": sha256(self.payload["tools/material-generator/Build-Materials.exe"]),
            "profiles": {"original": {"fixture.pk3": {"members": 2}},
                         "renaissance": {"fixture.pk3": {"members": 3}}},
        }
        self.image = b"synthetic chooser bytes; not a native screenshot"
        self.chooser = {
            "image": {"source_commit": SOURCE, "sha256": sha256(self.image),
                      "width": 636, "height": 465},
            "shadows": "Off",
            "modes": {"Original": {"effects_enabled": False, "shadows_enabled": False},
                      "Enhanced": {"effects_enabled": True, "shadows_enabled": True}},
        }
        self.runs = {
            10: self.make_run(10, ".github/workflows/windows-build.yml"),
            20: self.make_run(20, ".github/workflows/linux-vulkan.yml"),
        }
        self.jobs = {
            10: [self.make_job(10, "build", 100)],
            20: [self.make_job(20, name, 200 + i) for i, name in enumerate(LINUX_NAMES)],
        }
        self.pr = {"state": "open", "draft": True, "merged": False, "head": {"sha": SOURCE}}
        self.commit = {"sha": SOURCE, "tree": {"sha": TREE}}
        self.artifacts = [{"id": 50, "name": "Doom2OO3-Windows-" + SOURCE,
                           "size_in_bytes": 1024, "digest": "sha256:" + "e" * 64,
                           "expired": False, "workflow_run": {"id": 10, "head_sha": SOURCE}}]
        self.retained = {
            "id": 40, "name": "Doom2OO3-Windows-evaluator-" + SOURCE,
            "size_in_bytes": 2048, "digest": "sha256:" + "d" * 64,
            "expired": False, "expires_at": "2027-03-09T00:00:00Z",
            "workflow_run": {"id": 30, "head_sha": HARNESS},
        }
        self.calls = []
        self.write_input()

    def make_run(self, run_id, path):
        return {"id": run_id, "repository": {"full_name": REPO}, "path": path,
                "head_sha": SOURCE, "status": "completed", "conclusion": "success",
                "html_url": f"https://github.com/{REPO}/actions/runs/{run_id}", "run_attempt": 1}

    def make_job(self, run_id, name, job_id):
        return {"id": job_id, "run_id": run_id, "head_sha": SOURCE, "name": name,
                "status": "completed", "conclusion": "success", "run_attempt": 1,
                "html_url": f"https://github.com/{REPO}/actions/runs/{run_id}/job/{job_id}"}

    def write_input(self):
        self.manifest["files"] = {name: sha256(data) for name, data in self.payload.items()}
        package = self.input / ("Doom2OO3-Windows-" + SOURCE[:12] + ".zip")
        with ZipFile(package, "w") as archive:
            for name, data in self.payload.items():
                archive.writestr(name, data)
            archive.writestr("PACKAGE-SHA256.json", json.dumps(self.manifest))
        package.with_name(package.name + ".sha256").write_text(
            sha256(package.read_bytes()) + "  " + package.name + "\n")
        (self.input / "WINDOWS-MATERIAL-QUALIFICATION.json").write_text(json.dumps(self.qualification))
        (self.input / "windows-launcher.json").write_text(json.dumps(self.chooser))
        (self.input / "windows-launcher.png").write_bytes(self.image)

    def api(self, command, **kwargs):
        self.assertEqual(command[:2], ["gh", "api"])
        self.assertEqual(len(command), 3)  # No mutation method or shell command.
        endpoint = command[2]
        self.calls.append(endpoint)
        parsed = urlsplit(endpoint)
        path = parsed.path
        prefix = f"repos/{REPO}"
        if path == prefix + "/git/commits/" + SOURCE:
            result = self.commit
        elif path == prefix + "/pulls/216":
            result = self.pr
        elif path == prefix + "/actions/artifacts/40":
            result = self.retained
        elif path.startswith(prefix + "/actions/runs/"):
            suffix = path[len(prefix + "/actions/runs/"):]
            parts = suffix.split("/")
            run_id = int(parts[0])
            if len(parts) == 1:
                result = self.runs[run_id]
            else:
                field = parts[1]
                query = parse_qs(parsed.query)
                self.assertEqual(query["per_page"], ["100"])
                page = int(query["page"][0])
                if field == "jobs":
                    self.assertEqual(query["filter"], ["latest"])
                    values = self.jobs[run_id]
                else:
                    self.assertEqual((run_id, field), (10, "artifacts"))
                    values = self.artifacts
                result = {field: values[(page - 1) * 100:page * 100], "total_count": len(values)}
        else:
            self.fail("Unexpected API endpoint: " + endpoint)
        return json.dumps(result)

    def execute(self, script):
        with current_directory(self.root), patch.dict(os.environ, self.env, clear=True):
            with patch("subprocess.check_output", side_effect=self.api), redirect_stdout(io.StringIO()):
                runpy.run_path(str(HERE / script), run_name="__main__")

    def verify(self):
        if self.output.exists():
            shutil.rmtree(self.output)
        self.execute("retain_draft_evaluator.py")
        return json.loads((self.output / "EVALUATOR-VERIFICATION.json").read_text())

    def test_exact_identity_and_required_jobs_are_recorded(self):
        receipt = self.verify()
        self.assertEqual(receipt["source"], self.source)
        self.assertEqual(receipt["delivery_harness"], {"commit": HARNESS, "run_id": 30})
        self.assertEqual(len(receipt["runs"]["linux"]["required_jobs"]), 6)
        self.assertEqual(receipt["matching_generated_members"], 5)
        self.assertEqual(receipt["physical_gpu_acceptance"], "PENDING")
        self.assertFalse(receipt["release_created"])
        self.assertEqual(receipt["renderer_executions_by_delivery"], 0)

    def test_failed_run_is_blocked(self):
        self.runs[20]["conclusion"] = "failure"
        with self.assertRaisesRegex(AssertionError, "qualification is not complete"):
            self.verify()

    def test_wrong_workflow_with_same_successful_source_is_blocked(self):
        self.runs[20]["path"] = ".github/workflows/windows-build.yml"
        with self.assertRaisesRegex(AssertionError, "workflow identity differs"):
            self.verify()

    def test_successful_run_with_skipped_native_job_is_blocked(self):
        self.jobs[20][4]["conclusion"] = "skipped"
        with self.assertRaisesRegex(AssertionError, "required job did not pass"):
            self.verify()

    def test_missing_and_duplicate_native_jobs_are_blocked(self):
        original = list(self.jobs[20])
        for jobs in (original[:-1], original + [dict(original[-1])]):
            with self.subTest(count=len(jobs)):
                self.jobs[20] = jobs
                with self.assertRaisesRegex(AssertionError, "missing or ambiguous"):
                    self.verify()

    def test_jobs_and_artifacts_are_paginated(self):
        self.jobs[20] = [self.make_job(20, f"other job {i}", 1000 + i) for i in range(100)] + self.jobs[20]
        self.artifacts = [
            {"name": f"other artifact {i}", "expired": False}
            for i in range(100)
        ] + self.artifacts
        self.verify()
        self.assertTrue(any("/jobs?" in value and "page=2" in value for value in self.calls))
        self.assertTrue(any("/artifacts?" in value and "page=2" in value for value in self.calls))

    def test_stale_source_tree_is_blocked(self):
        self.commit["tree"]["sha"] = "f" * 40
        with self.assertRaises(AssertionError):
            self.verify()

    def test_qualified_frozen_binary_must_be_the_packaged_binary(self):
        self.qualification["frozen_executable_sha256"] = "f" * 64
        self.write_input()
        with self.assertRaisesRegex(AssertionError, "Qualified frozen executable differs"):
            self.verify()

    def test_wad_payload_is_blocked(self):
        self.payload["private-game.wad"] = b"IWAD" + bytes(12)
        self.write_input()
        with self.assertRaises(AssertionError):
            self.verify()

    def test_physical_acceptance_cannot_be_promoted(self):
        self.qualification["physical_gpu_acceptance"] = "ACCEPTED"
        self.write_input()
        with self.assertRaises(AssertionError):
            self.verify()

    def test_stale_gui_source_and_changed_image_are_blocked(self):
        original = dict(self.chooser["image"])
        for change in ({"source_commit": "f" * 40}, {"sha256": "f" * 64}):
            with self.subTest(change=change):
                self.chooser["image"] = {**original, **change}
                self.write_input()
                with self.assertRaises(AssertionError):
                    self.verify()

    def test_final_receipt_distinguishes_uploaded_and_published_bytes(self):
        verified = self.verify()
        old_readme = (self.output / "EVALUATOR-README.md").read_bytes()
        verification_bytes = (self.output / "EVALUATOR-VERIFICATION.json").read_bytes()
        self.execute("finalize_retained_evaluator.py")
        final = json.loads((self.output / "EVALUATOR-DELIVERY.json").read_text())
        self.assertNotIn("files", final)
        uploaded = final["retained_artifact"]["files"]
        self.assertEqual(uploaded["EVALUATOR-README.md"], verified["files"]["EVALUATOR-README.md"])
        self.assertEqual(uploaded["EVALUATOR-README.md"]["sha256"], sha256(old_readme))
        self.assertEqual(uploaded["EVALUATOR-VERIFICATION.json"]["sha256"], sha256(verification_bytes))
        new_readme = (self.output / "EVALUATOR-README.md").read_bytes()
        self.assertNotEqual(old_readme, new_readme)
        self.assertEqual(final["published_readme"]["sha256"], sha256(new_readme))
        self.assertEqual(final["published_readme"]["bytes"], len(new_readme))
        self.assertNotIn("EVALUATOR-DELIVERY.json", uploaded)
        self.assertFalse(final["retained_artifact"]["includes_delivery_receipt"])
        self.assertFalse(final["delivery_receipt_scope"]["inside_retained_evaluator_artifact"])
        self.assertEqual(final["delivery_harness"], {"commit": HARNESS, "run_id": 30})
        self.assertEqual(final["physical_gpu_acceptance"], "PENDING")

    def test_finalization_rejects_wrong_artifact_name_or_harness(self):
        original = json.loads(json.dumps(self.retained))
        for change in ({"name": "wrong"}, {"workflow_run": {"id": 30, "head_sha": SOURCE}},
                       {"digest": "sha256:" + "f" * 64}):
            with self.subTest(change=change):
                self.verify()
                self.retained = {**original, **change}
                with self.assertRaises(AssertionError):
                    self.execute("finalize_retained_evaluator.py")

    def test_finalization_rejects_changed_preupload_payload(self):
        self.verify()
        with (self.output / "EVALUATOR-README.md").open("a") as stream:
            stream.write("changed before finalization")
        with self.assertRaisesRegex(AssertionError, "Payload changed after verification"):
            self.execute("finalize_retained_evaluator.py")


if __name__ == "__main__":
    unittest.main()
