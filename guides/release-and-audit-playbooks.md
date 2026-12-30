# Release, Audit, and Workload Playbooks — Servil Software Factory

Loaded on demand when executing a pre-registered audit, private security advisory, release announcement, or release-time benchmark/smoke suite. The always-in-context agent core lives in [`AGENTS.md`](../AGENTS.md); human-facing rationale lives in the [Servil Software Factory Manual](../manual/01-philosophy.md).

## Ad-hoc LLM calls & pre-registered audits

Use `python3 tools/audit_run.py ask` / `build` / `run` (never hand-roll OpenRouter requests) so provider completion ceilings (`256k` Google, `128k` Anthropic/OpenAI), provider-specific reasoning controls (`reasoning.max_tokens <= 64k` for `anthropic/*`; `reasoning.effort` for `google/*` and `openai/*`), SSE streaming, and the 2-step ceiling-recovery ladder apply automatically.

For pre-release audits, commit and externally archive `PREREGISTRATION.md`, `manifest.json`, and `prompts.json` *before* spending a token, commit raw report hashes immediately if holding under responsible-disclosure embargo, verify every finding at primary source (`FIXED` / `REFUTED-AT-SOURCE` / `ACCEPTED-LIMIT`), and publish raw reports unedited once remediated. Manifest schema (`schema: "ssf-preregistered-audit-v1"`, `mode: "git-diff" | "git-files"`):

```json
{
  "schema": "ssf-preregistered-audit-v1",
  "release": "vX.Y.Z",
  "repository": "https://github.com/servil-software-factory/<repo>",
  "base_ref": "vPREV+b3-<52-crockford>",
  "candidate_commit": "<40-or-64-hex>",
  "candidate_bolt_id": "b3:<52-crockford>",
  "models": [
    { "id": "<family-a>/<model-id>", "reasoning_effort": "high", "temperature": 0.2 },
    { "id": "<family-b>/<model-id>", "reasoning_effort": "high", "temperature": 0.2 }
  ],
  "partitions": [
    { "name": "core-diff", "template": "prompt-template.txt", "mode": "git-diff", "paths": ["src/", "SPEC.md"] }
  ]
}
```

## Private security advisory playbook (`state: triage`)

Keep all advisory IDs, PoCs, and exploit details strictly private until a patched release is live. Reproduce at primary source, hunt sibling bugs, build the minimal fix on a private local branch with red→green regression tests + planted-fault controls + cross-family landing review, ship the patched release with verified byte-reproducible artifacts (revoking the ephemeral publish token immediately), then publish the advisory (`triage → draft → published`) crediting the reporter and deciding explicitly whether to yank affected versions.

## Release announcements

Run the fresh-context cross-family editorial pass in [`manual/announcement-editor-prompt.md`](../manual/announcement-editor-prompt.md) (separate passes for short social posts vs. GitHub Release notes; never put technical implementation minutiae under "strict requirements").

## Release-time workload, CLI & CI checks

- **Interleaved workloads:** Whenever SIMD dispatch thresholds or execution modes change, verify at least one interleaved real-caller workload (`blincs` KeyGen/Sign/Verify + mixed-size `b3sum`) on native hardware alongside `cells`.
- **Clean-`$HOME` CLI smoke tests:** Run installed CLI/hook binaries (`git-bolt`, `jj-bolt`, `b3sum`) in a clean temporary `$HOME` through real end-user workflows (`clone` normal/shallow/submodule, `fetch`, `rebase`, `worktree`, `tag`).
- **Two-layer benchmarking:** Keep internal realistic benchmarks (`bench-hashes`, `bench-sigs`) on quiet dedicated native hosts and external SUPERCOP/eBACS C99+assembly verification deterministic in per-PR CI (`SECCOMP_MODE_STRICT`, KATs, overlap safety), running `./do-part` on quiet native hosts at release time.
- **CI hygiene:** Keep Rust CodeQL disabled on Rust crates; keep heavy pinned external-mirror release containers off routine per-PR CI (run on tags, weekly schedule, and manual dispatch); path-scope ISA emulation jobs (`SDE`, `QEMU`) fail-closed to affected code.
