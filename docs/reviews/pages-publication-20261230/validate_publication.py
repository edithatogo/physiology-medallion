"""Synthetic publication-boundary checks; no physiological data or deployment."""
from contextlib import redirect_stdout
from datetime import datetime, timezone
from hashlib import sha256
import importlib.util
from io import StringIO
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import yaml

ROOT = Path("/workspace/scratch/ac2afa90f0c3/physiology-pages")
WORKFLOW = ROOT / ".github/workflows/pages.yml"
DOCUMENT = yaml.load(WORKFLOW.read_text(), Loader=yaml.BaseLoader)
STEP = next(step for step in DOCUMENT["jobs"]["build"]["steps"]
            if step.get("name") == "Enforce the publication boundary and record build lineage")
PREFIX = "python - <<'PY'\n"
assert STEP["run"].startswith(PREFIX) and STEP["run"].endswith("PY\n")
BOUNDARY = STEP["run"][len(PREFIX):-len("PY\n")]
compile(BOUNDARY, str(WORKFLOW), "exec")


class PublicationChecks(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="synthetic-publication-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        for folder in ("catalogue", "conductor", "scripts", ".github/workflows"):
            (self.root / folder).mkdir(parents=True)
        shutil.copyfile(ROOT / "scripts/build_site.py", self.root / "scripts/build_site.py")
        shutil.copyfile(WORKFLOW, self.root / ".github/workflows/pages.yml")
        (self.root / ".python-version").write_text(platform.python_version() + "\n")
        (self.root / "requirements.lock").write_text("# Explicit synthetic environment fixture\n")
        catalogue = {
            "scope": "Explicit synthetic publication fixture",
            "sources": [{
                "title": "Synthetic blocked source", "source_type": "dataset",
                "canonical_url": "https://example.invalid/synthetic", "source_version": "synthetic-v1",
                "modalities": ["synthetic_signal"], "population": "synthetic",
                "participant_count": None, "pairing": "unpaired",
                "rights_disposition": {"dataset_license": "synthetic-unresolved"},
                "admission": {"acquisition": {"status": "blocked"},
                              "analysis": {"status": "not_admitted"},
                              "publication": {"status": "not_admitted"}},
                "limitations": ["Synthetic fixture; no observations."]
            }]
        }
        readiness = {
            "as_of": "synthetic",
            "work_packages": [{
                "id": "SYNTHETIC", "implementation": "implemented",
                "execution": "failed_during_acquisition", "scientific_qualification": "not_assessed",
                "independent_review": "not_reviewed", "receiving": "not_received",
                "operational": "not_operational"
            }]
        }
        (self.root / "catalogue/sources.json").write_text(json.dumps(catalogue))
        (self.root / "conductor/readiness.json").write_text(json.dumps(readiness))
        spec = importlib.util.spec_from_file_location("synthetic_site", self.root / "scripts/build_site.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.site = self.root / "public-site"
        with redirect_stdout(StringIO()):
            module.build(self.site)
        self.environment = {
            "PAGES_SITE": str(self.site), "CHECKED_OUT_SHA": "a" * 40,
            "GITHUB_SHA": "a" * 40, "GITHUB_REPOSITORY": "synthetic/publication-fixture",
            "GITHUB_EVENT_NAME": "pull_request", "GITHUB_REF": "refs/pull/999/merge",
            "PR_HEAD_SHA": "b" * 40, "PR_BASE_SHA": "c" * 40,
            "GITHUB_RUN_ID": "synthetic-run", "GITHUB_RUN_ATTEMPT": "1",
            "GITHUB_SERVER_URL": "https://example.invalid",
        }

    def run_boundary(self):
        current = Path.cwd()
        try:
            os.chdir(self.root)
            with patch.dict(os.environ, self.environment), redirect_stdout(StringIO()):
                exec(compile(BOUNDARY, str(WORKFLOW), "exec"), {})
        finally:
            os.chdir(current)

    def test_valid_metadata_keeps_failed_states_and_separate_merge_head_lineage(self):
        self.run_boundary()
        receipt = json.loads((self.site / "publication-receipt.json").read_text())
        self.assertEqual(receipt["source_revision"], "a" * 40)
        self.assertEqual(receipt["pull_request_head_sha"], "b" * 40)
        self.assertEqual(receipt["pull_request_base_sha"], "c" * 40)
        self.assertFalse(receipt["benchmark_results_included"])
        self.assertEqual(receipt["deployment_status"], "not_asserted_by_build_receipt")
        self.assertEqual(set(receipt["public_files"]),
                         {"index.html", "sources.json", "readiness.json", "build-manifest.json"})
        for name, expected in receipt["public_files"].items():
            self.assertEqual(sha256((self.site / name).read_bytes()).hexdigest(), expected)
        self.assertEqual((self.site / "readiness.json").read_bytes(),
                         (self.root / "conductor/readiness.json").read_bytes())
        self.assertIn("failed during acquisition", (self.site / "index.html").read_text())
        self.assertIn("No completed result supplied to this build.", (self.site / "index.html").read_text())

    def test_extra_synthetic_participant_payload_is_rejected(self):
        (self.site / "participant-waveforms.csv").write_text("synthetic,do-not-publish\n")
        with self.assertRaisesRegex(AssertionError, "Unexpected publication output"):
            self.run_boundary()
        self.assertFalse((self.site / "publication-receipt.json").exists())

    def test_result_input_is_rejected_even_without_extra_output(self):
        manifest_path = self.site / "build-manifest.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["inputs"][-1] = {"path": "gold/summary.json", "sha256": "0" * 64}
        manifest_path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(AssertionError, "Results inputs are not admitted"):
            self.run_boundary()

    def test_altered_readiness_copy_is_rejected(self):
        (self.site / "readiness.json").write_text('{"status":"synthetic_unreviewed_promotion"}')
        with self.assertRaisesRegex(AssertionError, "Canonical metadata changed"):
            self.run_boundary()

    def test_symbolic_link_cannot_substitute_a_generated_file(self):
        index = self.site / "index.html"
        target = self.root / "synthetic-external-index.html"
        index.rename(target)
        index.symlink_to(target)
        with self.assertRaisesRegex(AssertionError, "Only regular generated files"):
            self.run_boundary()

    def test_event_revision_mismatch_is_rejected(self):
        self.environment["CHECKED_OUT_SHA"] = "d" * 40
        with self.assertRaisesRegex(AssertionError, "Event and checkout revisions differ"):
            self.run_boundary()


def static_contracts():
    assert DOCUMENT["permissions"] == {}
    assert set(DOCUMENT["on"]) == {"pull_request", "push", "workflow_dispatch"}
    assert DOCUMENT["on"]["pull_request"]["branches"] == ["main"]
    assert DOCUMENT["on"]["push"]["branches"] == ["main"]
    assert DOCUMENT["jobs"]["build"]["permissions"] == {"contents": "read"}
    deploy = DOCUMENT["jobs"]["deploy"]
    assert deploy["needs"] == "build"
    assert deploy["permissions"] == {"pages": "write", "id-token": "write"}
    assert deploy["environment"]["name"] == "github-pages"
    actual_gate = " ".join(deploy["if"].split())
    expected_gate = ("github.repository == 'edithatogo/physiology-medallion' && "
                     "github.ref == 'refs/heads/main' && "
                     "(github.event_name == 'push' || github.event_name == 'workflow_dispatch')")
    assert actual_gate == expected_gate
    assert "checkout" not in json.dumps(deploy).lower()
    for step in DOCUMENT["jobs"]["build"]["steps"]:
        if "run" in step:
            result = subprocess.run(["bash", "-n"], input=step["run"], text=True, capture_output=True)
            assert result.returncode == 0, result.stderr
    generator_step = next(x for x in DOCUMENT["jobs"]["build"]["steps"]
                          if x.get("name") == "Validate catalogue and generate public metadata")
    assert "--results" not in generator_step["run"]
    assert DOCUMENT["concurrency"]["cancel-in-progress"] == "false"
    checkout = DOCUMENT["jobs"]["build"]["steps"][0]
    assert checkout["with"] == {"ref": "${{ github.sha }}", "persist-credentials": "false"}
    action_uses = [step["uses"] for job in DOCUMENT["jobs"].values()
                   for step in job["steps"] if "uses" in step]
    expected_actions = [
        "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1",
        "actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0",
        "actions/upload-pages-artifact@184611a949513b20f61dfa428290541c8711cfdf",
        "actions/deploy-pages@368f82528645a54fb793d4d04e342629a3f51346",
    ]
    assert action_uses == expected_actions
    print("PASS: YAML structure, shell syntax, exact official action pins, permissions, same-run dependency, metadata-only command and trusted-main deployment gate.")


if __name__ == "__main__":
    static_contracts()
    unittest.main(verbosity=2)
