"""Web公開の開始版、正式公開の境界、取得した教材の同一性を検証する。"""

import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


spec = importlib.util.spec_from_file_location("download_web", Path(__file__).with_name("download-web-releases.py"))
web = importlib.util.module_from_spec(spec)
spec.loader.exec_module(web)

FIRST = "materials-2026.11.25-111111111111"
SECOND = "materials-2026.12.02-222222222222"
ASSET = "android1-student-materials-2026-11-25.zip"


def release(tag=FIRST, published="2026-11-25T07:00:00Z", **changes):
    result = {
        "tag_name": tag, "published_at": published, "draft": False, "prerelease": False,
        "assets": [{"name": ASSET, "id": 10}, {"name": "SHA256SUMS.txt", "id": 11}],
    }
    result.update(changes)
    return result


class DownloadWebReleasesTest(unittest.TestCase):
    def test_start_version_and_all_later_official_versions_are_kept(self):
        items = [
            release(SECOND, "2026-12-02T07:00:00Z"), release(),
            release("materials-2026.11.18-000000000000", "2026-11-18T07:00:00Z"),
            release("materials-2026.12.03-333333333333", "2026-12-03T07:00:00Z", draft=True),
            release("materials-2026.12.04-444444444444", "2026-12-04T07:00:00Z", prerelease=True),
            release("unrelated-release", "2026-12-05T07:00:00Z"),
        ]
        self.assertEqual([FIRST, SECOND], [item["tag_name"] for item in web.select_releases(items, FIRST, SECOND)])

    def test_publication_time_not_tag_date_controls_retention(self):
        older_tag = "materials-2026.11.01-999999999999"
        items = [release(), release(older_tag, "2026-12-02T07:00:00Z")]
        self.assertEqual([FIRST, older_tag], [item["tag_name"] for item in web.select_releases(items, FIRST, older_tag)])

    def test_missing_start_or_latest_outside_retained_versions_fails(self):
        with self.assertRaisesRegex(ValueError, "開始版"):
            web.select_releases([release()], SECOND, FIRST)
        with self.assertRaisesRegex(ValueError, "最新リリース"):
            web.select_releases([release()], FIRST, SECOND)
        with self.assertRaisesRegex(ValueError, "開始版"):
            web.select_releases([release(draft=True)], FIRST, FIRST)

    def test_missing_or_ambiguous_assets_fail(self):
        with self.assertRaisesRegex(ValueError, "1つずつ"):
            web.release_assets(release(assets=[{"name": ASSET, "id": 10}]))
        with self.assertRaisesRegex(ValueError, "1つずつ"):
            web.release_assets(release(assets=[*release()["assets"], {"name": ASSET, "id": 12}]))

    def test_checksum_must_name_the_downloaded_archive_exactly_once(self):
        digest = "a" * 64
        self.assertEqual(digest, web.archive_checksum(f"{digest}  {ASSET}\n", ASSET))
        self.assertEqual(digest, web.archive_checksum(f"{digest.upper()} *{ASSET}\n", ASSET))
        for checksums in [f"{digest}  other.zip\n", f"{digest}  {ASSET}\n{digest}  {ASSET}\n", f"invalid  {ASSET}\n"]:
            with self.subTest(checksums=checksums), self.assertRaisesRegex(ValueError, "一意"):
                web.archive_checksum(checksums, ASSET)

    def test_download_manifest_uses_relative_paths_and_verified_hash(self):
        content = b"test archive"
        digest = hashlib.sha256(content).hexdigest()

        def fake_run(command, **kwargs):
            self.assertIn("repos/owner/repo/releases/assets/10", command)
            kwargs["stdout"].write(content)

        replies = [json.dumps([[release()]]), json.dumps(release()), f"{digest}  {ASSET}\n"]
        with tempfile.TemporaryDirectory() as temporary, patch.object(web, "gh", side_effect=replies), patch.object(web.subprocess, "run", side_effect=fake_run):
            output = Path(temporary)
            manifest = web.download("owner/repo", {"first_release": FIRST}, output)
            self.assertEqual(FIRST, manifest["latest"])
            entry = manifest["releases"][0]
            self.assertEqual(digest, entry["sha256"])
            self.assertEqual(content, (output / entry["archive"]).read_bytes())
            self.assertFalse(Path(entry["archive"]).is_absolute())
            self.assertEqual(manifest, json.loads((output / "index.json").read_text()))

    def test_corrupted_download_does_not_write_manifest(self):
        replies = [json.dumps([[release()]]), json.dumps(release()), f"{'a' * 64}  {ASSET}\n"]

        def fake_run(command, **kwargs):
            kwargs["stdout"].write(b"changed archive")

        with tempfile.TemporaryDirectory() as temporary, patch.object(web, "gh", side_effect=replies), patch.object(web.subprocess, "run", side_effect=fake_run):
            output = Path(temporary)
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                web.download("owner/repo", {"first_release": FIRST}, output)
            self.assertFalse((output / "index.json").exists())


if __name__ == "__main__":
    unittest.main()
