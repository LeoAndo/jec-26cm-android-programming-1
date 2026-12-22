"""公開版の保持、配布範囲、ZIPの整合性と失敗時の振る舞いを確認する。"""

import hashlib
from html.parser import HTMLParser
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


class ReleaseList(HTMLParser):
    """生成した入口から、各版のリンクと表示内容を読む。"""

    def __init__(self, source):
        super().__init__()
        self.rows = []
        self.in_versions = False
        self.row = None
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "ul" and attrs.get("class") == "web-versions":
            self.in_versions = True
        if tag == "li" and self.in_versions:
            self.row = {"links": [], "tags": [], "text": []}
            self.rows.append(self.row)
        if self.row is not None:
            self.row["tags"].append((tag, attrs))
            if tag == "a":
                self.row["links"].append(attrs["href"])

    def handle_data(self, data):
        if self.row is not None:
            self.row["text"].append(data)

    def handle_endtag(self, tag):
        if tag == "li":
            self.row = None
        if tag == "ul":
            self.in_versions = False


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
        return {
            "version": version, "archive": path.name, "asset": asset,
            "published_at": published_at or f"{year}-{month}-{day}T00:00:00Z",
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "release_url": f"https://github.com/owner/repo/releases/tag/{version}",
            "download_url": f"https://github.com/owner/repo/releases/download/{version}/{asset}",
            "student_notes": "",
        }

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
        self.assertIn('href="docs/one/index.html"', entrance)
        self.assertNotIn('href="docs/en/one/index.html"', entrance)
        self.assertIn('<nav class="language-nav">', ja)
        self.assertIn('<nav class="language-nav">', en)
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

    def test_lesson_video_keeps_its_relative_source_and_requires_its_poster(self):
        video = '<video controls playsinline src="videos/demo.mp4" poster="images/preview.png"></video>'
        lesson = self.document("ja", "../assets/textbook.css", "../assets/textbook.js", video)
        files = {"docs/one/index.html": lesson, "docs/one/videos/demo.mp4": b"lesson video"}
        with self.assertRaisesRegex(ValueError, "images/preview.png"):
            self.build([self.release(overrides=files)])
        files["docs/one/images/preview.png"] = b"preview"
        self.build([self.release(overrides=files)])
        unit = self.output / "versions" / self.old / "docs" / "one"
        self.assertIn(video, (unit / "index.html").read_text())
        self.assertEqual(b"lesson video", (unit / "videos/demo.mp4").read_bytes())
        self.assertEqual(b"preview", (unit / "images/preview.png").read_bytes())

    def test_history_lists_five_newest_releases_and_preserves_older_pages(self):
        versions = [self.old] + [f"materials-2026.12.{day:02d}-bbbbbbbbbbbb" for day in range(2, 7)]
        entries = [self.release(version) for version in versions]
        self.build(entries)
        rows = ReleaseList((self.output / "index.html").read_text()).rows
        self.assertEqual([[f"versions/{version}/index.html"] for version in reversed(versions[1:])],
                         [row["links"] for row in rows])
        older = self.output / "versions" / self.old
        self.assertTrue((older / "index.html").is_file())
        self.assertTrue((older / "docs/one/index.html").is_file())

    def test_each_release_keeps_its_own_links_and_notes_even_on_the_same_day(self):
        same_day = "materials-2026.12.02-" + "c" * 12
        entries = [self.release(), self.release(self.new), self.release(same_day)]
        for index, entry in enumerate(entries):
            entry["student_notes"] = f"この版だけの補足 {index}。"
        self.assertEqual(entries[1]["asset"], entries[2]["asset"])
        self.build(entries)
        rows = ReleaseList((self.output / "index.html").read_text()).rows
        self.assertEqual(3, len(rows))
        for entry in entries:
            with self.subTest(version=entry["version"]):
                row = next(row for row in rows if f'versions/{entry["version"]}/index.html' in row["links"])
                self.assertEqual([
                    f'versions/{entry["version"]}/index.html',
                ], row["links"])
                self.assertIn(entry["student_notes"], "".join(row["text"]))
                for other in entries:
                    if other is not entry:
                        self.assertNotIn(other["student_notes"], "".join(row["text"]))
                details = [attrs for tag, attrs in row["tags"] if tag == "details"]
                self.assertEqual(1, len(details))
                self.assertNotIn("open", details[0])
                self.assertEqual(1, sum(tag == "summary" for tag, _ in row["tags"]))

    def test_empty_notes_show_a_message_without_private_release_links(self):
        for notes in ("", " \n\t "):
            with self.subTest(notes=notes):
                entry = self.release()
                entry["student_notes"] = notes
                self.build([entry])
                row, = ReleaseList((self.output / "index.html").read_text()).rows
                self.assertIn("この版には学生向けの補足はありません。", "".join(row["text"]))
                self.assertEqual([f'versions/{entry["version"]}/index.html'], row["links"])

    def test_notes_preserve_paragraphs_and_line_breaks_without_interpreting_html(self):
        entry = self.release()
        entry["student_notes"] = '1段落目です。\n同じ段落の続き。\n\n<script>alert("bad")</script>\n<img src=x onerror=alert(1)> & 補足'
        self.build([entry])
        root = (self.output / "index.html").read_text()
        self.assertIn('<p>1段落目です。\n同じ段落の続き。</p>', root)
        self.assertIn('<p>&lt;script&gt;alert(&quot;bad&quot;)&lt;/script&gt;\n&lt;img src=x onerror=alert(1)&gt; &amp; 補足</p>', root)
        row, = ReleaseList(root).rows
        self.assertFalse(any(tag in {"script", "img"} for tag, _ in row["tags"]))
        self.assertIn('<script>alert("bad")</script>', "".join(row["text"]))

    def test_invalid_release_links_or_notes_leave_previous_publication_intact(self):
        entry = self.release()
        self.build([entry])
        before = (self.output / "index.html").read_bytes()
        invalid = [
            ("release_url", entry["release_url"].replace(self.old, self.new)),
            ("release_url", "javascript:alert(1)"),
            ("release_url", entry["release_url"].replace("github.com", "github.com.example.test")),
            ("release_url", None),
            ("download_url", entry["download_url"].replace(self.old, self.new)),
            ("download_url", entry["download_url"].replace("owner/repo", "other/repo")),
            ("download_url", entry["download_url"].replace(entry["asset"], "source.zip")),
            ("download_url", "javascript:alert(1)"),
            ("student_notes", None),
        ]
        for field, value in invalid:
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                self.build([{**entry, field: value}])
            self.assertEqual(before, (self.output / "index.html").read_bytes())
        for field in ("release_url", "download_url", "student_notes"):
            with self.subTest(missing=field), self.assertRaises(ValueError):
                self.build([{key: value for key, value in entry.items() if key != field}])
            self.assertEqual(before, (self.output / "index.html").read_bytes())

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

    def test_shared_font_counts_once_against_site_limit_and_keeps_each_license(self):
        name = "noto-sans-jp/NotoSansJP-wght.ttf"
        data = b"shared font" * 8192
        (self.fonts / name).write_bytes(data)
        in_zip = f"docs/assets/fonts/{name}"
        license_file = "docs/assets/fonts/noto-sans-jp/OFL.txt"
        css = f"@font-face {{ src: URL( 'fonts/{name}?v=1#face' ) format('truetype'); }}"
        old = self.release(overrides={in_zip: data, "docs/assets/textbook.css": css, license_file: "old license"})
        new = self.release(self.new, overrides={in_zip: data, "docs/assets/textbook.css": css, license_file: "new license"})

        size = self.build([old, new])["bytes"]
        self.config["max_site_bytes"] = size + 100
        report = self.build([old, new])
        self.assertEqual((self.output / "assets/fonts" / name).read_bytes(), data)
        for version, expected_license in ((self.old, "old license"), (self.new, "new license")):
            edition = self.output / "versions" / version
            self.assertFalse((edition / in_zip).exists())
            self.assertIn(f'url("../../../../assets/fonts/{name}?v=1#face")',
                          (edition / "docs/assets/textbook.css").read_text())
            self.assertEqual((edition / license_file).read_text(), expected_license)
        self.assertEqual(report["bytes"], sum(f.stat().st_size for f in self.output.rglob("*") if f.is_file()))

    def test_old_font_revision_shares_with_its_first_edition_and_retains_direct_links(self):
        name = "noto-sans-jp/NotoSansJP-wght.ttf"
        in_zip = f"docs/assets/fonts/{name}"
        css_file = "docs/assets/textbook.css"
        files = {in_zip: b"earlier font revision", css_file: f"@font-face {{ src: url(fonts/{name}); }}"}
        old = self.release(overrides=files)
        new = self.release(self.new, overrides=files)
        self.build([old, new])
        old_root = self.output / "versions" / self.old
        new_root = self.output / "versions" / self.new
        self.assertEqual((old_root / in_zip).read_bytes(), files[in_zip])
        self.assertFalse((new_root / in_zip).exists())
        self.assertIn(f'url("../../../{self.old}/{in_zip}")', (new_root / css_file).read_text())

        # 教科書がフォントを直接先読みする版では、CSSと先読みが同じURLを使う。
        book = self.document("ja", "../assets/textbook.css", "../assets/textbook.js", "<p>one</p>")
        preload = f'<link rel="preload" as="font" href="../assets/fonts/{name}">'
        new = self.release(self.new, overrides={**files, "docs/one/index.html": book.replace("</head>", preload + "</head>")})
        self.build([old, new])
        self.assertEqual((new_root / in_zip).read_bytes(), files[in_zip])
        self.assertEqual((new_root / css_file).read_text(), files[css_file])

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
        entry["download_url"] = f'https://github.com/owner/repo/releases/download/{self.old}/{entry["asset"]}'
        with self.assertRaisesRegex(ValueError, "asset"):
            self.build([entry])

    def test_entrance_script_does_not_run_in_textbooks_and_manifest_identity_is_preserved(self):
        self.build([self.release()])
        book = (self.output / f"versions/{self.old}/docs/one/index.html").read_text()
        self.assertNotIn("entrance.js", book)
        self.assertFalse((self.output / "assets/entrance.js").exists())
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
