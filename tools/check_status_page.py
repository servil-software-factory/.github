#!/usr/bin/env python3
"""Fail if profile/README.md's project-status tables disagree with reality.

Checks (weekly in CI, or run by hand: python3 tools/check_status_page.py):
- Every row of a table with a `Current release` column that names a crates.io
  package in CRATE_MAP: the stated version's base (X.Y.Z, build metadata
  ignored) equals crates.io's max_version base.
- Every servil-software-factory repository linked from the status tables
  exists, is public, and has a non-empty description.
Exit 1 (with one line per problem) on any mismatch. No credentials needed.
"""
import json, re, sys, urllib.request

ORG = "servil-software-factory"
CRATE_MAP = {"BLAKE3-Servil": "blake3-servil", "b3sum": "b3sums", "git-bolt": "git-bolt"}
UA = {"User-Agent": "ssf-status-page-check/1.0"}

def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())

def base(v):
    return v.split("+")[0]

def main():
    text = open("profile/README.md", encoding="utf-8").read()
    problems = []
    in_release_table = False
    linked_repos = set()
    for line in text.splitlines():
        if "| Project |" in line and "Current release" in line:
            in_release_table = True
            continue
        if in_release_table and line.startswith("|") and "---" not in line:
            cells = [c.strip() for c in line.strip("|").split("|")]
            if len(cells) >= 4:
                name = cells[0].strip("*")
                m = re.search(r"`([^`]+)`", cells[3])
                crate = CRATE_MAP.get(name)
                if crate and m:
                    stated = base(m.group(1))
                    try:
                        live = base(get(f"https://crates.io/api/v1/crates/{crate}")["crate"]["max_version"])
                        source = f"crates.io ({crate})"
                    except Exception:
                        # Not published on crates.io (yet): compare with the repo's Cargo.toml.
                        import base64 as b64
                        repo_name = {"git-bolt": "git-bolt"}[name]
                        d = get(f"https://api.github.com/repos/{ORG}/{repo_name}/contents/Cargo.toml")
                        toml = b64.b64decode(d["content"]).decode()
                        live = base(re.search(r'(?m)^version\s*=\s*"([^"]+)"', toml).group(1))
                        source = f"{repo_name}/Cargo.toml"
                    if stated != live:
                        problems.append(f"{name}: page states {stated}, {source} is {live}")
            continue
        if in_release_table and not line.startswith("|"):
            in_release_table = False
        for repo in re.findall(rf"github\.com/{ORG}/([A-Za-z0-9._-]+)", line):
            if repo not in ("profile",):
                linked_repos.add(repo)
    import os
    headers = dict(UA)
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    for repo in sorted(linked_repos):
        req = urllib.request.Request(f"https://api.github.com/repos/{ORG}/{repo}", headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                d = json.loads(r.read().decode())
        except Exception as e:
            problems.append(f"{repo}: cannot fetch repo ({e})")
            continue
        if d.get("private"):
            problems.append(f"{repo}: linked from the public status page but is private")
        if not (d.get("description") or "").strip():
            problems.append(f"{repo}: has no repository description")
    if problems:
        print("status page check FAILED:")
        for p in problems:
            print(" -", p)
        return 1
    print(f"status page check OK ({len(linked_repos)} linked repos, {len(CRATE_MAP)} crate versions verified)")
    return 0

if __name__ == "__main__":
    sys.exit(main())
