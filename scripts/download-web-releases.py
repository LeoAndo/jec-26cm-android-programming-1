"""Web公開の開始版以降の正式な教材ZIPを、公開日時順に取得する。"""

import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess


ROOT = Path(__file__).resolve().parents[1]
VERSION = re.compile(r"materials-\d{4}\.\d{2}\.\d{2}-[0-9a-f]{12}")
ARCHIVE = re.compile(r"android1-student-materials-\d{4}-\d{2}-\d{2}\.zip")


def gh(*args):
    return subprocess.check_output(["gh", *args], cwd=ROOT, text=True)


def published_at(release):
    value = datetime.fromisoformat(release["published_at"].replace("Z", "+00:00"))
    if value.tzinfo is None:
        raise ValueError("公開日時にはタイムゾーンが必要です。")
    return value


def select_releases(releases, first, latest):
    """開始版以降を、タグの日付ではなく公開日時で選んで並べる。"""
    eligible = {
        release["tag_name"]: release for release in releases
        if not release["draft"] and not release["prerelease"]
        and VERSION.fullmatch(release["tag_name"])
    }
    if first not in eligible:
        raise ValueError(f"Web公開の開始版が正式公開されていません：{first}")
    boundary = published_at(eligible[first])
    selected = [release for release in eligible.values() if published_at(release) >= boundary]
    if latest not in {release["tag_name"] for release in selected}:
        raise ValueError(f"最新リリースがWeb公開対象の教材ではありません：{latest}")
    return sorted(selected, key=lambda release: (published_at(release), release["tag_name"]))


def release_assets(release):
    archives = [asset for asset in release["assets"] if ARCHIVE.fullmatch(asset["name"])]
    checksums = [asset for asset in release["assets"] if asset["name"] == "SHA256SUMS.txt"]
    if len(archives) != 1 or len(checksums) != 1:
        raise ValueError(f"教材ZIPとSHA256SUMS.txtが1つずつ必要です：{release['tag_name']}")
    dated_asset = "android1-student-materials-" + release["tag_name"][10:20].replace(".", "-") + ".zip"
    if archives[0]["name"] != dated_asset:
        raise ValueError(f"教材ZIPの日付が版と一致しません：{release['tag_name']}")
    for asset in [*archives, *checksums]:
        if type(asset["id"]) is not int or asset["id"] <= 0:
            raise ValueError("リリース添付ファイルのIDが不正です。")
    return archives[0], checksums[0]


def archive_checksum(text, name):
    checksums = []
    for line in text.splitlines():
        match = re.fullmatch(r"([0-9a-fA-F]{64}) [ *](.+)", line)
        if match and match.group(2) == name:
            checksums.append(match.group(1).lower())
    if len(checksums) != 1:
        raise ValueError(f"教材ZIPのSHA-256が一意に見つかりません：{name}")
    return checksums[0]


def student_notes(body):
    """Release本文から補足だけを取り出し、段落やコード内の見出しを保つ。"""
    if not isinstance(body, str):
        return ""
    lines, active, fence = [], False, None
    for line in body.splitlines():
        if fence:
            if re.fullmatch(rf" {{0,3}}{re.escape(fence[0])}{{{len(fence)},}}[ \t]*", line):
                fence = None
        else:
            opening = re.match(r" {0,3}(`{3,}|~{3,})(.*)$", line)
            if opening:
                fence = opening[1]
            else:
                heading = re.fullmatch(r" {0,3}(#{1,2})(?:[ \t]+(.*?))?[ \t]*", line)
                if heading:
                    if active:
                        break
                    title = re.sub(r"[ \t]+#+[ \t]*$", "", heading[2] or "")
                    active = heading[1] == "##" and title == "学生向けの補足"
                    continue
        if active:
            lines.append(line)
    return "\n".join(lines).strip()


def release_metadata(repo, release, archive):
    """一覧に載せるURLを、取得した版と教材ZIPに限定する。"""
    version = release["tag_name"]
    base = f"https://github.com/{repo}/releases"
    links = {
        "release_url": (release.get("html_url"), f"{base}/tag/{version}"),
        "download_url": (archive.get("browser_download_url"), f"{base}/download/{version}/{archive['name']}"),
    }
    for value, expected in links.values():
        if value != expected:
            raise ValueError(f"リリースまたは教材ZIPのURLが版と一致しません：{version}")
    return {**{key: value for key, (value, _) in links.items()},
            "student_notes": student_notes(release.get("body"))}


def download(repo, config, output):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        raise ValueError("--repo に owner/repository を指定してください。")
    pages = json.loads(gh("api", "--paginate", "--slurp", f"repos/{repo}/releases?per_page=100"))
    releases = [release for page in pages for release in page]
    latest = json.loads(gh("api", f"repos/{repo}/releases/latest"))["tag_name"]
    selected = select_releases(releases, config["first_release"], latest)
    output.mkdir(parents=True, exist_ok=True)
    entries = []
    for release in selected:
        archive, checksum = release_assets(release)
        metadata = release_metadata(repo, release, archive)
        checksum_text = gh("api", f"repos/{repo}/releases/assets/{checksum['id']}",
                           "-H", "Accept: application/octet-stream")
        expected = archive_checksum(checksum_text, archive["name"])
        relative = Path(release["tag_name"]) / archive["name"]
        target = output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("wb") as destination:
            subprocess.run(
                ["gh", "api", f"repos/{repo}/releases/assets/{archive['id']}",
                 "-H", "Accept: application/octet-stream"],
                cwd=ROOT, stdout=destination, check=True,
            )
        actual = hashlib.sha256(target.read_bytes()).hexdigest()
        if actual != expected:
            raise ValueError(f"教材ZIPのSHA-256が一致しません：{release['tag_name']}")
        entries.append({
            "version": release["tag_name"], "archive": relative.as_posix(),
            "asset": archive["name"], "sha256": expected,
            "published_at": release["published_at"],
            **metadata,
        })
    manifest = {"latest": latest, "releases": entries}
    (output / "index.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"公開済み教材を取得しました：{len(entries)}版（最新：{latest}）")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=os.environ.get("GH_REPO") or os.environ.get("GITHUB_REPOSITORY", ""))
    parser.add_argument("--config", type=Path, default=ROOT / "config/web-publication.json")
    parser.add_argument("--output", type=Path, default=ROOT / "dist/web-releases")
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8"))
    download(args.repo, config, args.output)


if __name__ == "__main__":
    main()
