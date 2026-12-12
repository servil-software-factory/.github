#!/usr/bin/env python3
"""Deterministic checker for Servil Software Factory release announcements.

Replaces the prose announcement checklist in `profile/README.md` ("How we
announce every Servil Software Factory release") with a fail-closed script.

Usage:
    python3 tools/check_release_announcement.py \\
        --repo BLAKE3 \\
        --tag 'v0.18.0+blake3-<64-hex>' \\
        --channel github|x|bluesky \\
        --file path/to/draft.txt \\
        [--chart path/to/chart.svg] \\
        [--no-perf-chart-reason "one-sentence waiver"] \\
        [--github-asset file1 --github-asset file2 ...] \\
        [--editorial-receipt path/to/receipt.md --author-family anthropic]

    python3 tools/check_release_announcement.py --self-test
"""

from __future__ import annotations

import argparse
import re
import sys
import tempfile
import urllib.parse
from pathlib import Path

DIGEST_TAG_RE = re.compile(r"^v(\d+\.\d+\.\d+)\+blake3-([0-9a-f]{64})$")
FORBIDDEN_TRUST_RE = re.compile(r"\btrust(?:ed|worthy|ing|s)?\b|\buntrust(?:ed|worthy)\b", re.IGNORECASE)
URL_RE = re.compile(r"https?://\S+")
RUST_MACRO_BANG_RE = re.compile(r"(?:#!\[|[A-Za-z0-9_]+!\s*[\(\[\{])")
CODE_FENCE_RE = re.compile(r"```.*?```", re.DOTALL)
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
SVG_VERSION_RE = re.compile(r"\b(\d+\.\d+\.\d+)(?:[+\s<)\"]|$)")


def expected_tag_url(org: str, repo: str, tag: str) -> str:
    encoded = urllib.parse.quote(tag, safe="")
    return f"https://github.com/{org}/{repo}/releases/tag/{encoded}"


def x_weighted_length(text: str) -> int:
    """Compute X post character length with every https:// URL counted as 23 chars."""
    total = 0
    pos = 0
    for m in URL_RE.finditer(text):
        total += len(text[pos:m.start()])
        total += 23
        pos = m.end()
    total += len(text[pos:])
    return total


def strip_code_and_urls(text: str) -> str:
    s = CODE_FENCE_RE.sub(" ", text)
    s = INLINE_CODE_RE.sub(" ", s)
    s = URL_RE.sub(" ", s)
    return s


def check_announcement(
    *,
    org: str,
    repo: str,
    tag: str,
    channel: str,
    text: str,
    chart_path: Path | None = None,
    no_perf_chart_reason: str | None = None,
    github_assets: list[str] | None = None,
    editorial_receipt: Path | None = None,
    author_family: str | None = None,
) -> list[str]:
    errors: list[str] = []

    m_tag = DIGEST_TAG_RE.match(tag)
    if not m_tag:
        errors.append(f"tag {tag!r} is not a valid digest-bound tag vX.Y.Z+blake3-<64-hex>")
        base_ver = ""
    else:
        base_ver = m_tag.group(1)

    if not text.strip():
        errors.append("announcement text is empty")
        return errors

    # 1. Exact digest-bound-tag URL must appear verbatim (percent-encoded %2B).
    url = expected_tag_url(org, repo, tag)
    if url not in text:
        raw_url = f"https://github.com/{org}/{repo}/releases/tag/{tag}"
        if raw_url in text:
            errors.append(f"digest-bound tag URL uses unescaped '+' instead of '%2B': expected {url}")
        else:
            errors.append(f"missing exact digest-bound tag URL: {url}")

    # 2. Terminology hygiene: zero trust/trusted/untrusted/trustworthy, zero hype '!'.
    prose = strip_code_and_urls(text)
    m_trust = FORBIDDEN_TRUST_RE.search(prose)
    if m_trust:
        errors.append(f"forbidden terminology {m_trust.group(0)!r} found in prose")

    prose_no_macros = RUST_MACRO_BANG_RE.sub(" ", prose)
    if "!" in prose_no_macros:
        errors.append("exclamation mark '!' found in prose (keep release copy hype-free)")

    # 3. Channel-specific checks (internal version crate, length caps).
    if channel in ("x", "bluesky"):
        if "blake3-servil-version" in text:
            errors.append(f"internal helper crate 'blake3-servil-version' must not appear in {channel} posts")

    if channel == "x":
        # Support multi-post threads separated by a line containing only '---'.
        posts = [p.strip() for p in re.split(r"\n---\n", text.strip()) if p.strip()]
        for idx, post in enumerate(posts, start=1):
            wlen = x_weighted_length(post)
            if wlen > 280:
                errors.append(f"X post #{idx} exceeds 280 weighted chars ({wlen})")
    elif channel == "bluesky":
        posts = [p.strip() for p in re.split(r"\n---\n", text.strip()) if p.strip()]
        for idx, post in enumerate(posts, start=1):
            glen = len(post)
            if glen > 300:
                errors.append(f"Bluesky post #{idx} exceeds 300 chars ({glen})")

    # 4. Release asset hygiene: never ship .png as GitHub Release assets.
    for asset in github_assets or []:
        if asset.lower().endswith(".png"):
            errors.append(f"GitHub Release asset {asset!r} is a .png (host visuals on Pages/repo, not Release assets)")

    # 5. Visual chart provenance check (when chart supplied or required).
    if chart_path is not None:
        if not chart_path.is_file():
            errors.append(f"benchmark chart not found: {chart_path}")
        else:
            suffix = chart_path.suffix.lower()
            if suffix == ".svg":
                svg = chart_path.read_text(encoding="utf-8", errors="replace")
                if "<svg" not in svg or "</svg>" not in svg:
                    errors.append(f"chart {chart_path} is not valid SVG")
                elif base_ver and base_ver not in svg:
                    found = sorted(set(SVG_VERSION_RE.findall(svg)))[:5]
                    errors.append(
                        f"chart {chart_path} does not mention release version {base_ver} (found versions: {found})"
                    )
            elif suffix == ".png":
                hdr = chart_path.read_bytes()[:8]
                if hdr != b"\x89PNG\r\n\x1a\n":
                    errors.append(f"chart {chart_path} does not have a valid PNG header")
            else:
                errors.append(f"unsupported chart format {suffix!r} for {chart_path}")
    elif no_perf_chart_reason is not None and len(no_perf_chart_reason.strip()) < 10:
        errors.append("no-perf-chart waiver must be a clear sentence (>= 10 chars)")

    # 6. Independent cross-family language-editing pass receipt.
    if editorial_receipt is not None:
        if not editorial_receipt.is_file():
            errors.append(f"editorial receipt not found: {editorial_receipt}")
        else:
            rec = editorial_receipt.read_text(encoding="utf-8", errors="replace")
            if not rec.strip():
                errors.append(f"editorial receipt {editorial_receipt} is empty")
            m_fam = re.search(r"(?im)^editor[-_\s]*family\s*:\s*(\S+)", rec)
            if not m_fam:
                errors.append("editorial receipt must include 'Editor-Family: <family>' header")
            elif author_family and m_fam.group(1).lower() == author_family.lower():
                errors.append(
                    f"editorial receipt uses same model family as author ({author_family}); must be independent family"
                )
            if not re.search(r"(?im)^verdict\s*:\s*(pass|rewritten)\b", rec):
                errors.append("editorial receipt must include 'Verdict: PASS' or 'Verdict: REWRITTEN'")

    return errors


def run_self_test() -> int:
    tag = "v0.18.0+blake3-" + ("a" * 64)
    good_url = expected_tag_url("servil-software-factory", "BLAKE3", tag)
    good_text = f"BLAKE3-Servil 0.18.0 adds Z3-proved SME2 Merkle walkers and hybrid kernels.\n{good_url}\n"

    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        good_svg = tdp / "chart.svg"
        good_svg.write_text("<svg><text>BLAKE3-servil 0.18.0 measured 2026-12-11</text></svg>", encoding="utf-8")
        stale_svg = tdp / "stale.svg"
        stale_svg.write_text("<svg><text>BLAKE3-servil 0.17.0 measured 2026-12-06</text></svg>", encoding="utf-8")
        good_ed = tdp / "ed.md"
        good_ed.write_text("Editor-Family: openai\nVerdict: PASS\nClear and memorable.\n", encoding="utf-8")
        same_ed = tdp / "same.md"
        same_ed.write_text("Editor-Family: anthropic\nVerdict: PASS\n", encoding="utf-8")

        errs = check_announcement(
            org="servil-software-factory", repo="BLAKE3", tag=tag, channel="x", text=good_text,
            chart_path=good_svg, github_assets=["blake3-servil-core-0.18.0.crate"],
            editorial_receipt=good_ed, author_family="anthropic",
        )
        assert not errs, f"baseline good announcement failed: {errs}"

        cases = [
            ("missing digest-bound URL", dict(text="BLAKE3-Servil 0.18.0 is out.")),
            ("unescaped '+' in URL", dict(text=f"Release: https://github.com/servil-software-factory/BLAKE3/releases/tag/{tag}")),
            ("forbidden word 'trusted'", dict(text=f"A trusted hash release.\n{good_url}")),
            ("exclamation mark '!'", dict(text=f"Huge speedup!\n{good_url}")),
            ("blake3-servil-version in social post", dict(text=f"Published blake3-servil-version.\n{good_url}")),
            ("X post > 280 weighted chars", dict(text=("x" * 265) + "\n" + good_url)),
            ("Bluesky post > 300 chars", dict(channel="bluesky", text=("b" * 220) + "\n" + good_url)),
            ("stale SVG version 0.17.0", dict(chart_path=stale_svg)),
            (".png GitHub Release asset", dict(github_assets=["chart.png"])),
            ("same-family editorial receipt", dict(editorial_receipt=same_ed, author_family="anthropic")),
            ("malformed tag", dict(tag="v0.18.0")),
        ]
        for label, overrides in cases:
            kw = dict(
                org="servil-software-factory", repo="BLAKE3", tag=tag, channel="x", text=good_text,
                chart_path=good_svg, github_assets=["a.crate"], editorial_receipt=good_ed, author_family="anthropic",
            )
            kw.update(overrides)
            got = check_announcement(**kw)
            assert got, f"self-test FAILED to reject planted fault: {label}"
        print(f"check_release_announcement.py --self-test: PASS ({len(cases)}/{len(cases)} planted faults rejected)")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Check SSF release announcement against org standards.")
    ap.add_argument("--self-test", action="store_true", help="Run planted-fault self-tests and exit.")
    ap.add_argument("--org", default="servil-software-factory")
    ap.add_argument("--repo")
    ap.add_argument("--tag")
    ap.add_argument("--channel", choices=("github", "x", "bluesky"))
    ap.add_argument("--file", type=Path)
    ap.add_argument("--chart", type=Path)
    ap.add_argument("--no-perf-chart-reason")
    ap.add_argument("--github-asset", action="append", default=[])
    ap.add_argument("--editorial-receipt", type=Path)
    ap.add_argument("--author-family")
    args = ap.parse_args(argv)

    if args.self_test:
        return run_self_test()

    missing = [f for f in ("repo", "tag", "channel", "file") if getattr(args, f) is None]
    if missing:
        ap.error(f"missing required arguments: {', '.join('--' + m for m in missing)}")

    text = args.file.read_text(encoding="utf-8")
    errors = check_announcement(
        org=args.org,
        repo=args.repo,
        tag=args.tag,
        channel=args.channel,
        text=text,
        chart_path=args.chart,
        no_perf_chart_reason=args.no_perf_chart_reason,
        github_assets=args.github_asset,
        editorial_receipt=args.editorial_receipt,
        author_family=args.author_family,
    )
    if errors:
        for err in errors:
            print(f"FAIL: {err}", file=sys.stderr)
        return 1
    print(f"PASS: {args.channel} announcement for {args.repo} {args.tag} meets all SSF release standards")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
