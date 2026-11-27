"""Check the release-state decisions that control automatic upstream rebuilds."""
import contextlib
import importlib.util
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("resolve", Path(__file__).with_name("resolve_upstream.py"))
resolve = importlib.util.module_from_spec(spec)
spec.loader.exec_module(resolve)
SHA = "a" * 40


class ReleaseDecisionTests(unittest.TestCase):
    def decision(self, release, force=False):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "outputs"
            environment = {"GITHUB_REPOSITORY": "owner/builds", "GITHUB_OUTPUT": str(output), "FORCE_REBUILD": str(force).lower()}
            with patch.dict(os.environ, environment), patch.object(resolve, "api", side_effect=[{"sha": SHA}, release]), contextlib.redirect_stdout(io.StringIO()):
                resolve.main()
            return dict(line.split("=", 1) for line in output.read_text().splitlines())

    def complete_release(self):
        names = ["manifest.json", "SHA256SUMS", "BUILD-INFO.md", "LICENSE.txt", f"kaggle-upstream-{SHA}.tar.gz", "kaggle-2.2.5-py3-none-any.whl", "kaggle-2.2.5-aaaaaaaaaaaa-s390x-cp312.tar.gz"]
        return {"draft": False, "assets": [{"name": name} for name in names]}

    def test_new_commit_builds(self):
        self.assertEqual(self.decision(None)["build"], "true")

    def test_complete_release_skips(self):
        result = self.decision(self.complete_release())
        self.assertEqual(result, {"sha": SHA, "tag": "upstream-" + SHA, "build": "false"})

    def test_draft_is_retried(self):
        release = self.complete_release()
        release["draft"] = True
        self.assertEqual(self.decision(release)["build"], "true")

    def test_missing_asset_is_retried(self):
        release = self.complete_release()
        release["assets"] = [item for item in release["assets"] if not item["name"].endswith(".whl")]
        self.assertEqual(self.decision(release)["build"], "true")

    def test_force_rebuilds_complete_release(self):
        self.assertEqual(self.decision(self.complete_release(), force=True)["build"], "true")

    def test_invalid_upstream_sha_is_rejected(self):
        with patch.object(resolve, "api", return_value={"sha": "main"}), patch.dict(os.environ, {"GITHUB_REPOSITORY": "owner/builds"}):
            with self.assertRaises(ValueError):
                resolve.main()

    def test_api_failure_is_not_treated_as_missing_release(self):
        with patch.object(resolve, "api", side_effect=RuntimeError("API unavailable")), patch.dict(os.environ, {"GITHUB_REPOSITORY": "owner/builds"}):
            with self.assertRaises(RuntimeError):
                resolve.main()


if __name__ == "__main__":
    unittest.main()
