"""公開版の保持、配布範囲、ZIPの整合性と失敗時の振る舞いを確認する。"""

import hashlib
import importlib.util
import json
from pathlib import Path
import stat
import tempfile
import unittest
import warnings
from zipfile import ZipFile, ZipInfo


SCRIPT = Path(__file__).resolve().parent / "build-web-textbooks.py"
spec = importlib.util.spec_from_file_location("web_textbooks", SCRIPT)
web = importlib.util.module_from_spec(spec)
spec.loader.exec_module(web)


class WebTextbooksTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.assets = self.root / "assets"
        self.assets.mkdir()
        for name in web.ASSETS:
            (self.assets / name).write_text('{}' if name.endswith('webmanifest') else 'asset', encoding="utf-8")
        self.old = "materials-2026.12.01-" + "a" * 12
        self.new = "materials-2026.12.02-" + "b" * 12
        self.config = {"first_release": self.old, "max_site_bytes": 800000000}
        self.fonts = self.root / "fonts"
        for name in web.FONTS:
            target = self.fonts / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("font or license")
        self.output = self.root / "pages"

    def release(self, version=None, *, overrides=None, extra=None, published_at=None):
        version = version or self.old
        year, month, day, revision = web.version_parts(version)
        asset = f"android1-student-materials-{year}-{month}-{day}.zip"
        prefix = asset[:-4] + "/"
        metadata = {"version": version, "revision": revision + "0" * 28, "asset": asset}
        files = {
            "VERSION.json": json.dumps(metadata),
            "index.html": '<html><body><ul><li lang="ja"><a>日本語 — ここから始める</a></li><li lang="en"><a>English — Start here</a></li></ul></body></html>',
            "docs/one/index.html": self.document("ja", "../assets/textbook.css", "../assets/textbook.js", '<img src="downloads/title.png"><p>本文と&lt;code&gt;を保つ</p>'),
            "docs/en/one/index.html": self.document("en", "../../assets/textbook.css", "../../assets/textbook.js", "<p>English text</p>"),
            "docs/assets/textbook.css": '@font-face { src: url("fonts/font.ttf"); }',
            "docs/assets/textbook.js": "console.log('textbook');",
            "docs/assets/fonts/font.ttf": "font",
            "docs/assets/fonts/OFL.txt": "font license",
            "docs/one/downloads/title.png": "image",
            "docs/one/downloads/App.zip": "app archive",
            "docs/answers.pdf": "answers",
            "teacher/guide.html": "teacher only",
            "samples/App.java": "source",
        }
        files.update(overrides or {})
        path = self.root / f"{version}.zip"
        with ZipFile(path, "w") as zipped:
            for name, data in files.items():
                zipped.writestr(prefix + name, data)
            for name, data in extra or []:
                zipped.writestr(name if isinstance(name, ZipInfo) else prefix + name, data)
        return {"version": version, "archive": path.name, "asset": asset, "published_at": published_at or f"{year}-{month}-{day}T00:00:00Z", "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}

    @staticmethod
    def document(language, css, js, body):
        return (f'<!doctype html><html lang="{language}"><head><title>One — Lesson</title>'
                f'<link rel="stylesheet" href="{css}"><script src="{js}"></script></head>'
                '<body class="textbook" data-progress-key="jec-one-v1"><nav class="language-nav"><span aria-current="page">日本語</span></nav>'
                '<div class="resources"><span aria-current="page">A01：One</span></div>'
                f'<main>{body}</main></body></html>')

    def build(self, releases, latest=None):
        path = self.root / "input.json"
        path.write_text(json.dumps({"latest": latest or releases[-1]["version"], "releases": releases}), encoding="utf-8")
        return web.build(path, self.output, config=self.config, assets_directory=self.assets, fonts_directory=self.fonts)

    def test_preserves_releases_languages_and_original_body_with_separate_progress(self):
        self.build([self.release(), self.release(self.new)])
        old = self.output / f"versions/{self.old}"
        new = self.output / f"versions/{self.new}"
        ja = (old / "docs/one/index.html").read_text()
        en = (old / "docs/en/one/index.html").read_text()
        self.assertIn('<main><img src="downloads/title.png"><p>本文と&lt;code&gt;を保つ</p></main>', ja)
        self.assertIn(f'data-progress-key="web:{self.old}:jec-one-v1"', ja)
        self.assertIn(f'data-progress-key="web:{self.old}:jec-one-v1"', en)
        self.assertIn(f'data-progress-key="web:{self.new}:jec-one-v1"', (new / "docs/one/index.html").read_text())
        entrance = (old / "index.html").read_text()
        self.assertIn('lang="en">English</h2>', entrance)
        self.assertIn('href="docs/en/one/index.html"', entrance)
        self.assertNotIn("日本語A01", entrance)
        root = (self.output / "index.html").read_text()
        self.assertIn(f'href="versions/{self.new}/index.html"', root)
        self.assertIn(f'href="versions/{self.old}/index.html"', root)
        self.assertTrue((self.output / "manifest.webmanifest").is_file())

    def test_publication_excludes_teacher_sources_pdf_and_archives_but_keeps_materials(self):
        self.build([self.release()])
        relative_paths = {path.relative_to(self.output).as_posix() for path in self.output.rglob("*") if path.is_file()}
        self.assertFalse(any("/teacher/" in path or "/samples/" in path or path.endswith((".pdf", ".zip")) for path in relative_paths))
        self.assertIn(f"versions/{self.old}/docs/one/downloads/title.png", relative_paths)
        self.assertIn(f"versions/{self.old}/docs/assets/fonts/OFL.txt", relative_paths)

    def test_checksum_and_version_metadata_must_match(self):
        entry = self.release()
        entry["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.build([entry])
        for field, value in (("version", self.new), ("revision", "b" * 40), ("asset", "other.zip")):
            with self.subTest(field=field):
                data = {"version": self.old, "revision": "a" * 12 + "0" * 28, "asset": "android1-student-materials-2026-12-01.zip"}
                data[field] = value
                entry = self.release(overrides={"VERSION.json": json.dumps(data)})
                with self.assertRaisesRegex(ValueError, "版・revision・asset"):
                    self.build([entry])

    def test_rejects_unsafe_paths_duplicates_and_symbolic_links_even_outside_public_scope(self):
        for path in ("../escape.txt", "/absolute.txt", "docs/../escape.txt", "docs\\escape.txt"):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "パス"):
                self.build([self.release(extra=[(path, "bad")])])
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            entry = self.release(extra=[("samples/App.java", "duplicate")])
        with self.assertRaisesRegex(ValueError, "重複"):
            self.build([entry])
        link = ZipInfo("android1-student-materials-2026-12-01/samples/link")
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        with self.assertRaisesRegex(ValueError, "通常ファイル以外"):
            self.build([self.release(extra=[(link, "../../outside")])])

    def test_broken_link_or_size_limit_keeps_previous_output(self):
        self.build([self.release()])
        before = (self.output / "index.html").read_bytes()
        broken = self.document("ja", "missing.css", "../assets/textbook.js", "<p>broken</p>")
        with self.assertRaisesRegex(ValueError, "リンク先"):
            self.build([self.release(overrides={"docs/one/index.html": broken})])
        self.assertEqual((self.output / "index.html").read_bytes(), before)
        self.config["max_site_bytes"] = 30
        with self.assertRaisesRegex(ValueError, "容量"):
            self.build([self.release()])
        self.assertEqual((self.output / "index.html").read_bytes(), before)

    def test_refuses_missing_latest(self):
        with self.assertRaisesRegex(ValueError, "最新の版"):
            self.build([self.release()], latest=self.new)

    def test_refuses_missing_boundary_and_pre_policy_release(self):
        with self.assertRaisesRegex(ValueError, "公開開始版"):
            self.build([self.release(self.new)])
        self.config["first_release"] = self.new
        with self.assertRaisesRegex(ValueError, "公開開始版より前"):
            self.build([self.release(), self.release(self.new)])

    def test_sorts_by_publication_time_even_with_reverse_tag_order(self):
        earlier = self.release(self.new, published_at="2026-12-02T05:00:00Z")
        later = self.release(self.old, published_at="2026-12-02T14:00:00Z")
        self.config["first_release"] = self.new
        self.build([later, earlier], latest=self.old)
        root = (self.output / "index.html").read_text()
        listing = root.split('<ul class="web-versions">', 1)[1]
        self.assertLess(listing.index(self.old), listing.index(self.new))

    def test_requires_timezone_and_asset_metadata_from_downloader(self):
        entry = self.release(published_at="2026-12-01T00:00:00")
        with self.assertRaisesRegex(ValueError, "タイムゾーン"):
            self.build([entry])
        entry = self.release()
        entry["asset"] = "android1-student-materials.zip"
        with self.assertRaisesRegex(ValueError, "asset"):
            self.build([entry])

    def test_entrance_script_does_not_run_in_textbooks_and_manifest_identity_is_preserved(self):
        self.build([self.release()])
        book = (self.output / f"versions/{self.old}/docs/one/index.html").read_text()
        self.assertNotIn("entrance.js", book)
        self.assertEqual((self.output / "manifest.webmanifest").read_bytes(), (self.assets / "manifest.webmanifest").read_bytes())
        for name in web.FONTS:
            self.assertEqual((self.output / "assets/fonts" / name).read_bytes(), (self.fonts / name).read_bytes())

    def test_rebuild_replaces_only_its_own_output(self):
        entry = self.release()
        self.build([entry])
        self.build([entry])
        (self.output / web.MARKER).unlink()
        with self.assertRaisesRegex(ValueError, "出力先"):
            self.build([entry])


if __name__ == "__main__":
    unittest.main()
