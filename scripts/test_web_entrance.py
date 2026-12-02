"""Webの版入口の言語導線、旧版の単元順、入口専用JSを検証する。"""

import importlib.util
from html.parser import HTMLParser
from pathlib import Path
import shutil
import subprocess
import unittest


spec = importlib.util.spec_from_file_location("web_entrance", Path(__file__).with_name("build-web-textbooks.py"))
web = importlib.util.module_from_spec(spec)
spec.loader.exec_module(web)


class Elements(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.elements = []
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))


class WebEntranceTest(unittest.TestCase):
    version = "materials-2026.12.02-123456789abc"

    @staticmethod
    def document(language="ja", unit=1, *, current=False):
        number = (f'<div class="resources"><span aria-current="page">A{unit:02d}：Unit {unit}</span></div>'
                  if current else f'<span class="unit">{unit:02d}</span>')
        return (f'<html lang="{language}"><head><title>Unit {unit} — 教科書</title></head>'
                f'<body>{number}</body></html>').encode()

    def test_initial_html_keeps_all_languages_and_hides_only_the_select(self):
        source = web.release_portal(self.version, {
            "docs/one/index.html": self.document(),
            "docs/en/one/index.html": self.document("en"),
            "docs/common/help.html": self.document(),
            "docs/en/common/help.html": self.document("en"),
        }, {"ja": "日本語", "en": "English"})
        elements = Elements(source).elements
        hidden = [(tag, attrs) for tag, attrs in elements if "hidden" in attrs]
        self.assertEqual([("div", {"class": "web-language-control", "hidden": None})], hidden)
        sections = [attrs["id"] for tag, attrs in elements if tag == "section"]
        self.assertEqual(["language-ja", "language-en"], sections)
        hrefs = [attrs["href"] for tag, attrs in elements if tag == "a"]
        for target in ("#language-ja", "#language-en", "docs/one/index.html", "docs/en/one/index.html",
                       "docs/common/help.html", "docs/en/common/help.html"):
            self.assertIn(target, hrefs)
        self.assertIn(("label", {"for": "web-language-select"}), elements)
        self.assertIn(("option", {"value": "en", "lang": "en"}), elements)
        self.assertIn('lang="en">English</h2>', source)

    def test_current_and_legacy_unit_numbers_control_the_order(self):
        source = web.release_portal(self.version, {
            "docs/z/index.html": self.document(unit=1),
            "docs/a/index.html": self.document(unit=10, current=True),
            "docs/b/index.html": self.document(unit=2),
        }, {"ja": "日本語"})
        hrefs = [attrs["href"] for tag, attrs in Elements(source).elements
                 if tag == "a" and attrs["href"].startswith("docs/")]
        self.assertEqual(["docs/z/index.html", "docs/b/index.html", "docs/a/index.html"], hrefs)
        self.assertIn('<span class="web-unit-number">A01</span>', source)
        self.assertIn('<span class="web-unit-number">A10</span><span>Unit 10</span>', source)

    def test_japanese_absent_uses_only_actual_languages(self):
        source = web.release_portal(self.version, {"docs/en/one/index.html": self.document("en")},
                                    {"ja": "日本語", "en": "English"})
        options = [attrs["value"] for tag, attrs in Elements(source).elements if tag == "option"]
        self.assertEqual(["en"], options)

    def test_language_script_is_loaded_only_on_the_release_entrance(self):
        entrance = web.release_portal(self.version, {"docs/one/index.html": self.document()}, {"ja": "日本語"})
        self.assertIn('<script src="../../assets/entrance.js" defer></script>', entrance)
        self.assertNotIn("entrance.js", web.portal("index.html", "教科書", "本文"))
        decorated = web.decorate(self.document().decode(), f"versions/{self.version}/docs/one/index.html", self.version)
        self.assertNotIn("entrance.js", decorated)

    @unittest.skipUnless(shutil.which("node"), "JavaScriptの回帰検証にはNode.jsが必要です。")
    def test_language_selection_javascript(self):
        result = subprocess.run(["node", "--test", str(Path(__file__).with_suffix(".js"))],
                                capture_output=True, text=True)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
