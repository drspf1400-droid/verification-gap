#!/usr/bin/env python3
"""
Check the licence of every repository in the real-world sample.

Uses the GitHub licence endpoint, which reports the detected licence or 404
when no licence file is present. Results are written to
corpus_real/licenses.json and a short summary is printed.

Usage: python3 tools/check_licenses.py
"""

import json
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "corpus_real" / "manifest.json"
OUT = ROOT / "corpus_real" / "licenses.json"

UA = {"User-Agent": "verification-gap-research/1.0"}


def get(url):
    req = urllib.request.Request(url, headers=UA)
    return urllib.request.urlopen(req, timeout=30)


def main():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    repos = sorted({m["repo"] for m in manifest})

    results = {}
    for i, repo in enumerate(repos, start=1):
        if "/" not in repo:
            results[repo] = {"status": "not-github"}
            continue
        url = f"https://api.github.com/repos/{repo}/license"
        try:
            with get(url) as resp:
                data = json.load(resp)
            lic = data.get("license") or {}
            results[repo] = {
                "status": "ok",
                "spdx": lic.get("spdx_id"),
                "name": lic.get("name"),
                "path": data.get("path"),
            }
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                results[repo] = {"status": "no-license-file"}
            elif exc.code == 403:
                results[repo] = {"status": "rate-limited"}
            else:
                results[repo] = {"status": f"http-{exc.code}"}
        except Exception as exc:  # noqa: BLE001
            results[repo] = {"status": f"error: {exc}"}

        if i % 10 == 0:
            print(f"checked {i}/{len(repos)}", flush=True)
        time.sleep(0.2)

    OUT.write_text(
        json.dumps(results, indent=2, sort_keys=True), encoding="utf-8"
    )

    counts = {}
    for r in results.values():
        key = r.get("spdx") or r["status"]
        counts[key] = counts.get(key, 0) + 1

    print()
    for key, n in sorted(counts.items(), key=lambda kv: -kv[1]):
        print(f"{n:3d}  {key}")

    bad = [
        repo for repo, r in results.items()
        if r["status"] != "ok" or r.get("spdx") in (None, "NOASSERTION")
    ]
    if bad:
        print("\nrepositories without a detected licence:")
        for repo in bad:
            print(f"  - {repo}: {results[repo].get('spdx') or results[repo]['status']}")

    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()
