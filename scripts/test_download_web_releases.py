"""Web公開対象版の選択、公開日時順、取得した教材の同一性を検証する。"""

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
    def test_only_official_versions_since_first_release_are_kept(self):
        oldest = "materials-2026.11.18-000000000000"
        items = [
            release(SECOND, "2026-12-02T07:00:00Z"), release(),
            release(oldest, "2026-11-18T07:00:00Z"),
            release("materials-2026.12.03-333333333333", "2026-12-03T07:00:00Z", draft=True),
            release("materials-2026.12.04-444444444444", "2026-12-04T07:00:00Z", prerelease=True),
            release("unrelated-release", "2026-12-05T07:00:00Z"),
        ]
        self.assertEqual([FIRST, SECOND], [item["tag_name"] for item in web.select_releases(items, FIRST, SECOND)])

    def test_publication_time_not_tag_date_controls_order(self):
        older_tag = "materials-2026.11.01-999999999999"
        items = [release(), release(older_tag, "2026-12-02T07:00:00Z")]
        self.assertEqual([FIRST, older_tag], [item["tag_name"] for item in web.select_releases(items, FIRST, older_tag)])

    def test_same_day_versions_are_ordered_by_instant_with_timezone(self):
        earlier = "materials-2026.11.25-ffffffffffff"
        items = [release(), release(earlier, "2026-11-25T14:00:00+09:00")]
        self.assertEqual([earlier, FIRST], [item["tag_name"] for item in web.select_releases(items, earlier, FIRST)])

    def test_missing_start_or_latest_outside_publication_range_fails(self):
        with self.assertRaisesRegex(ValueError, "開始版"):
            web.select_releases([release()], SECOND, FIRST)
        with self.assertRaisesRegex(ValueError, "最新リリース"):
            web.select_releases([release()], FIRST, SECOND)
        with self.assertRaisesRegex(ValueError, "最新リリース"):
            web.select_releases([release(), release(SECOND, "2026-12-02T07:00:00Z")], SECOND, FIRST)
        for changes in ({"draft": True}, {"prerelease": True}, {"tag_name": "unrelated-release"}):
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, "開始版"):
                web.select_releases([release(**changes)], FIRST, FIRST)

    def test_invalid_or_naive_publication_time_fails(self):
        for value in ("invalid", "2026-11-25T07:00:00"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                web.select_releases([release(published=value)], FIRST, FIRST)

    def test_dated_asset_is_supported(self):
        archive, checksum = web.release_assets(release())
        self.assertEqual(ASSET, archive["name"])
        self.assertEqual("SHA256SUMS.txt", checksum["name"])

    def test_config_starts_with_first_release_under_current_teaching_policy(self):
        config = json.loads((web.ROOT / "config/web-publication.json").read_text())
        first = "materials-2026.10.06-19cf0f9441f9"
        previous = "materials-2026.09.30-dea7d5c6b4ca"
        self.assertEqual(first, config["first_release"])
        releases = [release(previous, "2026-09-30T13:28:28Z"), release(first, "2026-10-06T01:55:05Z"), release()]
        self.assertEqual([first, FIRST], [item["tag_name"] for item in web.select_releases(releases, config["first_release"], FIRST)])

    def test_missing_or_ambiguous_assets_fail(self):
        with self.assertRaisesRegex(ValueError, "1つずつ"):
            web.release_assets(release(assets=[{"name": ASSET, "id": 10}]))
        with self.assertRaisesRegex(ValueError, "1つずつ"):
            web.release_assets(release(assets=[*release()["assets"], {"name": ASSET, "id": 12}]))
        for name in ("android1-student-materials.zip", "../android1-student-materials.zip", "android1-student-materials-old.zip"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "1つずつ"):
                web.release_assets(release(assets=[{"name": name, "id": 10}, {"name": "SHA256SUMS.txt", "id": 11}]))

    def test_asset_date_and_id_must_match_expected_format(self):
        with self.assertRaisesRegex(ValueError, "日付"):
            web.release_assets(release(assets=[{"name": "android1-student-materials-2026-11-24.zip", "id": 10}, {"name": "SHA256SUMS.txt", "id": 11}]))
        for value in (0, -1, True, "10"):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "ID"):
                web.release_assets(release(assets=[{"name": ASSET, "id": value}, {"name": "SHA256SUMS.txt", "id": 11}]))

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
            self.assertEqual(ASSET, entry["asset"])
            self.assertEqual(release()["published_at"], entry["published_at"])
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
