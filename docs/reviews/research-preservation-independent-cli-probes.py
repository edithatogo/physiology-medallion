"""Synthetic end-to-end CLI probes. All remote operations are mocked."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parent.parent / "physiology-preservation"
spec = importlib.util.spec_from_file_location("preservation_fixtures", REPO / "tests/test_research_preservation.py")
fixtures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixtures)
p = fixtures.p

class IndependentCliTests(unittest.TestCase):
    def run_synthetic(self, source, missing_hidden=False):
        fixture = fixtures.ResearchPreservationTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        files, manifest = (fixtures.synthetic_bidmc() if source == "bidmc" else fixtures.synthetic_cora())
        if missing_hidden:
            del files["frozen/.python-version"]
        archive, run, artifact, expected = fixture.package(files, source)
        original = archive.read_bytes()
        fake_repo = fixture.root / "fake-repository"
        manifest_path = fake_repo / p.SOURCES[source][1]
        manifest_path.parent.mkdir(parents=True)
        manifest_path.write_bytes(manifest)
        catalogue_path = fake_repo / "catalogue/sources.json"
        catalogue_path.parent.mkdir(parents=True, exist_ok=True)
        catalogue_path.write_bytes(fixtures.encoded(fixtures.catalogue(source, admitted=True)))
        output = fixture.root / "receiving"
        args = ["--source", source, "--run-id", "100", "--run-attempt", "2", "--artifact-id", "200",
                "--source-sha", fixtures.SOURCE_SHA, "--archive-sha256", expected["archive_sha256"], "--output", str(output)]
        def receive(endpoint, destination, size):
            self.assertEqual(endpoint, f"repos/{p.REPOSITORY}/actions/artifacts/200/zip")
            self.assertEqual(size, len(original))
            destination.write_bytes(original)
            return destination
        with patch.object(p, "ROOT", fake_repo), patch.object(p, "gh_json", side_effect=[run, artifact]) as remote, \
             patch.object(p, "receive_original", side_effect=receive), \
             patch.dict(p.os.environ, {"GITHUB_ACTIONS": "true", "GITHUB_REPOSITORY": p.REPOSITORY,
                "GITHUB_REF": "refs/heads/main", "GITHUB_SHA": "f" * 40}, clear=True), contextlib.redirect_stdout(io.StringIO()):
            result = p.main(args)
        self.assertEqual([call.args[0] for call in remote.call_args_list], [
            f"repos/{p.REPOSITORY}/actions/runs/100/attempts/2", f"repos/{p.REPOSITORY}/actions/artifacts/200"])
        self.assertEqual((output / "original-actions.zip").read_bytes(), original)
        self.assertEqual(archive.read_bytes(), original)
        self.assertEqual({path.name for path in output.iterdir()}, {
            "original-actions.zip", "source-run-api.json", "source-artifact-api.json", "verification-receipt.json"})
        self.assertEqual({path.name for path in output.glob("*.json")}, {
            "source-run-api.json", "source-artifact-api.json", "verification-receipt.json"})
        report = json.loads((output / "verification-receipt.json").read_text())
        self.assertEqual(report["publication"]["status"], "held")
        self.assertFalse(report["publication"]["published"])
        self.assertEqual(report["durable_preservation"], "not_performed")
        self.assertFalse(report["physiological_analysis_performed"])
        self.assertEqual(report["receiver_source_sha"], "f" * 40)
        return result, report

    def test_success_keeps_three_revision_roles_and_denies_publication(self):
        result, report = self.run_synthetic("cora120")
        self.assertEqual(result, 0)
        self.assertEqual(report["archive_integrity"], "verified")
        self.assertEqual(report["run_api_head_sha"], fixtures.SOURCE_SHA)
        self.assertEqual(report["source_sha"], fixtures.SOURCE_SHA)
        self.assertEqual(report["recorded_trigger_sha"], fixtures.TRIGGER_SHA)
        self.assertFalse(report["publication"]["scientific_qualification_granted"])

    def test_missing_hidden_input_is_failed_receiving_with_original_bytes_retained(self):
        result, report = self.run_synthetic("bidmc", missing_hidden=True)
        self.assertEqual(result, 1)
        self.assertEqual(report["archive_integrity"], "failed")
        self.assertEqual(report["error"]["type"], "Refusal")
        self.assertIn("frozen/.python-version", report["error"]["message"])
        self.assertNotIn("findings", report)

if __name__ == "__main__":
    unittest.main(verbosity=2)
