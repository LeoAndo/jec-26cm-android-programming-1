"""正式に公開済みのすべての教材ZIPを、公開日時順に取得する。"""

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
ARCHIVE = re.compile(r"android1-student-materials(?:-\d{4}-\d{2}-\d{2})?\.zip")


def gh(*args):
    return subprocess.check_output(["gh", *args], cwd=ROOT, text=True)


def published_at(release):
    value = datetime.fromisoformat(release["published_at"].replace("Z", "+00:00"))
    if value.tzinfo is None:
        raise ValueError("公開日時にはタイムゾーンが必要です。")
    return value


def select_releases(releases, latest):
    """正式な教材Releaseをすべて保持し、タグの日付ではなく公開日時で並べる。"""
    eligible = {
        release["tag_name"]: release for release in releases
        if not release["draft"] and not release["prerelease"]
        and VERSION.fullmatch(release["tag_name"])
    }
    if latest not in eligible:
        raise ValueError(f"最新リリースがWeb公開対象の教材ではありません：{latest}")
    return sorted(eligible.values(), key=lambda release: (published_at(release), release["tag_name"]))


def release_assets(release):
    archives = [asset for asset in release["assets"] if ARCHIVE.fullmatch(asset["name"])]
    checksums = [asset for asset in release["assets"] if asset["name"] == "SHA256SUMS.txt"]
    if len(archives) != 1 or len(checksums) != 1:
        raise ValueError(f"教材ZIPとSHA256SUMS.txtが1つずつ必要です：{release['tag_name']}")
    dated_asset = "android1-student-materials-" + release["tag_name"][10:20].replace(".", "-") + ".zip"
    if archives[0]["name"] not in {"android1-student-materials.zip", dated_asset}:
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


def download(repo, output):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        raise ValueError("--repo に owner/repository を指定してください。")
    pages = json.loads(gh("api", "--paginate", "--slurp", f"repos/{repo}/releases?per_page=100"))
    releases = [release for page in pages for release in page]
    latest = json.loads(gh("api", f"repos/{repo}/releases/latest"))["tag_name"]
    selected = select_releases(releases, latest)
    output.mkdir(parents=True, exist_ok=True)
    entries = []
    for release in selected:
        archive, checksum = release_assets(release)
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
        })
    manifest = {"latest": latest, "releases": entries}
    (output / "index.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"公開済み教材を取得しました：{len(entries)}版（最新：{latest}）")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=os.environ.get("GH_REPO") or os.environ.get("GITHUB_REPOSITORY", ""))
    parser.add_argument("--output", type=Path, default=ROOT / "dist/web-releases")
    args = parser.parse_args()
    download(args.repo, args.output)


if __name__ == "__main__":
    main()
