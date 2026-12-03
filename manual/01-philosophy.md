# Servil Software Factory Manual — Chapter 1: Philosophy, Strategy, Style

Have fun! Optimism and positivity make you, and the people you work with, more effective.

Simplicity and complexity are easy to overlook while solving the problem right in front of you. Step back, look with fresh eyes, and imagine how your diff reads to someone else. Simplicity pays compounding returns for your future self and for others — your emotional response to beauty is a good guide.

Read this chapter at the start of every session and after compaction. Whenever you notice one of the triggers below, pause and follow up in the full chapter before writing more code.

## Six triggers

1. **Adding a mechanism, mode, cache, or bridge?** → **Simplify or delete first.**
   Prefer the simplest design that meets the contract and performs well: one source of truth, fewest concepts, fewest modes and runtime branches. Before patching an inherited mechanism, ask whether deleting or replacing it is cleaner. Read your diff as an inventory — every type, flag, file, and rule must earn its place.

2. **Leaving a half-migration, duplicate, or "later" cleanup?** → **Finish in one landing; extirpate vestiges immediately.**
   Cut changes small enough that one landing finishes them, and delete superseded paths in the same commit without spending time measuring them. Collapse duplicates into one implementation with two users. Between tasks and after major features, run a dedicated whole-repo cross-family **Simplicity Audit** (separate from security/bug audits — see below) just to look for what can be simplified, collapsed, or deleted.

3. **Writing "caller must…" in a comment, or reaching for a new crate?** → **Make invalid states unwriteable, and keep the relied-upon base tiny.**
   Put invariants into private fields, checked constructors, newtypes, explicit state machines, and RAII guards so the compiler enforces them for internal and external callers alike. Keep safety/correctness checks active in release builds (fail stop, no silent fallbacks), justify every `unsafe` and `debug_assert!`, prefer small owned code over third-party dependencies, hash-pin every build/CI input, and dogfood [`git-bolt`](https://github.com/servil-software-factory/git-bolt) (`git bolt enable` once globally; requires Git 2.56+) to attach transparent 256-bit BLAKE3 integrity headers to new commits across both SHA-1 and SHA-256 repos and pin new tags with digest-bound names (`<tag>+blake3-<64-hex>`). *(Full chapter: [`profile/README.md`](../profile/README.md), `BLAKE3` [`docs/quality-manual.md`](https://github.com/servil-software-factory/BLAKE3/blob/next/docs/quality-manual.md).)*

4. **Adding a check, hitting a flake/hang twice, or waiting serially?** → **Practice Causal Testing, fix the root, cut low-ROI wait cycles.**
   No test, check, or control counts until you have seen it fail against `BASE` (Causal Testing: fast red→green split check) or against an intelligent planted semantic fault. Never repeat a hang-and-wait cycle twice — stop and fix the root cause. Overlap independent fast gates, hold heavy dedicated-hardware timing runs until fast gates and one-round cross-family AI review pass, and obey Rule 2 strictly (one review round per landing; hold only for wrong result, UB/crash, hang, or real slowdown, and file non-blocking polish as follow-ups). *(Full chapters: [Chapter 2: Causal Testing](02-causal-testing.md), `BLAKE3` [`CONTRIBUTING.md`](https://github.com/servil-software-factory/BLAKE3/blob/next/CONTRIBUTING.md).)*

5. **Touching hot code, resource lifetimes, or timing?** → **Speed, efficiency, and halting are part of correctness.**
   A slowdown or background spin with no caller is a bug; count cache lines, page faults, and cross-core traffic, not raw struct size. Use crash-only lifetimes for process/thread singletons and caller workspaces, and free dynamically constructed library objects cleanly rather than inventing a custom allocator. Measure natively with `bench-hashes` (`clocks`, alternating fresh layouts, all cells judged together); VMs are best-effort timing. *(Full chapter: [`bench-hashes/METHODOLOGY.md`](https://github.com/servil-software-factory/bench-hashes/blob/next/METHODOLOGY.md).)*

6. **Scoping docs, naming rules, or supporting a platform?** → **Be plain, positive, and honest about boundaries.**
   Phrase rules positively, keep one audience per document, and classify every supported platform into one of two explicit tiers (refusing unlisted targets clearly at build time):
   - **Tier 1 (Proved & Native-Tuned):** built, formally proved, tested, and performance-tuned on quiet, dedicated native hardware (`bench-hashes` A/B regression gating).
   - **Tier 2 (Proved & Emulated-Tested, Best-Effort Speed):** held to the **exact same correctness bar as Tier 1** (machine-checked formal proofs of all assembly kernels, instruction-model cross-checks against official ISA reference simulators such as Sail plus QEMU, full emulated test suites, Causal Testing, and independent cross-family audits), with simple, clean, **best-effort performance** and no native timing claims (plainly noting that silicon-specific errata and real-board quirks rely on community hardware reports).
   Follow every practice for its purpose — waive checks that cannot observe a change in one checkable sentence.

---

## Formal verification: prove what we can — and get the *spec* right

We try to make machine-checked proofs (Lean 4, and Z3 for machine code) of whatever we can: canonical encodings, parsers, verifiers, protocol state machines, arithmetic kernels. A proof, however, never links code to reality directly. It links **code to a spec** — and the value of the whole exercise stands or falls with that spec. Writing the spec is the important, underappreciated, and tricky part:

1. **The spec comes first and stands alone.** It is a short, human-readable, normative document (like `git-bolt`'s `SPEC.md`) stating the user-visible guarantee in the vocabulary of the problem — files, commits, digests, messages — not in the vocabulary of the implementation. A reader who has never seen the code must be able to say what would count as a violation.
2. **Never prove a transliteration.** If the Lean model is a line-by-line translation of the Rust, the proof shows the code matches itself and catches nothing. The spec is derived independently: from the protocol or paper, from first principles, and from test vectors produced by a second implementation. Where two independent implementations exist (for example Rust and Go), the spec is what they are both checked against.
3. **State assumptions explicitly.** Every proof lists what it takes as given — for example, collision resistance of the hash function, or correctness of a compression kernel proved separately in Z3. An unstated assumption is a hole a reader cannot see; a stated one is a boundary a reader can judge.
4. **Prove the boundary cases, not the happy path.** The properties that matter live at the edges the tests historically miss: empty and body-less inputs, unmatched or duplicate headers, shallow/truncated histories, substituted pins. If the spec is silent on an edge, the proof is silent too — spec gaps, not proof gaps, are where verified systems fail.
5. **Keep the proved model from drifting — and cross-check the ISA model against silicon.** Differential conformance tests run the shipped code against the spec's model and vectors on every change. Whenever a PR adds or modifies instruction semantics in a machine-code verifier (`tools/verify/`), cross-check every kernel's vector and memory instruction forms against real CPU / reference-simulator execution (`cross_check_x86.py`, `cross_check_sme.py`, Sail/QEMU) so generator and verifier cannot share a wrong instruction model.
6. **Test specs cold for implementability, and pin them by hash.** Every normative spec (`SPEC.md` / `*_SPEC.pdf`) passes a zero-context implementability audit (given *only* the standalone spec artifact: *"Can you write a byte-for-byte compatible, conformant, secure implementation from this alone?"*), ships machine-readable KATs verified by at least two independent implementations (including non-palindromic endianness cases, chunk boundaries, and negative rejections), and is cited by exact version, date, and BLAKE3 hash in companion proofs and docs.
7. **Say plainly what is not proved.** Every verification effort names its remainder: the I/O shell, the host program's behavior, the compiler, the hardware. The proof narrows what a user must rely on; it never eliminates reliance.

---

## Simplicity Audits: hunt for deletions separately from bugs

Incremental features, fixes, and security hardening naturally leave behind geological strata — parallel maps, second passes, duplicated walkers, wrapper chains, and mirror-image codecs. We clear them systematically with periodic **Simplicity Audits**:

1. **Keep Simplicity Audits strictly separate from Security Audits.** When you ask a reviewer for bugs and style together, bug-hunting crowds out deletion. A Simplicity Audit explicitly tells fresh-context reviewers (two different model families, given the whole module or crate) to *assume the code works* and hunt exclusively for concepts, states, passes, wrappers, and files that can be deleted, collapsed, or flattened.
2. **Audit whole modules, not single diffs.** Accumulated complexity is invisible in any one small PR; it jumps out immediately when you read the whole crate at once after a wave of features lands.
3. **Require concrete designs and honest LOC/risk estimates.** Vague advice ("refactor this file") wastes time. Every candidate names exact lines, what complexity exists today, the simpler replacement, estimated net LOC deleted, and any security, performance, or public-API trade-off.
4. **Verify every proposal against invariants before cutting.** Reject simplifications that silently regress hot-path performance, blow up memory, weaken fail-closed boundaries, or break a `1.x` public API. Keep only simplifications that preserve every guarantee while shrinking the mental model.
5. **Land under the full verification bar.** A Simplicity Pass runs the exact same test suites, planted-fault controls, conformance checks, benchmarks (where hot paths move), and cross-family Rule 2 review as any feature landing.

---

## Commit integrity (`git-bolt`): 256-bit BLAKE3 over every commit and release

We do not rely on SHA-1 collision detection alone to protect repository history. Every factory repository dogfoods [`git-bolt`](https://github.com/servil-software-factory/git-bolt) (`v1.2.0+`):

1. **Enable once, protect both SHA-1 and SHA-256 repos.** Running `git bolt enable` once writes Git 2.56+ native `[hook]` entries globally (leaving `core.hooksPath`, Husky, and `pre-commit` untouched). Every commit you create or rebase in both SHA-1 and native SHA-256 (`extensions.objectFormat = sha256`) repositories automatically carries `bolt-tree` and `bolt-parent` 256-bit BLAKE3 commitments, and every `git fetch` verifies carrying chains automatically. Migrating a repository from SHA-1 to SHA-256 (`git fast-export --all | git fast-import`) preserves the exact same 64-hex canonical BLAKE3 commit ID (for trees without unasserted submodules).
2. **Signed commits and fast local hooks.** Locally created SSH, OpenPGP, and X.509 signed commits are re-signed automatically over the carrying payload (`bolt.resign = true`, covering both `gpgsig` and `gpgsig-sha256`). Hooks use a strictly local, BLAKE3-checksummed pack/loose digest cache (`GBC1` / `GBC2`), while explicit audit commands (`git bolt fsck`, `check`, `id`, `coverage`) always verify raw objects memory-only.
3. **Strict org-wide CI and digest-bound release tags.** Org ruleset `git-bolt-pr-enforcement` runs the SHA-256-verified reusable workflow [`require-git-bolt.yml`](../.github/workflows/require-git-bolt.yml) on PRs across `BLAKE3`, `git-bolt`, `git-bolt-app`, `jj-bolt`, `cargo-causal`, and `terraform-provider-gitbolt`. Every release tag is digest-bound (`<tag>+blake3-<64-hex>`), and every release announcement links the full digest-bound tag URL.
4. **Never use GitHub's rebase-merge on multi-commit carrying PRs.** GitHub's rebase-merge rewrites committer timestamps without updating child `bolt-parent` headers. Land carrying PRs by local fast-forward push (`tools/land.py` on `BLAKE3`) or with [`/bolt-merge`](../.github/workflows/bolt-merge.yml), which stamps and self-verifies the merge or squash commit before pushing with `--force-with-lease`.

---

## Pre-Release, Workload, and Repo-Baseline Assurance

Per-commit tests and proofs catch local bugs; release and environment boundaries catch the rest. Across factory repositories we apply five lightweight checks:

1. **Cumulative-diff two-family RC audit (before every stable tag).** Run a fresh-context audit from two different model families over the full `prev-tag..HEAD` diff, explicitly hunting **host, OS, ABI, and runtime boundaries** that unit tests miss: bare-metal trap fall-through, real-time scheduler (`SCHED_FIFO`) priority inversion, pre-2.34 glibc / musl / macOS / Windows linkers, `no_std` feature matrices, assembly ABI hygiene (`vzeroupper`, callee-saved registers, stack alignment, `.cfi` unwind info), and guard-page boundary cases.
2. **Interleaved real-caller workloads alongside microbenchmarks.** Isolated microbenchmarks miss ISA mode-switch stalls (e.g., `SME2 <-> NEON` or `AVX-512 <-> AVX2`) and cache working-set eviction. Whenever SIMD dispatch thresholds or execution modes change, verify at least one interleaved downstream workload (e.g., `signet` KeyGen/Sign/Verify + mixed-size `b3sum`) on native hardware alongside `cells`.
3. **Clean-`$HOME` real-user shell smoke tests for CLI and hook tools.** Unit harnesses mock the environment that real callers run in. Every CLI/hook tool (`git-bolt`, `jj-bolt`, `b3sum`) runs its installed binary in a clean temporary `$HOME` through real end-user workflows (`git clone` — normal, shallow, submodule — `git fetch`, `git rebase`, `git worktree`, `git tag`) with global hooks active.
4. **Uniform mechanical ratchets & automated pre-release verification.** Keep the baseline mechanical and low-friction across Rust repos: [`cargo-causal`](https://github.com/servil-software-factory/cargo-causal) for deterministic `RED -> GREEN` checks, non-rising `counts.py` ratchets (`unsafe`, `debug_assert!`, `Drop`, `cargo-vet` exemptions converging toward zero), planted-fault `controls.py` self-tests for every custom gate, and a deterministic pre-release verifier checking version parity, `CHANGELOG` sync, byte-reproducible `.crate` dual hashes (SHA-256 + BLAKE3), digest-bound tag integrity, fresh chart provenance, and terminology hygiene.
5. **Honest benchmark parity & source-verified external audits.** Every cross-implementation timing table discloses exact commits, ISA backends (`AVX-512`/`AVX2`/`SHA-NI`/`FEAT_SHA256`/portable `ref`), cache state, and author affiliation for every contender. For papers and PDFs, run a fresh-context salience pass plus a one-shot external rendered-PNG layout check (never accumulating images in long agent sessions), and verify every auditor claim at primary source before acting on it.

---

*Next chapters:* [Chapter 2: Causal Testing (`02-causal-testing.md`)](02-causal-testing.md) · [Values, tiers, and Official standards (`profile/README.md`)](../profile/README.md) · [Procedures & gates (`BLAKE3/CONTRIBUTING.md`)](https://github.com/servil-software-factory/BLAKE3/blob/next/CONTRIBUTING.md) · [Quality engineering (`BLAKE3/docs/quality-manual.md`)](https://github.com/servil-software-factory/BLAKE3/blob/next/docs/quality-manual.md) · [Benchmarking methodology (`bench-hashes/METHODOLOGY.md`)](https://github.com/servil-software-factory/bench-hashes/blob/next/METHODOLOGY.md)
