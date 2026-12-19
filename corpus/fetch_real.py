#!/usr/bin/env python3
"""
Collect real-world sshd_config files from public GitHub repositories.

Discovery uses Sourcegraph's public search API; files are downloaded from
raw.githubusercontent.com at a pinned commit so the sample is reproducible.

    python3 corpus/fetch_real.py --limit 40

Output: corpus_real/<id>/sshd_config and meta.json (repo, path, commit, url).
A manifest is written to corpus_real/manifest.json.
"""

import argparse
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "corpus_real"

UA = {"User-Agent": "verification-gap-research/1.0"}


def sg_search(query, count=100, timeout=90):
    url = "https://sourcegraph.com/.api/search/stream?" + urllib.parse.urlencode({
        "q": query,
        "v": "V3",
        "t": "keyword",
        "display": str(count),
    })
    req = urllib.request.Request(url, headers=UA)
    raw = urllib.request.urlopen(req, timeout=timeout).read().decode(
        "utf-8", "replace"
    )
    results = []
    event = None
    for block in raw.split("\n\n"):
        lines = block.splitlines()
        name = None
        data = []
        for line in lines:
            if line.startswith("event: "):
                name = line[7:].strip()
            elif line.startswith("data: "):
                data.append(line[6:])
        if name != "matches" or not data:
            continue
        try:
            payload = json.loads("\n".join(data))
        except json.JSONDecodeError:
            continue
        for item in payload:
            results.append(item)
    return results


def normalise(item):
    repo = item.get("repository") or item.get("repo") or ""
    if isinstance(repo, dict):
        repo = repo.get("name", "")
    repo = repo.replace("github.com/", "", 1)
    path = item.get("path", "")
    commit = item.get("commit") or item.get("commitID") or ""
    if isinstance(commit, dict):
        commit = commit.get("oid", "")
    return repo, path, commit


def download(repo, commit, path):
    url = f"https://raw.githubusercontent.com/{repo}/{commit}/{path}"
    req = urllib.request.Request(url, headers=UA)
    return urllib.request.urlopen(req, timeout=60).read()


def looks_like_config(text):
    if len(text) < 120 or len(text) > 60000:
        return False
    if "\x00" in text:
        return False
    active = [
        line for line in text.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    return len(active) >= 3


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=40)
    args = ap.parse_args()

    queries = [
        'context:global file:^sshd_config$ count:200',
        'context:global file:sshd_config$ PermitRootLogin count:200',
        'context:global file:sshd_config$ Include count:200',
        'context:global file:sshd_config$ Match count:200',
    ]

    seen = set()
    candidates = []
    for q in queries:
        try:
            items = sg_search(q)
        except Exception as exc:  # noqa: BLE001
            print(f"query failed: {q}: {exc}", file=sys.stderr)
            continue
        for item in items:
            repo, path, commit = normalise(item)
            if not repo or not path or not commit:
                continue
            if not path.endswith("sshd_config"):
                continue
            key = (repo, path)
            if key in seen:
                continue
            seen.add(key)
            candidates.append((repo, path, commit))
        print(f"{len(candidates)} candidates after: {q}", file=sys.stderr)
        if len(candidates) >= args.limit * 4:
            break

    if OUT.exists():
        for child in OUT.iterdir():
            if child.is_dir():
                import shutil
                shutil.rmtree(child)
    OUT.mkdir(parents=True, exist_ok=True)

    manifest = []
    idx = 0
    for repo, path, commit in candidates:
        if idx >= args.limit:
            break
        try:
            blob = download(repo, commit, path)
        except Exception as exc:  # noqa: BLE001
            print(f"skip {repo}/{path}: {exc}", file=sys.stderr)
            continue
        try:
            text = blob.decode("utf-8")
        except UnicodeDecodeError:
            text = blob.decode("latin-1")
        if not looks_like_config(text):
            continue

        idx += 1
        cid = f"D{idx:02d}"
        d = OUT / cid
        d.mkdir()
        (d / "sshd_config").write_text(text, encoding="utf-8")
        meta = {
            "group": "D",
            "kind": "real_world",
            "repo": repo,
            "path": path,
            "commit": commit,
            "url": f"https://github.com/{repo}/blob/{commit}/{path}",
            "bytes": len(blob),
            "has_include": bool(re.search(r"^\s*Include\b", text, re.M)),
            "has_match": bool(re.search(r"^\s*Match\b", text, re.M)),
        }
        (d / "meta.json").write_text(
            json.dumps(meta, indent=2, sort_keys=True), encoding="utf-8"
        )
        manifest.append({"case": cid, **meta})
        print(f"{cid} {repo}/{path}", file=sys.stderr)

    (OUT / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    print(f"collected {len(manifest)} files into {OUT}")


if __name__ == "__main__":
    main()
