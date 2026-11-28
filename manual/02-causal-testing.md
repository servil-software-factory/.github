# Servil Software Factory Manual — Chapter 2: Causal Testing

**Ordinary testing asks:** *"Are the tests green?"*
**Coverage asks:** *"Did the line execute?"*
**Blind mutation testing asks:** *"Does a random syntax flip break a test?"*
**Causal Testing asks:** *"Did **this code change** actually **cause** these tests to go from red to green — and do our tests catch intelligent semantic faults in the new code?"*

In short: **Causal Testing is TDD with mechanical receipts**, combining a fast deterministic red→green commit check (~10 s) with cross-family AI semantic fault planting.

This chapter is written for both **AI coding agents** (as an executable procedure to run on every commit) and **human engineers** (as a transferable discipline you can adopt in any repository).

---

## Why We Replaced Blind Automated Mutation Testing

In `BLAKE3-Servil` we ran diff-scoped `cargo-mutants` with checked-in survivor lists (`known-*.txt` and `timeouts-*.txt` across three architectures) for 79 days (Sep 10 – Nov 28, 2026, 2,016 commits). Here is what the empirical ledger showed:

- **Cost:** **5,225 lines** of custom Python sharding/caching wrappers and 12 survivor-list files (`1,335` lines), **238 commits** spent editing `known-*.txt`, **81 Mac gate failures** caused by list/count mismatches (such as renaming `== 0` to `!= 0` breaking a checked-in `replace == with !=` row), and ~20–30% extra landing cycles.
- **Important bugs caught** (wrong digests, UB, hangs, crashes, security bugs): **~0.** Every serious bug was caught instead by **cross-family AI reviews/audits** (3 of 4 published GHSAs, 42 Critical/High pre-landing catches), **stateful type refactoring (`#499`, -82.7% audit findings)**, **differential tests on native hardware**, **Shuttle concurrency models**, or **Z3 machine-code proofs**.

**The lesson:** Blind automated mutant generation produces too much noise and list-maintenance bureaucracy per real bug or real test gap. Replacing the *blind mutant-generation* half with **intelligence** (TDD + AI semantic fault planting) while keeping the *verification* half **fast, deterministic, and list-free** gives far higher defect yield at a fraction of the cost.

---

## The Two Halves of Causal Testing

Causal Testing has two complementary halves — one **deterministic and intelligence-free** (~10 seconds), one **intelligent and adversarial** (~10 minutes, overlapped with CI). Neither requires checked-in survivor lists.

### Half 1 — The Deterministic Red→Green Split Check (Fast Gate, ~10–15 s)

Given a commit (or PR range `BASE..HEAD`), split the diff mechanically into:
- **`test_diff`**: added/modified test files (`tests/**`), `#[cfg(test)]` hunks inside `src/**`, and doctests (`compile_fail` / doc examples).
- **`code_diff`**: shipped code changes outside tests.

Then execute the **counterfactual**:

1. Check out a clean detached worktree at `BASE`.
2. Apply **only `test_diff`** (leaving `BASE`'s production code untouched).
3. Run **only the tests added or modified in `test_diff`** (e.g., `cargo nextest run -E 'test(...) | ...'` plus modified doctests).
4. **Verify RED (causal witness):** At least one changed test **must fail** on `BASE + test_diff`. If every changed test already passes on `BASE`, the commit lacks a causal witness — stop and inspect why before landing!
5. Apply `code_diff` (i.e., `HEAD`) and re-run the **exact same affected tests** (and, in normal CI, the full suite).
6. **Verify GREEN:** Every previously failing test now **passes** on `HEAD`.

### Half 2 — Cross-Family Semantic Fault Planting (Intelligent Review, Rule 2)

During the single-round cross-family AI landing review (a model from a different family than the author), the reviewer does **not** run blind `+`→`-` flips. Instead, the reviewer:
1. Reads the diff and the commit's contracts/invariants.
2. Invents **3–5 realistic, semantic faults** — e.g., dropping a length check, returning a stale fallback, reversing a lock/atomic ordering, bypassing a guard on a corner case, or breaking a boundary condition.
3. Plants each fault in a scratch copy of `HEAD` on the build host and runs the tests.
4. Reports any semantic fault that **passes all tests** — either as a blocking defect (if reachable by a real bug) or a concrete missing test case.

---

## Honest Commit Classification (No Fake-Test Bureaucracy)

Not every valid commit changes observable behavior on an existing API. Forcing a naive red→green failure on a pure refactor or pure speedup encourages brittle, worthless tests that assert internal implementation details. Classify every commit honestly into one of four modes:

| Commit Type | Expected `BASE + test_diff` Outcome | Causal Proof Required |
|---|---|---|
| **`fix` / `behavior`** (bug fix, edge-case fix, stricter panic/fail-stop contract, API retirement `compile_fail`) | Compiles on `BASE`, **fails at runtime (RED)** (or `compile_fail` doctest unexpectedly compiles on `BASE`) → **passes (GREEN)** on `HEAD`. | **Strict Red→Green Split Check REQUIRED.** |
| **`api`** (brand-new public type, method, or changed signature) | `test_diff` references new symbols, so `BASE + test_diff` **fails to compile**. *(Warning: a compile error is NOT a semantic kill — even a test with zero assertions fails to compile on `BASE`!)* | **Diff line coverage** (every added non-comment code line executes under tests) **+ Rule 2 Semantic Fault Planting** (reviewer plants ≥2 semantic faults inside the new code and verifies tests fail). |
| **`perf`** (pure optimization: identical outputs, faster execution or fewer calls) | Existing and new output tests stay **GREEN** on `BASE`. | **Arithmetic work/dispatch counter** (e.g., compression/kernel/allocation count test that fails RED on `BASE` and passes GREEN on `HEAD`) **and/or** native A/B timing check (`bench-hashes` / `tare`). |
| **`refactor` / `docs` / `tools`** (deletion, internal cleanup, comments, non-shipped scripts) | Behavioral tests stay **GREEN** on both `BASE` and `HEAD`. | Existing suite stays green; if retiring/hiding an API, include a `compile_fail` doctest (which **is** strictly RED on `BASE` → GREEN on `HEAD`!); for tools, include planted-fault controls. |

**Rule for agents:** Never write a meaningless or circular test just to turn `BASE` red. If your commit truly is `refactor` or `perf`, declare that honestly — and if it's a `fix` or `behavior` change, **always write the failing witness test first (real TDD), testing through the public API rather than new private `#[cfg(test)]` helpers wherever possible** so `BASE + test_diff` compiles cleanly and delivers a pure semantic `RED → GREEN` witness rather than a compile error. *(Empirical 24-commit back-test on `BLAKE3-Servil`, Nov 28, 2026: median 7.8 s/commit; 9/24 pure `RED → GREEN` witnesses and 9/24 compile-gated on `BASE` — several of which were real bug fixes whose test called a newly added private helper instead of the public API.)*

---

## Test-Suite Minimization & Pruning (Making Tests Smaller and Faster)

Causal Testing also helps keep test suites lean and fast (especially under slow emulators like Intel SDE or QEMU):

1. **Per-commit pruning:** When a commit adds several new tests and Causal Testing shows only a subset flip `RED → GREEN` on `BASE` while the rest were already green and add no boundary or fault coverage, drop the redundant additions before landing.
2. **Periodic suite pruning (`cargo causal --prune`):** Rank the slowest 10% of existing tests by **unique branches covered (`cargo-llvm-cov` per-test matrix) + unique planted faults killed**. Any slow test whose branch coverage is a strict subset of faster tests and that guards zero unique boundaries or fault classes (e.g., brute-force loops duplicating targeted boundary tests) is a candidate to shrink or delete.
3. **The guardrail:** Never delete an *old* regression test merely because it stays green on *today's* commit — a regression test for a past bug is *supposed* to stay green forever; its counterfactual is the historical bug or planted fault it guards, not today's diff.

---

## Five Harvested Blind-Spot Rules (Lessons From 79 Days of Mutation Testing)

Although we retired blind automated mutation testing, the experiment revealed **five recurring blind spots** where AI and human engineers write green tests that silently fail to test what they think they tested. Check every new test — and plant faults against every one of these during Rule 2 review:

1. **Test exact boundaries, not just middle values.**
   Always probe `0`, `1`, `threshold - 1`, `threshold`, `threshold + 1`, and maximum/overflow bounds (`u64::MAX`, buffer capacity). A single `<` vs `<=` bug hides cleanly behind middle-of-the-range inputs.
2. **Use an independent oracle — never test a predicate against itself.**
   Never write `assert_eq!(wrapper_a(), wrapper_b())` when both call the same helper under test. (Real catch: testing `turn.is_sme2() == Platform::detect().is_sme2()` passed even when `Platform::is_sme2()` was forced to return `false`!) Compare against an independent reference implementation, a raw enum match, or hard-coded known answers.
3. **Test negative and fail-stop paths, not just happy-path outputs.**
   Every `assert!`, bounds check, poison check, or length check in release code needs a test that passes invalid input and proves it panics or aborts (and does not partially corrupt state or write output before failing).
4. **Pair every API retirement with `compile_fail` + a positive control.**
   When making an item private or removing a bridge, add `compile_fail` doctests naming the retired paths **beside** a compiling `no_run` positive control (so a broken import path cannot make `compile_fail` pass vacuously).
5. **Use arithmetic work/dispatch counters when two paths return identical outputs.**
   When an optimization, routing flag, or SIMD/accelerator path computes the exact same mathematical result as its fallback, output-equality tests cannot detect a broken selector. Count kernel entries, fallback hits, allocations, or group dispatches (`#[cfg(test)]` counters) so the test proves *which* path ran without relying on a flaky wall-clock timer.

---

## Agent Playbook: Running Causal Testing Step by Step

When authoring a commit as an AI agent:

1. **Before writing the fix (TDD):** Write the smallest test that reproduces the bug, enforces the new contract, or verifies the API retirement (`compile_fail`). Run it on `BASE` and watch it fail (**RED**).
2. **Check the 5 blind-spot rules:** Verify boundaries, independent oracle, negative/fail-stop path, positive control, and dispatch/work counters where relevant.
3. **Implement the minimal fix** (Chapter 1: simplify/delete first, unwriteable invalid states).
4. **Run the deterministic causal check** (`tools/causal_check.py --base origin/next` — or `cargo causal` once extracted):
   - Confirm the changed tests fail on `origin/next` (for `fix`/`behavior`) and flip green on `HEAD`.
   - Confirm full fast suites pass cleanly (`nextest`, `clippy`, `fmt`, doctests).
5. **Run 1-round cross-family Rule 2 review** (`review-landing`): the reviewer plants 3–5 semantic faults and checks whether the tests kill them. Hold landing **only** for wrong result, UB/memory unsafety, crash/panic, hang/deadlock, or a real slowdown (>2%).
6. **Gate heavy native timing behind fast gates + Rule 2:** Queue dedicated-hardware A/B timing (`cells`) only after fast correctness gates and Rule 2 review pass.

---

## What Causal Testing Does *Not* Replace (1-in-10,000 Killer-Bug Shields)

Causal Testing replaces *blind automated mutation testing* — it does **not** replace our low-daily-cost shields against rare catastrophic bugs:

- **Machine-code formal proofs (`tools/verify/`, Z3)** when assembly/crypto kernels change (catches 1-in-2^32 counter/rotation/OOB bugs no test will stumble onto; 0 daily cost on normal Rust work).
- **Concurrency schedule model checking (`Shuttle` + handcrafted planted-fault controls)** for lock-free pools and pipelines (catches 1-in-100,000 interleaving UAFs/deadlocks in seconds).
- **Guard-page allocators and release-mode fail-stop invariants** (`assert!`, `unsafe_reasons.py`).
- **Supply-chain hardening** (zero runtime dependencies, `cargo-deny`/`cargo-vet`, hash-pinned CI, reproducible releases).
- **Minimal outside-the-box startup self-test** (one tiny chained pass per active hardware ISA execution unit + CPUID silent-misexecution guards, ~30–60 µs).

---

## Reusable Tool Plan: `cargo-causal`

To let any Rust project (and any human or AI coding agent) adopt Causal Testing without writing repo-specific scripts, we are designing a standalone Cargo subcommand: **`cargo-causal`** (planned under `servil-software-factory/cargo-causal`, Experimental until proven across multiple repos).

We prototype the core algorithm first inside `BLAKE3-Servil` (`tools/causal_check.py`) to battle-test every Rust edge case on real commits, then extract the clean, zero-bloat Rust binary (`cargo-causal`).

### Core CLI Interface

```sh
# Default: inspect origin/main..HEAD (or --base SHA), split test vs code hunks,
# verify RED on BASE + test_diff and GREEN on HEAD using only affected tests.
cargo causal --base origin/next

# Explicit commit classification (or auto-inferred from git trailer `Causal-Mode:`):
cargo causal --mode fix       # strict RED (runtime failure or compile_fail) -> GREEN
cargo causal --mode api       # new public API: verify diff line coverage + warn that compile error != semantic kill
cargo causal --mode perf      # verify tests stay green + require work-count witness or --bench hook
cargo causal --mode refactor  # verify tests stay green + optional compile_fail retirement witness

# Optional flags:
cargo causal --coverage       # run cargo-llvm-cov on HEAD and check every changed code line executed
cargo causal --prune          # rank slowest tests by unique branch coverage + planted-fault kills
cargo causal --json           # machine-readable JSON verdict for CI / land.py / agent harnesses
cargo causal --runner nextest # default if cargo-nextest is installed, else cargo test
```

### Architecture (5 Small, Clean Modules)

1. **`git_split` (Rust-Aware Diff Splitter):**
   - Runs `git diff -U0 BASE..HEAD` and parses unified diff hunks.
   - Classifies each hunk as **test** vs **code**:
     - Whole test files: `tests/**`, `benches/**`, `**/tests/**`.
     - Inside `src/**`: uses a tiny, exact Rust lexer/brace-tracker (or `syn` AST span lookup) to identify items annotated with `#[cfg(test)]`, `#[test]`, `#[cfg_attr(..., test)]`, and doc-comment code fences (`/// ```compile_fail`, `/// ```rust`, etc.).
   - Emits two clean patches (`test.patch` and `code.patch`) and extracts the exact list of **added/modified test function names** (`fn test_foo`) and **modified doctest file/line targets**!
   - *Design invariant:* If a hunk straddles test and non-test code cleanly, split at item boundaries; if a hunk mixes `#[cfg(test)]` hooks into a production function (e.g. a `#[cfg(test)]` counter increment), treat the hook cleanly as `code` so `BASE + test_diff` still compiles whenever possible.
2. **`worktree` (Zero-Dirt Isolated Scratch Execution):**
   - Creates a temporary detached `git worktree` at `BASE`, reuses `CARGO_TARGET_DIR` (or a dedicated `target/causal` dir so incremental compilation takes ~1–3 seconds!), applies `test.patch` via `git apply`, and always cleans up the worktree in `Drop` / signal handlers.
3. **`selector` (Fast Targeted Test Runner):**
   - Builds a minimal filter for ONLY the changed/added tests:
     - With `cargo-nextest`: `-E 'test(=foo) | test(=bar)'` (automatically handles workspaces/packages via `-p <pkg>`).
     - With `cargo test`: exact test names + `--doc` when doc fences changed.
   - Runs the targeted filter on `BASE + test.patch` (expecting **non-zero exit with at least one test failure**, distinguishing *compile failure* vs *test assertion failure*!), then runs the exact same filter on `HEAD` (expecting **exit 0 with `>= 1` test executed and passed**).
4. **`coverage` (Optional Diff-Coverage Verifier):**
   - For `--mode api` or `--coverage`: invokes `cargo llvm-cov --json` on the targeted/full test run and maps executed line counts onto `code.patch`'s added/modified executable lines, reporting any untouched code lines cleanly (without any checked-in allowlists!).
5. **`verdict` (Human + Agent + CI Reporter + Self-Test Controls):**
   - Outputs a crisp 5-line summary (mode, changed tests run, RED witness on `BASE`, GREEN confirmation on `HEAD`, wall time) plus `--json` for mechanical landing gates (`tools/land.py` / GitHub Actions).
   - Ships with **planted-fault self-tests** proving `cargo-causal` itself rejects: (a) a bug fix whose new test already passes on `BASE`, (b) a test with `#[ignore]` or 0 tests matched, (c) a compile-only failure misclassified as a semantic kill in `--mode fix`, and (d) a broken fix that stays RED on `HEAD`.

### Milestones for `cargo-causal`

1. **M0 (Now — in `BLAKE3-Servil`):** Implement `tools/causal_check.py` (~150 lines of stdlib Python) + `tools/test_causal_check.py` (planted-fault controls), retire `tools/mutants/` (`-5,225` lines), and validate on `BLAKE3#375`, `#494`, and `0.12.0` landings.
2. **M1 (Extract standalone crate):** Create `servil-software-factory/cargo-causal` (pure Rust, minimal dependencies, exact Rust item/span splitter for `#[cfg(test)]` & doctests, workspace-aware `nextest`/`cargo test` support, `--json` output, GitHub Actions reusable workflow).
3. **M2 (Dogfood across Servil repos):** Run `cargo-causal` in `BLAKE3-Servil`, `b3sum`, and `sigil`, measure false-positive rate and wall-clock time across 50+ real commits, publish benchmarks & case study, and release `cargo-causal 0.1.0` on crates.io!

---

*Related chapters:* [Chapter 1: Philosophy, Strategy, Style](01-philosophy.md) · [Values, tiers, and Official standards](../profile/README.md) · [BLAKE3 Quality Manual](https://github.com/servil-software-factory/BLAKE3/blob/next/docs/quality-manual.md)
