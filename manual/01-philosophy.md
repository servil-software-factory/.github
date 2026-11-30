# Servil Software Factory Manual — Chapter 1: Philosophy, Strategy, Style

Have fun! Optimism and positivity make you, and the people you work with, more effective.

Simplicity and complexity are easy to overlook while solving the problem right in front of you. Step back, look with fresh eyes, and imagine how your diff reads to someone else. Simplicity pays compounding returns for your future self and for others — your emotional response to beauty is a good guide.

Read this chapter at the start of every session and after compaction. Whenever you notice one of the triggers below, pause and follow up in the full chapter before writing more code.

## Six triggers

1. **Adding a mechanism, mode, cache, or bridge?** → **Simplify or delete first.**
   Prefer the simplest design that meets the contract and performs well: one source of truth, fewest concepts, fewest modes and runtime branches. Before patching an inherited mechanism, ask whether deleting or replacing it is cleaner. Read your diff as an inventory — every type, flag, file, and rule must earn its place.

2. **Leaving a half-migration, duplicate, or "later" cleanup?** → **Finish in one landing; extirpate vestiges immediately.**
   Cut changes small enough that one landing finishes them, and delete superseded paths in the same commit without spending time measuring them. Collapse duplicates into one implementation with two users. Between tasks, take a dedicated pass — and run periodic whole-repo cross-family **style audits** against this chapter — just to look for what can be simplified, tightened, or deleted.

3. **Writing "caller must…" in a comment, or reaching for a new crate?** → **Make invalid states unwriteable, and keep the relied-upon base tiny.**
   Put invariants into private fields, checked constructors, newtypes, explicit state machines, and RAII guards so the compiler enforces them for internal and external callers alike. Keep safety/correctness checks active in release builds (fail stop, no silent fallbacks), justify every `unsafe` and `debug_assert!`, prefer small owned code over third-party dependencies, hash-pin every build/CI input, and dogfood [`git-bolt`](https://github.com/servil-software-factory/git-bolt) (`git bolt enable --local` in default `ignore` mode; requires Git 2.56+) to attach transparent 256-bit BLAKE3 integrity headers to new commits and pin new tags with digest-bound names (`<tag>+blake3-<64-hex>`). *(Full chapter: [`profile/README.md`](../profile/README.md), `BLAKE3` [`docs/quality-manual.md`](https://github.com/servil-software-factory/BLAKE3/blob/next/docs/quality-manual.md).)*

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

*Next chapters:* [Chapter 2: Causal Testing (`02-causal-testing.md`)](02-causal-testing.md) · [Values, tiers, and Official standards (`profile/README.md`)](../profile/README.md) · [Procedures & gates (`BLAKE3/CONTRIBUTING.md`)](https://github.com/servil-software-factory/BLAKE3/blob/next/CONTRIBUTING.md) · [Quality engineering (`BLAKE3/docs/quality-manual.md`)](https://github.com/servil-software-factory/BLAKE3/blob/next/docs/quality-manual.md) · [Benchmarking methodology (`bench-hashes/METHODOLOGY.md`)](https://github.com/servil-software-factory/bench-hashes/blob/next/METHODOLOGY.md)
