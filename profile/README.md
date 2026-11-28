# Servil Software Factory

**We aspire to create software that serves its users reliably and loyally.**

That is easy to say, and hard to do. We do it. Here is how.

*Start with the **Servil Software Factory Manual**: **[Chapter 1: Philosophy, Strategy, Style](../manual/01-philosophy.md)** and **[Chapter 2: Causal Testing](../manual/02-causal-testing.md)**.*

---

## Our Values and Principles

Software called *servil* exists for one purpose: to serve the person running it — never an advertiser, never an unverified dependency chain, never its authors' convenience at the user's expense. Five principles govern every Official project we ship:

1. **Loyalty to the user.** Minimize what the user has to trust. Keep dependency trees tiny, prefer small owned code over sprawling third-party stacks, verify every build input by cryptographic hash rather than HTTPS alone, and ship reproducible artifacts anyone can rebuild and check byte-for-byte.
2. **Reliability by construction, not by hope.** Make invalid states unrepresentable in the type system, keep critical invariant checks active in release builds, fail closed rather than returning a wrong answer, prove critical kernels mechanically, and verify causality between code and tests with **Causal Testing** and handcrafted planted-fault controls.
3. **Radical honesty.** Say plainly what our checks cover *and* what remains outside them. Disclose openly that our code is written primarily by AI agents under human direction and release approval, and never imply an independent human security audit where none has been done. Never hide a slowdown. When a serious bug gets past us, publish a frank after-action report explaining what broke and what structural check stops it from happening again.
4. **Evidence over claims.** Gate every commit mechanically on its exact SHA, never by memory. Measure performance on quiet, dedicated native hardware, with fresh link layouts and every cell judged at once; a virtual machine's timing is best effort and never decides a landing or a release. Calibrate our AI security auditors by measuring their actual recall on real bugs of ours before trusting them on a release.
5. **Clear boundaries.** Support only the platforms we actually build and test natively on our own hardware, and refuse unsupported targets clearly. Tell users plainly which software we are fully committed to supporting (**Official**, starting at `1.0`), which repositories exist to verify it (**Infrastructure**), and which are unfinished experiments (**Experimental**).

---

## Project Status

### Official (Supported) Projects

**None yet.**

We reserve Official status — our full commitment to long-term bug and security support — for projects that have reached **`1.0`** and satisfy every standard in this document. We are publishing this standard now so users can inspect our practices, follow our work toward `1.0`, and hold us to it.

### Pre-1.0 Candidate (Path to Official)

Projects actively running our Factory practices, gates, security reporting, and reproducible releases while APIs and supply-chain hardening finish ahead of `1.0`:

| Project | Repository | Ships | Current release | Notes |
|---|---|---|---|---|
| **BLAKE3-Servil** | [`servil-software-factory/BLAKE3`](https://github.com/servil-software-factory/BLAKE3) | `blake3-servil-core`, `blake3-servil`, `blake3-servil-version` | `0.12.0` (pre-1.0) | First candidate for Official status at `1.0`. It is where the practices below come from, and it runs most of them today: `SECURITY.md`, `QUALITY.md`, mechanical landing gates, **Causal Testing** (fast red→green split checks + cross-family semantic fault planting), machine-checked kernel proofs, reproducible releases, public after-action reports, hash-pinned CI inputs, **zero third-party runtime dependencies in shipped library crates** and **zero C compiler build dependency (`global_asm!`, `#487`)**, `cargo-deny`/`cargo-vet` gating with explicit `agent-safe-to-deploy`/`agent-safe-to-run` criteria (`#479`), cross-family landing review on shipped code (Rule 2), and the `#499` stateful-type & defense-in-depth rollout (validated by a 12-run blinded before/after GPT Astra audit that cut findings **82.7%**, `168 → 29`, with `0` memory-safety findings and `76 → 0` across Tree, Batch, and concurrent `Pipeline`). Pre-1.0 APIs may still change between minor versions. |
| **b3sum** | [`servil-software-factory/b3sum`](https://github.com/servil-software-factory/b3sum) | `b3sums` (`b3sum` CLI) & reproducible static Linux binaries | `0.12.0` next (pre-1.0) | Split out of `BLAKE3` into its own repository so the CLI and libraries evolve and release cleanly; depends on `blake3-servil` and ships reproducible static musl Linux binaries alongside crates.io releases. |

### Infrastructure

Public repositories that exist to test, benchmark, and verify our projects. They are public so skeptical users can audit our methodology and raw results — not supported end-user products (best-effort fixes, no security support commitment):

- **[`servil-software-factory/bench-hashes`](https://github.com/servil-software-factory/bench-hashes)** — Cross-machine hash benchmarking suite and published performance maps used to verify BLAKE3-Servil's speed claims and run A/B regression checks.
- **[`servil-software-factory/mac-runner`](https://github.com/servil-software-factory/mac-runner)** — Public job queue and verdict archive for our dedicated Apple Silicon test and timing machines.

### Experimental Projects (Not Supported)

Research prototypes, libraries, and tools under exploration. **We do not commit to bug fixes, security response, API stability, or continued maintenance for experimental projects.** They may change incompatibly or be abandoned without notice. Do not rely on them to protect anything of value until they are promoted to Official.

| Project | Repository | What it is | Notes |
|---|---|---|---|
| **Signet** | [`jasonhadler25/signet`](https://github.com/jasonhadler25/signet) | Rust & `#![no_std]` WASM implementation of BLINCS (`BLINCS-128-7x5`) stateless post-quantum signatures on BLAKE3 | Pre-1.0 experimental. |
| **BLINCS** | [`jasonhadler25/blincs`](https://github.com/jasonhadler25/blincs) | BLINCS-128-7x5 (U-FORS) stateless hash-based signature spec, teaching Rust reference, Lean 4 proofs, and security reductions paper | Experimental specification & proofs. |
| **git-bolt** | [`jasonhadler25/git-bolt`](https://github.com/jasonhadler25/git-bolt) | BLAKE3 integrity overlay and pure-BLAKE3 repository format for Git | Pre-1.0 experimental. |
| **git-signet** | [`jasonhadler25/git-signet`](https://github.com/jasonhadler25/git-signet) | Invisible BLAKE3 tree/history binding and optional self-authenticating BLINCS signet IDs for Git | Pre-1.0 experimental. |
| **hashset** | [`jasonhadler25/hashset`](https://github.com/jasonhadler25/hashset) | Compact, canonical, permissionlessly extensible multi-hash string format (English + Lean 4 specs and Python reference) | Experimental format & reference. |
| **blake3-servil-c** | [`servil-software-factory/blake3-servil-c`](https://github.com/servil-software-factory/blake3-servil-c) | C API (`b3.h`) wrapper over `blake3-servil` | Split out of `BLAKE3` as an unsupported experimental/deprecated binding so the core Rust repository carries no unused C FFI surface. |
| **Sigil** | [`johnservil/sigil`](https://github.com/johnservil/sigil) | Compact multi-script glyph encoding (`sigilcode`) for hashes and bytes | `0.2.0` (hex-prefixed) is released on trial to fix 0.1's Unicode 15.1 Cham line-break flaw. Experimental standalone format/CLI (no longer shipped in `b3sums`). |
| **Ode** | [`samshackleton-tech/ode`](https://github.com/samshackleton-tech/ode) | Research prototype for proof-carrying native code (binary + short contract + machine-checkable proof) | Early research prototype. |
| **Tare** | [`devonjonte/tare`](https://github.com/devonjonte/tare) | A/B benchmarking tool using fresh link layouts, alternating runs, and simultaneous multi-cell judging | Extracted from our benchmarking methodology. |
| **cargo-causal** *(planned)* | `servil-software-factory/cargo-causal` | Standalone Cargo plugin for **Causal Testing** (Rust-aware test/code diff splitting, fast red→green commit causality verification, optional diff line coverage) | Prototyped first in `BLAKE3-Servil` (`tools/causal_check.py`); design in [Chapter 2: Causal Testing](../manual/02-causal-testing.md). |
| **cargo-mutamancer** | [`johnservil/cargo-mutamancer`](https://github.com/johnservil/cargo-mutamancer) | Fast commit-scoped Rust mutation testing experiment | Historical prototype (superseded in Factory workflows by **Causal Testing**). |
| **content-derived-chunk-slicing** | [`johnservil/content-derived-chunk-slicing`](https://github.com/johnservil/content-derived-chunk-slicing) | Content-defined chunking store + slice manifest experiment | Research prototype. |
| **blake3-servil-c-b3sum** | [`samshackleton-tech/blake3-servil-c-b3sum`](https://github.com/samshackleton-tech/blake3-servil-c-b3sum) | Example C consumer using the BLAKE3-Servil C API | Reference example. |

*(Internal workflow forks such as `johnservil/pi` and writings/talks are not Servil Software Factory products.)*

---

## How We Build Official Projects

These policies, practices, and tools were earned through real bugs, regressions, and release mistakes in `BLAKE3-Servil` (see its [`QUALITY.md`](https://github.com/servil-software-factory/BLAKE3/blob/main/QUALITY.md) and public after-action reports). Any project promoted to Official (`1.0+`) must satisfy all universal practices below, plus the conditional practices matching its risk surface.

### Universal Practices (Every Official Project)

1. **Types carry their rules: make invalid states unwriteable and enforce contracts at compile time.**
   - **Recommended programming style (proven in `BLAKE3` #499):** Keep stateful types' invariants behind private fields, checked constructors, purpose-built newtypes, explicit state machines, and RAII guards/tokens so the compiler rejects misuse at every call site — internal callers go through the same checked types as external callers (no `hazmat` backdoors, crate-private `Platform`, validated state/buffer/file-end types like `Domain`, `Stage`, `CvStack`, `Block`, `Batch`, `Loan`, `Cv`/`LastCv`).
   - **Document every contract and keep `unsafe`/`debug_assert!` accountable:** Stateful types document their invariants and every operation (including `Clone`, `Drop`, `Eq`, `Debug`). Every shipped `unsafe` block carries a mechanically verified `// Sound:` comment; every `debug_assert!` in shipped code carries a site comment explaining why it cannot run in release builds. Cheap invariant checks stay active in release builds and fail closed (`panic = "abort"` in crash-only binaries).
   - **Compiler & complexity ratchets:** Crate-level `[lints]` tables deny `unsafe_op_in_unsafe_fn`, `unused_must_use`, `unreachable_patterns`, `clippy::correctness`, and `clippy::cast_possible_truncation` (with zero suppressions in shipped code). Guard-page allocators test OOB bounds under every build, arithmetic work-count lifecycle tests catch wasted work without a clock, and `counts.py` blocks rising counts of undocumented `unsafe`, `b3sum` print macros, truncation `#[allow]`s, and `debug_assert!` while reporting shipped-line and `cfg` counts.
   - **Empirical evidence (`BLAKE3` #499, Nov 2026):** Applying this style across `BLAKE3-Servil` in 7 commits cut independent 12-run blinded GPT Astra security-audit findings by **82.7%** (`168 → 29`), eliminated memory-safety findings completely (`0` across all 12 runs), drove three core/concurrency areas (Tree, Batch/Groups, and lock-free `Pipeline`) to **`0 + 0 = 0`** (`76 → 0`), and incurred zero performance regressions on Apple M6 all-cells checks.

2. **Maintenance and design guidelines: finish changes, prune vestiges immediately, collapse copies.**
   - **Cut changes small enough that one landing finishes them.** Never leave two versions of one idea alive in the tree; "later" is not a state. Code left past its sell-by date — a new version started while callers stay on the old one — is where stale copies and bugs gather.
   - **Extirpate vestigial code immediately** in the commit that makes it vestigial (dead paths, unused options, superseded APIs), without spending time measuring them.
   - **Collapse duplicate implementations into one with two users**, even at a small cost in speed (weighed on real measurements where speed is promised). Keep a replaced component as a test oracle while its replacement lands, and watch non-rising counts of shipped lines, entry points, and `cfg`s so complexity does not creep back.

3. **Verify against an independent oracle, and practice Causal Testing.**
   - Check outputs against an independent implementation or specification (e.g., official BLAKE3 test vectors and the upstream `blake3` crate, `bao-tree` for outboards). Where work is countable by arithmetic (such as compressions or kernel calls), check work counts in lifecycle tests so excess work fails immediately on any machine without a clock.
   - Replace blind automated syntax mutation (`cargo-mutants` + brittle per-architecture `known-*.txt` survivor lists) with **[Causal Testing](../manual/02-causal-testing.md)** — *"TDD with receipts"*:
     - **Fast deterministic Red→Green Split Check (~10–15 s):** mechanically split a commit's test changes from its code changes, apply only the tests onto `BASE`, run only the changed tests, and verify they fail (**RED**) on `BASE` and flip **GREEN** on `HEAD` (for `fix`/`behavior`/API-retirement commits; `api`/`perf`/`refactor` commits use honest diff-coverage, work-count/benchmark, or `compile_fail` witnesses instead of fake tests).
     - **Intelligent Semantic Fault Planting (Rule 2):** cross-family AI reviewers invent and plant 3–5 realistic semantic faults against the diff (checking our 5 harvested TDD blind-spot rules: boundaries, independent oracles, negative/fail-stop paths, `compile_fail` + positive controls, and work/dispatch counters) and confirm the tests catch them.
   - **Keep handcrafted semantic planted-fault controls** for critical safety harnesses (`pipeline_model_controls.py`, `b3sum_controls.py`, `verify/test_mutants.py`, `dependency_policy.py controls`), proving each safety check fails when a real protection is removed.

4. **Mechanical landing gates on the exact commit SHA (`tools/land.py`) — with wall-clock discipline.**
   - Nothing lands on `next` by memory or by "CI was green earlier." A mechanical landing script requires every gate status — CI across every supported target, compiler, and feature combination with warnings denied, native platform suites, fast Causal Testing checks, regression checks (where benchmarked library code changed), and landing review (where shipped code changed) — on the **exact commit** being fast-forwarded.
   - **Measure wall-clock ROI, distinguish tail-risk shields from churn, and never repeat hang-and-wait cycles.** Keep practices that either catch/prevent real bugs at high rate (stateful types, differential tests, Causal Testing, cross-family AI reviews) or guard against catastrophic 1-in-10,000 killer bugs at low daily cost (kernel-only Z3 proofs, Shuttle concurrency models, zero runtime deps + reproducible builds, guard pages, minimal outside-the-box startup self-test). Prune checks that burn engineering hours without closing a unique killer-bug class.
   - **Two-stage timing discipline:** Run fast correctness gates (CI, native tests, Causal Testing) and the one-round cross-family AI review *before* queueing heavy native all-cells timing jobs (~25+ min on dedicated timing hosts) — never waste timing-host queues on unreviewed v1 drafts or failed fast-gate builds. If a test or CI check hangs or flakes repeatedly, fix the root cause (e.g., skip flaky wall-clock assertions on shared multi-tenant CI runners while keeping clockless tests everywhere and wall-clock tests on dedicated hardware). *(Measured in `BLAKE3-Servil`, Nov 2026: 79 days of blind `cargo-mutants` + `known-*.txt` cost 5,225 lines of custom tooling, 238 list-churn commits, and 81 Mac list-mismatch failures while catching ~0 important bugs — so we retired blind per-landing mutation lists in favor of Causal Testing; and queuing 26-min M6 `cells` only after fast gates + Rule 2 review pass eliminates redundant timing runs on superseded drafts.)*
   - Support only platforms we actually build and test natively; fail clearly at build time on unsupported platforms and point to an upstream alternative where one exists.
   - Every open issue and pull request has a single assignee whose move is next.

5. **Cross-family AI landing review, periodic style audits, and recall-calibrated multi-family release audits.**
   - **At landing (Rule 2 — strict one-round discipline):** Every change to *shipped code* (libraries, CLI, C API, build scripts, manifests) receives **one round** of independent review by an AI model of a **different family** than the author, running tests and adversarial probes in a sandbox on our build host (`review-landing`). Findings hold the landing **only** for a wrong result, UB/memory unsafety, crash/panic, hang/deadlock, or a real slowdown (>2%); non-blocking Medium/Low polish lands and becomes tracked follow-up issues instead of spinning multi-round re-gate churn. Tools, CI workflows, docs, and mutation lists need no landing review.
   - **Periodic whole-repo style audits:** Between major features or after a wave of changes, commission an independent AI model from a different family (alternating families across rounds, e.g., GPT Astra and Claude Fable) to audit an entire repository against [Chapter 1: Philosophy, Strategy, Style](../manual/01-philosophy.md) — simplicity and deletion, unwriteable invalid states, single source of truth, honest boundaries, and verifying that checks actually fail on planted faults. Archive each report publicly, land the resulting simplifications and fixes, and iterate rounds until high/medium structural findings converge.
   - **Before every stable release:** At least two independent AI agents from different leading-edge model families audit the release candidate and final version diff. A model family counts toward the release bar only after we have **measured its recall** on a real defect tree of ours with known bugs. Audit reports and finding dispositions are published with the release evidence.
   - **Candid limit:** AI review catches real bugs, *and* models share blind spots. **AI review is not an independent human security audit.** Each project's `QUALITY.md` states plainly whether an independent human audit has occurred.

6. **Supply-chain attack risk mitigation: minimal trusted base, cryptographic pinning, honest audits, and isolated release authority.**
   - **Shrink the trusted codebase toward zero third-party dependencies.** Every crate, proc-macro, build script, and native C compiler in the graph is arbitrary code executed at compile time or runtime. Prefer small, readable, owned code over external crates (e.g., a purpose-built thread pool instead of Rayon, owned CLI/constant-time helpers instead of third-party crates, and `global_asm!` instead of invoking external C compilers via `build.rs` — tracked in `BLAKE3` #479 and #487, targeting zero third-party runtime dependencies in shipped libraries).
   - **Pin every build and CI input by cryptographic hash, never mutable tags.** Pin every GitHub Action to a full 40-character commit SHA, every container image to a `@sha256:` digest, and every downloaded compiler/toolchain/bootstrap binary to a versioned URL verified by SHA-256 (and BLAKE3 where our tooling checks both). Commit lockfiles and enforce `--locked` builds in CI and releases so dependencies never drift silently.
   - **Automated policy gates with honest AI vs. human audit provenance (`cargo-deny` + `cargo-vet` + `dependency_policy`).** Gate every crate and feature combination on license, advisory, and source checks (`cargo-deny`) plus explicit dependency-change review (`tools/dependency_policy.py` and `cargo-vet`). Where AI agents review third-party crates, record those reviews under explicit custom `cargo-vet` criteria (**`agent-safe-to-deploy`** and **`agent-safe-to-run`**) rather than standard `safe-to-deploy`/`safe-to-run` so our supply-chain ledger never falsely implies an independent human security audit.
   - **Isolate credentials, sandboxes, and release approval.** Separate AI development accounts, sandboxed cross-family review sessions, and release credentials; never print or copy secrets into repos or logs; require explicit human maintainer approval (Zooko) for every release tag, publication, yank, and advisory; lock release tags against mutation; and verify every published crate and binary byte-for-byte via independent reproducible rebuilds (`tools/release_artifacts.py --published --rebuilt`).

7. **Clean, reproducible, independently re-verified releases.**
   - Stamp releases mechanically (`tools/gen-ver.py`) as `vX.Y.Z+<40-char-code-commit-sha>`, binding the tag, manifests, lockfiles, headers, and `--version` to the exact source commit. Lock release tags and GitHub releases against modification or deletion.
   - Verify every release step mechanically (`tools/release-check.py`). A human maintainer (Zooko) explicitly approves every release tag, crate publication, yank, and advisory.
   - Build binaries and crate archives byte-for-byte reproducibly inside a pinned toolchain/container (`tools/b3sum-release-container.sh`, `tools/crates-release.sh`), require two independent builders to match byte-for-byte before release, and re-verify what crates.io and GitHub actually serve after publication (`tools/release_artifacts.py TAG --published --rebuilt`).
   - Where we do not use GPG or SLSA signatures, say so plainly and rely on immutable commit-bound tags + independent reproducible rebuilds instead.

8. **Honest documentation, clear security response, and public after-action reports.**
   - Every Official project ships a plain-English `QUALITY.md` stating every protection layer beside what remains outside it, with commands to reproduce the checks yourself.
   - Every Official project ships a `SECURITY.md` with private vulnerability reporting via GitHub Security Advisories, fixed releases, public advisories, and crate yanks when continued use of a release is unsafe.
   - Serious defects get a public after-action report explaining what failed, how it got past our checks, and what structural check was added so that class of bug cannot pass again.

### Conditional Practices (Required Whenever a Project Has That Risk Surface)

| If a project contains… | It must also apply… | Proven pattern from `BLAKE3-Servil` |
|---|---|---|
| **Hand-written assembly or crypto inner kernels** | Machine-checked formal proofs (outputs, memory bounds, ABI, secret-independent branches/addresses) run when kernels change; prover fault controls; a **minimal "outside-the-box" startup self-test** (one chained check per active hardware ISA execution class + Rust glue + silent-misexecution CPUID guards, targeting tens of microseconds — not re-running every formally proved static kernel variant at process start). | `tools/verify/` (Z3 + Sail/C2SP symbolic proofs, input-hashed long proofs, `test_mutants.py`), pruned `initialize()` self-test (`#375`). |
| **Custom concurrency / lock-free synchronization** | Exhaustive schedule model checking with planted concurrency faults; weak-memory fence verification on Arm64 (`RCpc` loads). | Shuttle tests (`shuttle_finish`, `shuttle_park`, `shuttle_pipeline` + 10 planted bugs), `tools/check-waker-order.py`. |
| **`unsafe` memory handling or FFI** | Unreadable guard-page tests and guard-page allocators flush against input/output buffers; script-checked `// Sound:` comments on every shipped `unsafe` block. | `src/test_support.rs::guard`, `tests/guard_alloc.rs`, `tools/unsafe_reasons.py`. |
| **Performance as a core user promise** | All-cells A/B regression gate on quiet, dedicated **native** hardware (alternating runs, fresh link layouts, FDR-controlled judging); a virtual machine's timing is best effort and never decides a landing or a release; own every real slowdown (fix it, or state it plainly in `CHANGELOG.md` with machine and size). | `bench-hashes`, `clocks` / `tare`, dedicated timing Macs & Linux hosts under `bench-turn`, `tools/size.py`. |

---

## What We Promise Users — and What We Do Not

### For Official (`1.0+`) projects, we promise:
1. **Active bug & security response for the latest release:** private vulnerability reporting via GitHub Security Advisories (`SECURITY.md`), fixes for confirmed vulnerabilities, public advisories, crate yanks where unsafe, and frank public after-action reports for serious released defects.
2. **Verifiable releases:** every official artifact corresponds byte-for-byte to an immutable `vX.Y.Z+<commit>` tag that anyone can rebuild and verify.
3. **Honest boundaries:** `QUALITY.md` states what our checks cover *and* what they do not, including supported platforms, whether any human security audit has occurred, and any known slowdowns in `CHANGELOG.md`.
4. **Semver discipline:** no breaking API changes within a `1.x` major version; every user-visible change documented in `CHANGELOG.md`.
5. **No silent abandonment:** if an Official project is ever retired or demoted, we will mark it plainly in its README, release notes, and package registry.

### We explicitly do NOT promise:
- **No bug-free guarantee and no implied independent human security audit** (unless a project's `QUALITY.md` explicitly names one).
- **No backports to older releases** (support covers the latest release only).
- **No support commitment for Experimental projects, Infrastructure repos, or pre-1.0 candidates** (pre-1.0 candidates like `BLAKE3-Servil 0.12.0` still receive active security fixes and advisories as we work toward `1.0`, while APIs may still change).
- **No support for unlisted platforms** (we refuse unsupported builds rather than shipping untested targets).
- **No contractual clock-time SLA:** we respond promptly on a best-effort basis.

---

## Promotion Checklist: Experimental / Pre-1.0 → Official (`1.0`)

A project is promoted to Official only by explicit decision of the organization owner (Zooko) at `1.0`, once all of the following are in place:

1. Stable `1.0` API surface (no experimental dependencies or unstable flags exposed without clear separation).
2. `README.md` states scope, supported platforms, and AI authorship under human direction, and links to this standard.
3. `CONTRIBUTING.md` leads with these values and practices and documents the project's gates.
4. `QUALITY.md` documents every verification layer, what remains outside it, and reproduction commands.
5. `SECURITY.md` enables private vulnerability reporting and states scope and supported versions.
6. Mechanical landing gate (`land.py` or equivalent) enforces CI, native tests, Causal Testing / planted-fault controls, and Rule 2 cross-family landing review on shipped code.
7. Dependencies are minimized and locked; CI actions, containers, and downloads are pinned by commit SHA / cryptographic hash.
8. Reproducible release tooling + `--published` verification work end-to-end, with immutable release tags enabled.
9. All conditional practices matching the project's risk surface are in place.
10. Pre-release multi-family AI security audits (using recall-calibrated models) are complete with credible findings resolved and dispositions archived.
