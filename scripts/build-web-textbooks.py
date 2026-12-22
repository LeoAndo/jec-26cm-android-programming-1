"""公開済みの学生用ZIPから、版を保持したGitHub Pages用サイトを作る。"""

import argparse
from datetime import datetime
import hashlib
import html
from html.parser import HTMLParser
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import stat
import tempfile
from urllib.parse import quote, unquote, urlsplit
from zipfile import BadZipFile, ZipFile


ROOT = Path(__file__).resolve().parents[1]
VERSION_PATTERN = re.compile(r"materials-(\d{4})\.(\d{2})\.(\d{2})-([0-9a-f]{12})")
BODY_PATTERN = re.compile(r"<body\b(?:[^>\"']|\"[^\"]*\"|'[^']*')*>", re.I)
PROGRESS_PATTERN = re.compile(r"\sdata-progress-key\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s>]+))", re.I)
CSS_URL = re.compile(r"""\burl\(\s*(?P<quote>["']?)(?P<url>.*?)(?P=quote)\s*\)""", re.I | re.S)
FONT_EXTENSIONS = {".ttf", ".otf", ".woff", ".woff2"}
EXTENSIONS = {".html", ".css", ".js", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif", ".svg", ".ico", ".mp4"} | FONT_EXTENSIONS
ASSETS = ("site.css", "manifest.webmanifest", "icon-192.png", "icon-512.png")
FONTS = ("noto-sans-jp/NotoSansJP-wght.ttf", "noto-sans-jp/OFL.txt",
         "roboto-mono/RobotoMono-wght.ttf", "roboto-mono/OFL.txt")
MARKER = "publication.json"
HISTORY_LIMIT = 5


class Document(HTMLParser):
    """生成済みHTMLから表示名とローカルの参照先を読む。本文は再シリアライズしない。"""

    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.language = "ja"
        self.title = ""
        self.unit = ""
        self.links = []
        self.stack = []
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.stack.append((tag, attrs))
        if tag == "html":
            self.language = attrs.get("lang", "ja")
        self.links.extend(attrs[key] for key in ("href", "src", "poster") if attrs.get(key))

    def handle_startendtag(self, tag, attrs):
        self.links.extend(value for key, value in attrs if key in {"href", "src", "poster"} and value)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        if any(tag == "title" for tag, _ in self.stack):
            self.title += data
        in_resources = any("resources" in attrs.get("class", "").split() for _, attrs in self.stack)
        if in_resources and any(attrs.get("aria-current") == "page" and tag == "span" for tag, attrs in self.stack):
            self.unit += data


def version_parts(version):
    match = VERSION_PATTERN.fullmatch(version) if isinstance(version, str) else None
    if not match:
        raise ValueError(f"教材の版の形式が不正です：{version}")
    return match.groups()


def archive_path(name):
    """除外するファイルも含め、ZIP内の危険・曖昧なパスを拒否する。"""
    if not name or "\\" in name or any(ord(char) < 32 for char in name):
        raise ValueError(f"ZIP内のパスが不正です：{name!r}")
    path = name[:-1] if name.endswith("/") else name
    parts = path.split("/")
    if any(part in {"", ".", ".."} or ":" in part for part in parts):
        raise ValueError(f"ZIP内のパスが不正です：{name}")
    return path


def allowed_document(name):
    path = PurePosixPath(name)
    if not name.startswith("docs/") or any(part.startswith(".") or part.lower() in {"teacher", "samples"} for part in path.parts):
        return False
    if path.suffix.lower() in EXTENSIONS:
        return True
    return name.startswith("docs/assets/fonts/") and path.name in {"OFL.txt", "LICENSE", "LICENSE.txt"}


def read_release(entry, manifest_directory, max_bytes):
    version = entry["version"]
    year, month, day, revision_prefix = version_parts(version)
    expected_asset = entry["asset"]
    if expected_asset != f"android1-student-materials-{year}-{month}-{day}.zip":
        raise ValueError(f"ZIP内の版・revision・assetが一致しません：{version}")
    archive = Path(entry["archive"])
    if not archive.is_absolute():
        archive = manifest_directory / archive
    digest = hashlib.sha256()
    with archive.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != entry["sha256"]:
        raise ValueError(f"教材ZIPのSHA-256が一致しません：{version}")
    prefix = expected_asset[:-4] + "/"
    with ZipFile(archive) as zipped:
        names = set()
        entries = {}
        for info in zipped.infolist():
            # ZipInfo.filenameはNUL以降を切り捨てるため、元の名前も調べる。
            name = archive_path(info.orig_filename)
            if name in names:
                raise ValueError(f"ZIP内のパスが重複しています：{name}")
            names.add(name)
            kind = stat.S_IFMT(info.external_attr >> 16)
            if kind not in {0, stat.S_IFREG, stat.S_IFDIR} or (kind == stat.S_IFDIR and not info.is_dir()):
                raise ValueError(f"ZIP内に通常ファイル以外が含まれています：{name}")
            if not (name + "/").startswith(prefix):
                raise ValueError(f"ZIP内のルートフォルダが版と一致しません：{name}")
            if not info.is_dir():
                entries[name[len(prefix):]] = info
        metadata_info = entries.get("VERSION.json")
        if metadata_info is None or metadata_info.file_size > 65536:
            raise ValueError(f"ZIP内に正しいVERSION.jsonがありません：{version}")
        metadata = json.loads(zipped.read(metadata_info))
        revision = metadata.get("revision", "")
        if (metadata.get("version") != version or metadata.get("asset") != expected_asset
                or not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision)
                or not revision.startswith(revision_prefix)):
            raise ValueError(f"ZIP内の版・revision・assetが一致しません：{version}")
        selected = {name: info for name, info in entries.items() if allowed_document(name)}
        if not any(name.endswith("/index.html") for name in selected):
            raise ValueError(f"ZIP内に教科書がありません：{version}")
        # 展開前は1版の入力サイズを制限し、サイト全体はフォント共有後の書き込み時に制限する。
        if sum(info.file_size for info in selected.values()) > max_bytes:
            raise ValueError("Web公開物の容量がmax_site_bytesを超えます。過去版は自動削除しません。")
        files = {name: zipped.read(info) for name, info in selected.items()}
    return files


def relative(target, source):
    return posixpath.relpath(target, posixpath.dirname(source) or ".")


def share_release_fonts(files, version, font_locations):
    """同じ形式・同じ内容のフォントを、入口または最初に収録した版から読む。"""
    aliases = {}
    for name, data in files.items():
        if name.startswith("docs/assets/fonts/") and PurePosixPath(name).suffix.lower() in FONT_EXTENSIONS:
            local = f"versions/{version}/{name}"
            key = (PurePosixPath(name).suffix.lower(), hashlib.sha256(data).digest())
            location = font_locations.setdefault(key, local)
            if location != local:
                aliases[name] = location
    if not aliases:
        return

    # HTMLのpreloadやスクリプトからも直接使う書体は、その版のパスを保つ。
    for name, data in files.items():
        if name.endswith((".html", ".js", ".svg")):
            text = unquote(html.unescape(data.decode("utf-8", errors="replace")))
            aliases = {font: target for font, target in aliases.items() if posixpath.basename(font) not in text}
            if not aliases:
                return

    for name, data in files.items():
        if name.endswith(".css"):
            files[name] = rewrite_font_urls(data.decode("utf-8"), name, version, aliases).encode("utf-8")
    for name in aliases:
        del files[name]


def rewrite_font_urls(css, stylesheet, version, aliases):
    def replace(match):
        url = urlsplit(match["url"])
        if url.scheme or url.netloc or url.path.startswith("/"):
            return match[0]
        source = posixpath.normpath(posixpath.join(posixpath.dirname(stylesheet), unquote(url.path)))
        target = aliases.get(source)
        if target is None:
            return match[0]
        path = relative(target, f"versions/{version}/{stylesheet}")
        return f'url("{url._replace(path=quote(path)).geturl()}")'

    return CSS_URL.sub(replace, css)


def head_links(path):
    return (f'\n<link rel="manifest" href="{relative("manifest.webmanifest", path)}">'
            f'\n<link rel="stylesheet" href="{relative("assets/site.css", path)}">\n')


def decorate(source, path, version):
    """本文・掲載コードを変えず、headとbodyの開始部分だけにWebの導線を加える。"""
    source, count = re.subn(r"</head\s*>", lambda _: head_links(path) + "</head>", source, count=1, flags=re.I)
    body = BODY_PATTERN.search(source)
    if count != 1 or body is None:
        raise ValueError(f"HTMLのhead/bodyが見つかりません：{path}")
    body_tag = body.group()
    progress = PROGRESS_PATTERN.search(body_tag)
    old_key = html.unescape(next(value for value in progress.groups() if value is not None)) if progress else "jec-android1-helloandroid-v1"
    key = html.escape(f"web:{version}:{old_key}", quote=True)
    body_tag = PROGRESS_PATTERN.sub("", body_tag)
    body_tag = body_tag[:-1] + f' data-progress-key="{key}">'
    entrance = relative(f"versions/{version}/index.html", path)
    banner = (f'\n<div class="web-version-banner" lang="ja">'
              f'<span>教材の版：<b>{version}</b></span> '
              f'<a href="{entrance}">この版の単元を選ぶ</a></div>\n')
    return source[:body.start()] + body_tag + banner + source[body.end():]


def portal(path, title, content):
    heading = title.split(" — ", 1)[-1]
    return ('<!doctype html>\n<html lang="ja"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>{html.escape(title)}</title>{head_links(path)}</head>'
            '<body class="web-portal">'
            '<header class="web-topbar"><span class="web-brand">JEC / Androidプログラミング1</span>'
            '<span>授業用教科書 · Java + XML</span></header>'
            f'<main id="main"><h1>{html.escape(heading)}</h1>{content}</main></body></html>\n')


def release_portal(version, files):
    units, guides = [], []
    for path, data in sorted(files.items()):
        if not path.endswith(".html"):
            continue
        source = data.decode("utf-8")
        document = Document(source)
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9-]*", document.language):
            raise ValueError(f"HTMLの言語が不正です：{path}")
        if document.language != "ja":
            continue
        title = document.title.split(" | ", 1)[0].strip() or path
        label = document.unit.strip() or title
        number = re.search(r"\bA(\d+)", document.unit)
        if number is None:
            # 古い版にはサイドバーの現在地がないため、表紙の単元番号を使う。
            number = re.search(r'<(?:span|div) class="unit">(\d+)</(?:span|div)>', source)
        item = (path, label, int(number.group(1)) if number else 9999)
        (units if path.endswith("/index.html") else guides).append(item)
    if not units:
        raise ValueError(f"日本語の単元がありません：{version}")
    content = (f'<p class="web-edition">教材の版：<b>{version}</b></p>'
               '<p><a href="../../index.html">ほかの版を選ぶ</a></p>'
               '<p>授業で使う単元を開いてください。言語は教科書の中で切り替えられます。</p>')
    def unit_label(label, number):
        if number == 9999:
            return html.escape(label)
        label = re.sub(r"^A\d+\s*[：:]\s*", "", label)
        return f'<span class="web-unit-number">A{number:02d}</span><span>{html.escape(label)}</span>'
    content += '<ol class="web-units">' + ''.join(
        f'<li><a href="{html.escape(path, quote=True)}">{unit_label(label, number)}</a></li>'
        for path, label, number in sorted(units, key=lambda item: (item[2], item[0]))) + '</ol>'
    if guides:
        content += '<details><summary>共通資料・復習</summary><ul>' + ''.join(
            f'<li><a href="{html.escape(path, quote=True)}">{html.escape(label)}</a></li>'
            for path, label, _ in guides) + '</ul></details>'
    return portal(f"versions/{version}/index.html", "Androidプログラミング1 — 単元", content)


def check_links(directory, paths):
    for path in sorted(paths):
        file = directory / path
        if path.endswith(".html"):
            links = Document(file.read_text(encoding="utf-8")).links
        elif path.endswith(".css"):
            links = [match["url"] for match in CSS_URL.finditer(file.read_text(encoding="utf-8"))]
        elif path.endswith(".webmanifest"):
            manifest = json.loads(file.read_text(encoding="utf-8"))
            links = [item["src"] for item in manifest.get("icons", [])]
            if manifest.get("start_url"):
                links.append(manifest["start_url"])
        else:
            continue
        for link in links:
            url = urlsplit(link)
            if url.scheme or url.netloc or not url.path:
                continue
            if url.path.startswith("/"):
                raise ValueError(f"ルート絶対パスは公開先のサブパスで使えません：{path} → {link}")
            target = posixpath.normpath(posixpath.join(posixpath.dirname(path), unquote(url.path)))
            if target not in paths and posixpath.join(target, "index.html").removeprefix("./") not in paths:
                raise ValueError(f"Web公開物内にリンク先がありません：{path} → {link}")


def publication_time(entry):
    value = datetime.fromisoformat(entry["published_at"].replace("Z", "+00:00"))
    if value.tzinfo is None:
        raise ValueError("公開日時にはタイムゾーンが必要です。")
    return value


def release_links(entry):
    """入力が同じ版・同じ原本ZIPを指すことを確かめる。URLはWebに掲載しない。"""
    version = entry["version"]
    release_url = entry.get("release_url", "")
    match = re.fullmatch(
        r"https://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/releases/tag/" + re.escape(version),
        release_url if isinstance(release_url, str) else "",
    )
    if not match:
        raise ValueError(f"リリースURLが教材の版と一致しません：{version}")
    download_url = f"https://github.com/{match[1]}/releases/download/{version}/{entry['asset']}"
    if entry.get("download_url") != download_url:
        raise ValueError(f"ダウンロードURLが教材の版・ZIPと一致しません：{version}")
    if not isinstance(entry.get("student_notes"), str):
        raise ValueError(f"学生向けの補足は文字列にしてください：{version}")
    return release_url, download_url


def release_listing(entry, latest):
    version = entry["version"]
    notes = entry["student_notes"].strip()
    # Releaseの補足は文章として表示する。HTMLとしては解釈しない。
    paragraphs = ''.join(
        '<p>' + html.escape(paragraph) + '</p>'
        for paragraph in re.split(r"\n\s*\n", notes)
    ) if notes else '<p>この版には学生向けの補足はありません。</p>'
    badge = '<span class="web-latest">最新</span>' if version == latest else ''
    return (
        '<li><div class="web-release-heading">'
        f'<a class="web-version" href="versions/{version}/index.html">{version}</a>{badge}</div>'
        '<details class="web-release-notes">'
        f'<summary aria-label="{version}のリリースノート">リリースノート</summary>'
        '<div class="web-release-note-body"><h3>学生向けの補足</h3>'
        f'{paragraphs}'
        '</div></details></li>'
    )


def build(manifest_path, output, *, config=None, assets_directory=None, fonts_directory=None):
    manifest_path, output = Path(manifest_path).resolve(), Path(output).absolute()
    config = config if config is not None else json.loads((ROOT / "config/web-publication.json").read_text(encoding="utf-8"))
    assets_directory = Path(assets_directory) if assets_directory is not None else ROOT / "scripts/web-assets"
    fonts_directory = Path(fonts_directory) if fonts_directory is not None else ROOT / "docs/assets/fonts"
    maximum = config["max_site_bytes"]
    if type(maximum) is not int or not 0 < maximum <= 1000000000:
        raise ValueError("max_site_bytesは1GB以下の正の整数にしてください。")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    releases = manifest.get("releases")
    if not isinstance(releases, list) or not releases:
        raise ValueError("公開する教材の版がありません。")
    versions = set()
    for entry in releases:
        version_parts(entry.get("version"))
        if entry["version"] in versions:
            raise ValueError(f"教材の版が重複しています：{entry['version']}")
        versions.add(entry["version"])
        if not isinstance(entry.get("archive"), str) or not entry["archive"] or not re.fullmatch(r"[0-9a-f]{64}", str(entry.get("sha256", ""))):
            raise ValueError(f"ZIPのパスまたはSHA-256が不正です：{entry['version']}")
        publication_time(entry)
        release_links(entry)
    releases = sorted(releases, key=lambda entry: (publication_time(entry), entry["version"]), reverse=True)
    latest = manifest.get("latest")
    if latest not in versions:
        raise ValueError("最新の版が入力に含まれていません。")
    first = config.get("first_release")
    if first not in versions:
        raise ValueError("公開開始版が入力に含まれていません。")
    boundary = publication_time(next(entry for entry in releases if entry["version"] == first))
    if any(publication_time(entry) < boundary for entry in releases):
        raise ValueError("公開開始版より前の教材が入力に含まれています。")
    if output.is_symlink() or (output.exists() and (not output.is_dir() or (any(output.iterdir()) and not (output / MARKER).is_file()))):
        raise ValueError("出力先には空のフォルダか、このスクリプトの生成済みフォルダを指定してください。")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".web-textbooks-", dir=output.parent) as temporary:
        staging = Path(temporary) / "site"
        staging.mkdir()
        paths, total, summaries = set(), 0, []
        def write(path, data):
            nonlocal total
            data = data.encode("utf-8") if isinstance(data, str) else data
            if path in paths:
                raise ValueError(f"Web出力のパスが重複しています：{path}")
            total += len(data)
            if total > maximum:
                raise ValueError("Web公開物の容量がmax_site_bytesを超えます。過去版は自動削除しません。")
            destination = staging / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
            paths.add(path)
        for name in ASSETS:
            source = assets_directory / name
            if source.is_symlink():
                raise ValueError(f"Web共通ファイルにシンボリックリンクは使えません：{name}")
            write(name if name == "manifest.webmanifest" else f"assets/{name}", source.read_bytes())
        font_locations = {}
        for name in FONTS:
            source = fonts_directory / name
            if source.is_symlink():
                raise ValueError(f"Web共通フォントにシンボリックリンクは使えません：{name}")
            target = f"assets/fonts/{name}"
            data = source.read_bytes()
            write(target, data)
            if PurePosixPath(name).suffix.lower() in FONT_EXTENSIONS:
                font_locations.setdefault((PurePosixPath(name).suffix.lower(), hashlib.sha256(data).digest()), target)
        for entry in reversed(releases):
            before = total
            version = entry["version"]
            files = read_release(entry, manifest_path.parent, maximum)
            share_release_fonts(files, version, font_locations)
            for name, data in sorted(files.items()):
                path = f"versions/{version}/{name}"
                write(path, decorate(data.decode("utf-8"), path, version) if name.endswith(".html") else data)
            write(f"versions/{version}/index.html", release_portal(version, files))
            summaries.append({"version": version, "published_at": entry["published_at"], "sha256": entry["sha256"], "bytes": total - before})
        content = ('<p>スマートフォンでもPCでも、ブラウザから教科書を読めます。</p>'
                   f'<p><a class="web-primary" href="versions/{latest}/index.html">最新の公開版を開く</a></p>'
                   f'<p class="web-edition">最新の版：<b>{latest}</b></p>'
                   '<p>授業中は、先生がClassroomで案内した版を使ってください。'
                   f'下の一覧には、公開日時が新しい順に最大{HISTORY_LIMIT}件を表示します。</p>'
                   '<h2>公開している版</h2><ul class="web-versions">' + ''.join(
                       release_listing(entry, latest)
                       for entry in releases[:HISTORY_LIMIT]) + '</ul>'
                   '<details><summary>PCでアプリとして使う（任意）</summary>'
                   '<p>対応ブラウザのメニューから、このサイトをアプリとして追加できます。通常のブラウザ表示でも同じ内容を読めます。閲覧にはインターネット接続が必要です。</p>'
                   '<p>確認済みのチェックは、この端末のブラウザに保存されます。別の端末とは同期しません。</p></details>')
        write("index.html", portal("index.html", "Androidプログラミング1 — 教科書", content))
        write(".nojekyll", "")
        report = {"latest": latest, "releases": list(reversed(summaries)), "max_site_bytes": maximum}
        write(MARKER, json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        check_links(staging, paths)
        # すべて検査してから入れ替える。失敗時に前回生成物を途中まで消さない。
        previous = Path(temporary) / "previous"
        if output.exists():
            output.rename(previous)
        try:
            staging.rename(output)
        except OSError:
            if previous.exists():
                previous.rename(output)
            raise
    report["bytes"] = total
    report["files"] = len(paths)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=ROOT / "dist/pages")
    arguments = parser.parse_args()
    try:
        report = build(arguments.input_manifest, arguments.output)
    except (ValueError, KeyError, TypeError, OSError, BadZipFile) as error:
        parser.exit(1, f"Web教材の生成に失敗しました：{error}\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        lines = ["## Web教科書の公開容量", "", f"全体：{report['bytes']:,} bytes / 上限 {report['max_site_bytes']:,} bytes（{report['files']:,} ファイル）", "", "| 教材の版 | 容量（bytes） |", "| --- | ---: |"]
        lines.extend(f"| {item['version']} | {item['bytes']:,} |" for item in report["releases"])
        with Path(summary).open("a", encoding="utf-8") as stream:
            stream.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
