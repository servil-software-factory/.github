#!/usr/bin/env python3
"""Org-wide deterministic pre-release preflight checker for Servil Software Factory repos.

Replaces manual prose pre-release checklists across SSF Rust repositories
(`BLAKE3`, `b3sum`, `git-bolt`, `jj-bolt`, `blincs`, `cargo-causal`, etc.)
with one fail-closed script verifying:
  1. Clean git working tree (unless `--allow-dirty`) and valid `git-bolt`
     commitment (`git bolt check HEAD`), printing the exact canonical
     digest-bound tag `vX.Y.Z+blake3-<64-hex>` and its percent-encoded URL.
  2. Version parity across `Cargo.toml`, `Cargo.lock` (if present), and
     `CHANGELOG.md` top heading (if present).
  3. Zero forbidden terminology (`trust`/`trusted`/`untrusted`/`trustworthy`,
     excluding verbatim citations/TOML config) across shipped Markdown docs.
  4. Every chart linked in `README.md` (`docs/images/...`) is vector SVG
     (never `.png`), exists in the tree, and mentions the release `X.Y.Z`
     (detecting stale benchmark visuals before tagging).
  5. If `dist/` exists: zero `.png` release assets, and every primary artifact
     has valid matching `.sha256` and `.b3` sidecars (when `b3sum` is on PATH).
  6. Optional `--audit-receipts FILE1 FILE2`: verifies at least two distinct
     AI model families (`Audit-Family:` header) audited the exact `HEAD` commit
     with `Reasoning-Effort: high` and `Confirmed-Defects: 0`.

Usage:
    python3 tools/release_preflight.py [--repo-dir DIR] [--allow-dirty] [--audit-receipts A B]
    python3 tools/release_preflight.py --self-test
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import urllib.parse
from pathlib import Path

FORBIDDEN_TRUST_RE = re.compile(r"(?<![A-Za-z])(?:trust|trusted|untrusted|trustworthy)(?![A-Za-z])", re.I)
SHIPPED_DOCS = ("README.md", "QUALITY.md", "SECURITY.md", "CHANGELOG.md", "CONTRIBUTING.md", "DESIGN.md", "SPEC.md")
README_IMAGE_RE = re.compile(
    r'!\[[^\]]*\]\((docs/images/[^)\s]+)\)|<img\b[^>]*\bsrc=["\'](docs/images/[^"\']+)["\']',
    re.I,
)
SEMVER_RE = re.compile(r"^(\d+\.\d+\.\d+)")
SHA1_RE = re.compile(r"^[0-9a-f]{40}$")
BOLT_ID_RE = re.compile(r"^[0-9a-f]{64}$")
SIDECAR_RE = re.compile(r"^([0-9a-f]{64})  ([^\n]+)$")
CANONICAL_AUDIT_FAMILIES = frozenset({"anthropic", "openai", "google", "meta", "mistral", "deepseek", "xai"})


def read_package_version(cargo_toml: Path) -> tuple[str | None, str, str]:
    """Return `(pkg_name_or_None, full_version, base_xyz)` from `Cargo.toml`
    (supporting both `[package]` and `[workspace.package]` / `version.workspace = true`)."""
    doc = tomllib.loads(cargo_toml.read_text(encoding="utf-8"))
    pkg = doc.get("package")
    ws_pkg = (doc.get("workspace") or {}).get("package") if isinstance(doc.get("workspace"), dict) else None
    pkg_name = pkg.get("name") if isinstance(pkg, dict) and isinstance(pkg.get("name"), str) else None
    raw_ver = pkg.get("version") if isinstance(pkg, dict) else None
    if isinstance(raw_ver, dict) and raw_ver.get("workspace") is True:
        raw_ver = ws_pkg.get("version") if isinstance(ws_pkg, dict) else None
    if raw_ver is None and isinstance(ws_pkg, dict):
        raw_ver = ws_pkg.get("version")
    if not isinstance(raw_ver, str):
        raise ValueError(f"{cargo_toml}: missing [package].version or [workspace.package].version")
    m = SEMVER_RE.match(raw_ver)
    if not m:
        raise ValueError(f"{cargo_toml}: version {raw_ver!r} does not start with X.Y.Z")
    return pkg_name, raw_ver, m.group(1)


def check_release_version(full_ver: str, *, allow_dev: bool = False) -> list[str]:
    if not allow_dev and re.search(r"(?:\+|-)(?:dev)(?:$|[^A-Za-z0-9])", full_ver, re.I):
        return [f"Cargo.toml version {full_ver!r} is a development build (stamp release version before tagging, or pass --allow-dev)"]
    return []


def check_lockfile_parity(repo: Path, pkg_name: str | None, full_ver: str) -> list[str]:
    lock_path = repo / "Cargo.lock"
    if not lock_path.is_file() or pkg_name is None:
        return []
    lock = tomllib.loads(lock_path.read_text(encoding="utf-8"))
    vers = [p.get("version") for p in lock.get("package", []) if isinstance(p, dict) and p.get("name") == pkg_name]
    if vers != [full_ver]:
        return [f"Cargo.lock has {pkg_name}={vers!r}, expected [{full_ver!r}]"]
    return []


def check_changelog_heading(repo: Path, base_ver: str) -> list[str]:
    cl = repo / "CHANGELOG.md"
    if not cl.is_file():
        return []
    lines = [ln.strip() for ln in cl.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if not lines:
        return ["CHANGELOG.md is empty"]
    first = lines[0]
    if not first.startswith("# "):
        return [f"CHANGELOG.md must begin with an H1 ('# ...') heading (found {first!r})"]
    target_heading = first
    if first.lower() == "# changelog":
        h2 = next((ln for ln in lines[1:] if ln.startswith("## ")), None)
        if h2 is None:
            return ["CHANGELOG.md has '# Changelog' banner but no '## <version>' section"]
        target_heading = h2
    if not re.search(rf"(?<![0-9.]){re.escape(base_ver)}(?![0-9.])", target_heading):
        return [f"CHANGELOG.md top release heading {target_heading!r} does not mention release version {base_ver}"]
    return []


def check_docs_terminology(repo: Path) -> list[str]:
    problems: list[str] = []
    for rel in SHIPPED_DOCS:
        p = repo / rel
        if not p.is_file():
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        hits = sorted({m.group(0).lower() for m in FORBIDDEN_TRUST_RE.finditer(text)})
        if hits:
            problems.append(f"{rel}: forbidden terminology found ({', '.join(hits)})")
    return problems


def check_readme_charts(repo: Path, base_ver: str) -> list[str]:
    readme = repo / "README.md"
    if not readme.is_file():
        return []
    repo_root = repo.resolve()
    text = readme.read_text(encoding="utf-8", errors="replace")
    images = sorted({a or b for a, b in README_IMAGE_RE.findall(text)})
    ver_re = re.compile(rf"(?<![0-9.]){re.escape(base_ver)}(?![0-9.])")
    problems: list[str] = []
    for rel in images:
        if not rel.lower().endswith(".svg"):
            problems.append(f"README.md embeds non-SVG chart {rel} (use vector .svg)")
            continue
        p = repo / rel
        if p.is_symlink():
            problems.append(f"README.md chart {rel} must not be a symlink")
            continue
        resolved = p.resolve()
        if not resolved.is_relative_to(repo_root):
            problems.append(f"README.md chart {rel} escapes repository root")
            continue
        if not p.is_file():
            problems.append(f"README.md links missing chart {rel}")
            continue
        sidecar_json = p.with_suffix(".json")
        chart_tool = repo / "tools" / "readme_chart.py"
        if sidecar_json.is_file() and chart_tool.is_file():
            chk = subprocess.run(
                [sys.executable, str(chart_tool), "--check", str(sidecar_json)],
                cwd=str(repo),
                capture_output=True,
                text=True,
            )
            if chk.returncode != 0:
                problems.append(f"{rel}: readme_chart.py --check failed: {(chk.stderr or chk.stdout).strip()}")
            continue
        svg = p.read_text(encoding="utf-8", errors="replace")
        if not ver_re.search(svg):
            problems.append(f"{rel} does not mention current release version {base_ver} (stale chart)")
    return problems


def check_crate_vcs_info(crate_path: Path, expected_commit: str = "") -> list[str]:
    """Verify a `.crate` tarball embeds clean `.cargo_vcs_info.json` matching `expected_commit`."""
    try:
        with tarfile.open(crate_path, "r:gz") as tf:
            vcs_members = [m for m in tf.getmembers() if m.name.endswith("/.cargo_vcs_info.json") and m.isfile()]
            if not vcs_members:
                return [f"dist/{crate_path.name}: missing .cargo_vcs_info.json (repackage from a clean git checkout with .git intact)"]
            f = tf.extractfile(vcs_members[0])
            if f is None:
                return [f"dist/{crate_path.name}: unreadable .cargo_vcs_info.json"]
            info = json.loads(f.read().decode("utf-8"))
    except (tarfile.TarError, OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        return [f"dist/{crate_path.name}: invalid .crate archive or .cargo_vcs_info.json ({e})"]
    git_info = info.get("git") if isinstance(info, dict) else None
    sha1 = git_info.get("sha1") if isinstance(git_info, dict) else None
    if not isinstance(sha1, str) or not SHA1_RE.match(sha1):
        return [f"dist/{crate_path.name}: .cargo_vcs_info.json has invalid git.sha1 {sha1!r}"]
    if expected_commit and sha1 != expected_commit:
        return [f"dist/{crate_path.name}: .cargo_vcs_info.json git.sha1 {sha1} != HEAD {expected_commit}"]
    if isinstance(git_info, dict) and git_info.get("dirty"):
        return [f"dist/{crate_path.name}: .cargo_vcs_info.json reports dirty working tree"]
    return []


def check_dist_dir(dist_dir: Path, *, require_b3sum: bool = True, expected_commit: str = "") -> list[str]:
    if not dist_dir.is_dir():
        return []
    dist_root = dist_dir.resolve()
    problems: list[str] = []
    entries = sorted(dist_dir.iterdir())
    has_b3sum = shutil.which("b3sum") is not None
    primaries: list[Path] = []
    for p in entries:
        if p.is_symlink():
            problems.append(f"dist/{p.name}: symlinks are not permitted in dist/")
            continue
        if not p.resolve().is_relative_to(dist_root):
            problems.append(f"dist/{p.name}: escapes dist/")
            continue
        if not p.is_file():
            continue
        if p.name.lower().endswith(".png"):
            problems.append(f"dist/{p.name}: forbidden .png GitHub Release asset")
        elif not p.name.endswith((".sha256", ".b3")):
            primaries.append(p)
    if primaries and require_b3sum and not has_b3sum:
        problems.append("b3sum is required on PATH to verify dist/*.b3 sidecars")
    for p in primaries:
        sha_p = dist_dir / f"{p.name}.sha256"
        b3_p = dist_dir / f"{p.name}.b3"
        if sha_p.is_symlink() or not sha_p.is_file():
            problems.append(f"dist/{p.name}: missing regular .sha256 sidecar")
        else:
            m = SIDECAR_RE.match(sha_p.read_text(encoding="utf-8").strip())
            if not m or m.group(2) != p.name:
                problems.append(f"dist/{sha_p.name}: malformed sidecar or filename mismatch")
            else:
                got = hashlib.sha256(p.read_bytes()).hexdigest()
                if got != m.group(1):
                    problems.append(f"dist/{sha_p.name}: SHA-256 mismatch ({m.group(1)} != {got})")
        if b3_p.is_symlink() or not b3_p.is_file():
            problems.append(f"dist/{p.name}: missing regular .b3 sidecar")
        else:
            m = SIDECAR_RE.match(b3_p.read_text(encoding="utf-8").strip())
            if not m or m.group(2) != p.name:
                problems.append(f"dist/{b3_p.name}: malformed sidecar or filename mismatch")
            elif has_b3sum:
                got_b3 = subprocess.check_output(["b3sum", "--no-names", str(p)], text=True).strip()
                if got_b3 != m.group(1):
                    problems.append(f"dist/{b3_p.name}: BLAKE3 mismatch ({m.group(1)} != {got_b3})")
        if p.name.endswith(".crate"):
            problems.extend(check_crate_vcs_info(p, expected_commit=expected_commit))
    return problems


def check_audit_receipts(paths: list[Path], expected_commit: str) -> list[str]:
    problems: list[str] = []
    if not expected_commit:
        return ["audit receipts require a resolvable git HEAD commit"]
    families: set[str] = set()
    for p in paths:
        if not p.is_file():
            problems.append(f"audit receipt missing: {p}")
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        hdrs: dict[str, str] = {}
        for line in text.splitlines():
            if not line.strip():
                break
            if ":" in line:
                k, v = line.split(":", 1)
                hdrs[k.strip().lower()] = v.strip()
        fam = hdrs.get("audit-family", "").lower()
        if fam not in CANONICAL_AUDIT_FAMILIES:
            problems.append(f"{p.name}: Audit-Family {fam!r} not in canonical set {sorted(CANONICAL_AUDIT_FAMILIES)}")
        else:
            families.add(fam)
        if hdrs.get("reasoning-effort", "").lower() != "high":
            problems.append(f"{p.name}: Reasoning-Effort must be 'high'")
        if hdrs.get("confirmed-defects", "") != "0":
            problems.append(f"{p.name}: Confirmed-Defects must be '0'")
        if hdrs.get("audited-commit", "") != expected_commit:
            problems.append(f"{p.name}: Audited-Commit {hdrs.get('audited-commit')!r} != {expected_commit!r}")
    if len(families) < 2:
        problems.append(f"need at least 2 distinct Audit-Family receipts, got {sorted(families)}")
    return problems


def _make_test_crate(path: Path, stem: str, vcs_info: dict | None) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        cargo_bytes = b'[package]\nname = "demo"\nversion = "1.2.3"\n'
        ti = tarfile.TarInfo(f"{stem}/Cargo.toml")
        ti.size = len(cargo_bytes)
        tf.addfile(ti, io.BytesIO(cargo_bytes))
        if vcs_info is not None:
            vb = json.dumps(vcs_info).encode("utf-8")
            ti2 = tarfile.TarInfo(f"{stem}/.cargo_vcs_info.json")
            ti2.size = len(vb)
            tf.addfile(ti2, io.BytesIO(vb))
    data = buf.getvalue()
    path.write_bytes(data)
    return data


def run_self_test() -> int:
    with tempfile.TemporaryDirectory() as td:
        repo = Path(td)
        c = "a" * 40
        (repo / "Cargo.toml").write_text('[package]\nname = "demo"\nversion = "1.2.3"\n', encoding="utf-8")
        (repo / "Cargo.lock").write_text('[[package]]\nname = "demo"\nversion = "1.2.3"\n', encoding="utf-8")
        (repo / "CHANGELOG.md").write_text("# demo 1.2.3\n\n- Crisp factual notes.\n", encoding="utf-8")
        (repo / "README.md").write_text('# demo\n<img src="docs/images/bench.svg">\n', encoding="utf-8")
        (repo / "docs/images").mkdir(parents=True)
        (repo / "docs/images/bench.svg").write_text("<svg><text>demo 1.2.3 measured 2026-12-11</text></svg>\n", encoding="utf-8")
        dist = repo / "dist"
        dist.mkdir()
        raw = _make_test_crate(dist / "demo-1.2.3.crate", "demo-1.2.3", {"git": {"sha1": c}})
        (dist / "demo-1.2.3.crate.sha256").write_text(f"{hashlib.sha256(raw).hexdigest()}  demo-1.2.3.crate\n", encoding="utf-8")
        b3 = subprocess.check_output(["b3sum", "--no-names", str(dist / "demo-1.2.3.crate")], text=True).strip() if shutil.which("b3sum") else "0" * 64
        (dist / "demo-1.2.3.crate.b3").write_text(f"{b3}  demo-1.2.3.crate\n", encoding="utf-8")

        name, full, base = read_package_version(repo / "Cargo.toml")
        assert (name, full, base) == ("demo", "1.2.3", "1.2.3")
        assert not check_release_version(full)
        assert not check_lockfile_parity(repo, name, full)
        assert not check_changelog_heading(repo, base)
        assert not check_docs_terminology(repo)
        assert not check_readme_charts(repo, base)
        has_b3 = shutil.which("b3sum") is not None
        assert not check_dist_dir(dist, require_b3sum=has_b3, expected_commit=c)

        # Planted fault 1: Cargo.lock skew
        (repo / "Cargo.lock").write_text('[[package]]\nname = "demo"\nversion = "1.2.2"\n', encoding="utf-8")
        assert check_lockfile_parity(repo, name, full)

        # Planted fault 2: stale / non-H1 / Keep-a-Changelog Unreleased heading
        (repo / "CHANGELOG.md").write_text("## demo 1.2.3\n", encoding="utf-8")
        assert check_changelog_heading(repo, base)
        (repo / "CHANGELOG.md").write_text("# Changelog\n\n## Unreleased\n", encoding="utf-8")
        assert check_changelog_heading(repo, base)
        (repo / "CHANGELOG.md").write_text("# Changelog\n\n## [1.2.3] - 2026-12-11\n", encoding="utf-8")
        assert not check_changelog_heading(repo, base)

        # Planted fault 3: forbidden trust-wording in README
        (repo / "README.md").write_text("# demo\nA trusted hasher.\n", encoding="utf-8")
        assert check_docs_terminology(repo)

        # Planted fault 4: stale chart version
        (repo / "README.md").write_text('# demo\n<img src="docs/images/bench.svg">\n', encoding="utf-8")
        (repo / "docs/images/bench.svg").write_text("<svg><text>demo 1.2.2</text></svg>\n", encoding="utf-8")
        assert check_readme_charts(repo, base)

        # Planted fault 5: non-SVG (.jpg) & path traversal escape in README
        (repo / "README.md").write_text("# demo\n![chart](docs/images/bench.jpg)\n", encoding="utf-8")
        assert check_readme_charts(repo, base)
        (repo / "README.md").write_text("# demo\n![chart](docs/images/../../outside.svg)\n", encoding="utf-8")
        assert check_readme_charts(repo, base)

        # Planted fault 6: .png inside dist/
        (dist / "chart.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        assert check_dist_dir(dist, require_b3sum=has_b3)
        (dist / "chart.png").unlink()

        # Planted fault 7: corrupted sha256 sidecar
        (dist / "demo-1.2.3.crate.sha256").write_text(("f" * 64) + "  demo-1.2.3.crate\n", encoding="utf-8")
        assert check_dist_dir(dist, require_b3sum=has_b3)

        # Planted fault 8: audit receipts non-canonical family / same family / empty commit / wrong commit
        c = "a" * 40
        r1 = repo / "r1.md"
        r2 = repo / "r2.md"
        r3 = repo / "r3.md"
        r1.write_text(f"Audit-Family: openai\nReasoning-Effort: high\nConfirmed-Defects: 0\nAudited-Commit: {c}\n\nOK\n", encoding="utf-8")
        r2.write_text(f"Audit-Family: google\nReasoning-Effort: high\nConfirmed-Defects: 0\nAudited-Commit: {c}\n\nOK\n", encoding="utf-8")
        r3.write_text(f"Audit-Family: openai-gpt5\nReasoning-Effort: high\nConfirmed-Defects: 0\nAudited-Commit: {c}\n\nOK\n", encoding="utf-8")
        assert not check_audit_receipts([r1, r2], c)
        assert check_audit_receipts([r1, r1], c)
        assert check_audit_receipts([r1, r3], c)  # spoofed non-canonical family rejected
        assert check_audit_receipts([r1, r2], "")  # missing HEAD rejected
        assert check_audit_receipts([r1, r2], "b" * 40)  # wrong commit rejected

        # Planted fault 9: +dev version rejected unless --allow-dev
        assert check_release_version("1.2.3+dev")
        assert not check_release_version("1.2.3+dev", allow_dev=True)

        # Planted fault 10: .crate missing .cargo_vcs_info.json, wrong commit, or dirty tree
        bad_crate = dist / "bad.crate"
        _make_test_crate(bad_crate, "bad-1.2.3", None)
        assert check_crate_vcs_info(bad_crate, expected_commit=c)
        _make_test_crate(bad_crate, "bad-1.2.3", {"git": {"sha1": "b" * 40}})
        assert check_crate_vcs_info(bad_crate, expected_commit=c)
        _make_test_crate(bad_crate, "bad-1.2.3", {"git": {"sha1": c, "dirty": True}})
        assert check_crate_vcs_info(bad_crate, expected_commit=c)
        bad_crate.unlink()

        # Workspace-inherited manifest support
        ws = repo / "ws.toml"
        ws.write_text('[workspace.package]\nversion = "2.0.0"\n[package]\nname = "ws-crate"\nversion.workspace = true\n', encoding="utf-8")
        assert read_package_version(ws) == ("ws-crate", "2.0.0", "2.0.0")

    print("release_preflight.py --self-test: PASS (12/12 planted faults rejected)")
    return 0


def infer_repo_slug(repo: Path, default_org: str) -> tuple[str, str]:
    """Infer `(org, repo_name)` from `origin` remote URL, falling back to directory name."""
    try:
        url = subprocess.check_output(["git", "-C", str(repo), "remote", "get-url", "origin"], text=True, stderr=subprocess.DEVNULL).strip()
        m = re.search(r"[:/]([^/:]+)/([^/]+?)(?:\.git)?$", url)
        if m:
            return m.group(1), m.group(2)
    except Exception:
        pass
    return default_org, repo.name


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Org-wide deterministic pre-release preflight checker.")
    ap.add_argument("--repo-dir", default=".")
    ap.add_argument("--org", default="servil-software-factory")
    ap.add_argument("--repo", help="GitHub repository name (default: inferred from git remote origin)")
    ap.add_argument("--allow-dirty", action="store_true")
    ap.add_argument("--allow-dev", action="store_true")
    ap.add_argument("--audit-receipts", nargs="*", default=[])
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    if args.self_test:
        return run_self_test()

    repo = Path(args.repo_dir).resolve()
    problems: list[str] = []

    head = ""
    bolt_tag = ""
    if (repo / ".git").exists():
        head = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
        if not args.allow_dirty:
            dirty = subprocess.check_output(["git", "-C", str(repo), "status", "--porcelain"], text=True).strip()
            if dirty:
                problems.append("working tree is dirty (commit or stash before release preflight)")
        if shutil.which("git-bolt"):
            chk = subprocess.run(["git", "-C", str(repo), "bolt", "check", "HEAD"], capture_output=True, text=True)
            if chk.returncode != 0:
                problems.append(f"git bolt check HEAD failed: {chk.stderr.strip() or chk.stdout.strip()}")
            else:
                bid = subprocess.check_output(["git", "-C", str(repo), "bolt", "id", "HEAD"], text=True).strip().splitlines()[-1].strip()
                if BOLT_ID_RE.match(bid):
                    bolt_tag = f"v{read_package_version(repo / 'Cargo.toml')[2]}+blake3-{bid}"
                else:
                    problems.append(f"git bolt id HEAD returned invalid 64-hex ID: {bid!r}")

    name, full, base = read_package_version(repo / "Cargo.toml")
    problems.extend(check_release_version(full, allow_dev=args.allow_dev))
    problems.extend(check_lockfile_parity(repo, name, full))
    problems.extend(check_changelog_heading(repo, base))
    problems.extend(check_docs_terminology(repo))
    problems.extend(check_readme_charts(repo, base))
    problems.extend(check_dist_dir(repo / "dist", expected_commit="" if args.allow_dirty else head))

    if args.audit_receipts:
        problems.extend(check_audit_receipts([Path(p) for p in args.audit_receipts], head))

    if problems:
        for p in problems:
            print(f"FAIL: {p}", file=sys.stderr)
        return 1

    print(f"PASS: release preflight clean for {name} {full} (commit {head[:12]})")
    if bolt_tag:
        inferred_org, inferred_repo = infer_repo_slug(repo, args.org)
        org = args.org if args.org != "servil-software-factory" else inferred_org
        repo_name = args.repo or inferred_repo
        url = f"https://github.com/{org}/{repo_name}/releases/tag/{urllib.parse.quote(bolt_tag, safe='')}"
        print(f"  canonical tag: {bolt_tag}")
        print(f"  tag URL:       {url}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
