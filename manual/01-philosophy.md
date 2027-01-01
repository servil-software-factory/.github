# How we build software

Be optimistic, and be positive. This helps you do better work, and it helps those around you do better work, too.

The quickest way to explain how we work is to follow one small change through the shop.

Suppose a function gives the wrong answer when its input is exactly one block long. The author, who may be a person or an AI agent, begins with a test that catches the mistake on the old code. Until a test has caught a real mistake, we don't know that it can.

Next comes a look around. Does this code need to exist? Often a bug lives in a special case that a simpler design wouldn't have, and the best repair is a deletion. If the code must stay, perhaps a type can be reshaped so that the mistake no longer compiles. A bug nobody can write is one nobody has to find.

Now the fix goes in and the test passes. It caught the mistake on the old code and passes on the new, so we know what the change accomplished.

Then a reviewer tries to fool us. This is an AI model from a different family than the one that wrote the code. It plants a few believable bugs and runs the tests. A bug that slips through shows us the test we forgot to write.

If the change touches assembly, a solver compares the machine code with a written specification. If it touches a hot path, we time it, because to us a slowdown is a bug.

The work lands whole, and the code it replaced leaves in the same commit.

The rest of this chapter takes up the habits behind that story.

## Delete first

Every type, flag, file, and mode asks something of everyone who reads the code after you. Before adding one, see whether the problem goes away when something else does. Before repairing an old mechanism, ask what would happen if it were gone.

Read your own diff as an inventory, and make each item account for itself. When two pieces of code do the same job, keep one and give it two callers. When a new path replaces an old one, remove the old one while you still remember how it worked.

**Tripwire words: "best effort" and "fallback".** Whenever you, a colleague, or an auditor hear yourself saying *"best effort"* or *"fallback"*, pause and re-read this section and [Chapter 2: Contracts, modes, and shifting obligation to callers](02-contracts-and-caller-obligations.md). Either do the thing in the one and only best way, fail-stop cleanly, or delete the mechanism.

**Tripwire habit: implementing a lexer or parser.** Whenever you find yourself writing a hand-rolled lexer, comment stripper, brace counter, symbol demangler, or text/AST scraper for Rust, Lean, C, assembly, or tool output, stop and reconsider. Custom parsers silently grow into brittle weed-gardens and inflate the unverified codebase. Ask the real compiler, proof kernel, or tool for structured output (`rustc`, `rustdoc --output-format json`, `clippy`, `llvm-readobj --demangle --elf-output-style=JSON`, `lean`/`leanexport`), or reshape the source code itself — for example, factor out a small standalone module that the compiler checks directly — so no custom parser is needed at all.

Anchor every retention decision to the project's explicit public Contract (see [Chapter 2](02-contracts-and-caller-obligations.md#where-users-and-engineers-find-the-contract)). Internal helpers, caches, and internal unit tests serve today's implementation and remain free to simplify or delete whenever a cleaner design wins.

Rely on your eye, too. Code that looks beautiful to a fresh reader is usually code that has been understood.

## Make mistakes hard to write

A comment that says "caller must" is a request. A type is a rule, and the compiler enforces it at every hour of the day.

We put invariants behind private fields and checked constructors, and let guard objects clean up after themselves. Our own code goes through the same checked doors as everyone else's. After we rebuilt the stateful types in BLAKE3-Servil this way, we ran twelve blinded audits comparing the old code with the new. Findings fell from 168 to 29.

Some conditions can only be checked while the program runs. Where a broken one could mean a wrong answer or damaged memory, keep the check active in release builds and terminate cleanly — see [Chapter 3: Crash-only fault handling](03-crash-only.md).

## Rely on a check after you have seen it catch a mistake

A smoke alarm that has never gone off may be working perfectly, or it may have no battery. Press the test button.

We press it everywhere. A regression test must catch the bug on the old code. A proof tool must reject a kernel we have broken on purpose. A dependency gate must turn away a forbidden crate. [Chapter 4](04-causal-testing.md) shows how to do this for ordinary tests, and it is the easiest of our habits to borrow.

## Treat speed as part of the job

A hash function that returns the right answer slowly has let its caller down, and so has a thread that spins when nobody has asked it for anything.

We measure on quiet, dedicated machines, alternating the old build with the new, using [`bench-hashes`](https://github.com/servil-software-factory/bench-hashes). When a result surprises us, we count cache lines, page faults, and traffic between cores, since that is usually where the time went.

## Say which platforms you stand behind

We sort supported platforms into two tiers. Both meet the same standard of correctness.

**Tier 1** is proved, and tuned on dedicated native hardware: Linux x86-64, Windows x86-64, macOS AArch64, and Linux AArch64, along with bare-metal `*-unknown-none` targets that share those kernels.

**Tier 2** is proved to the same standard and tested in CI or emulation, without dedicated-hardware tuning: 64-bit RISC-V and Arm Cortex-M. Quirks of a particular chip or board come to us through reports from the people who own one.

A target outside both tiers gets a clear refusal at build time.

## Hold audits that look only for deletions

Complexity arrives in small, reasonable pieces. Each change makes sense on the day it lands, and a year later there are three ways to walk the same tree. No single diff will show you this. You have to read the whole module at once.

So we hold simplicity audits, apart from the hunt for bugs. A reviewer asked for both will chase the bugs and forget the clutter. We give AI models from three families this manual, the entire module, a free hand, and one question: what could be simpler, or gone? Reading the manual first — especially [Chapter 2: Contracts, modes, and shifting obligation to callers](02-contracts-and-caller-obligations.md) — keeps reviewers aligned with our principles rather than assuming generic defaults. The [playbook and prompt](simplicity-audit-prompt.md) are the exact ones we use ourselves.

Each proposal names the lines, the simpler replacement, and the cost. We evaluate every high-impact proposal on its own merits against the project's public Contract — including bold deletions spotted by just one auditor. Whatever honors the Contract and shortens the code is a candidate to land now, even when it is disruptive, and it passes the same tests and review as any other change.

## Write for one reader at a time

Decide who a document is for, and write to that person. These chapters are for people; [AGENTS.md](../AGENTS.md) speaks to AI agents. Say what to do. Link to a number that changes, and spare yourself the chore of correcting copies.

## The rest of the manual

- [Chapter 2: Contracts, modes, and shifting obligation to callers](02-contracts-and-caller-obligations.md) — explicit contracts, minimum useful modes, never falling back, and shifting obligation and control to callers
- [Chapter 3: Crash-only fault handling](03-crash-only.md) — terminating cleanly on faults with zero fail-stop I/O and skipping memory-forensics theater
- [Chapter 4: Causal testing](04-causal-testing.md) — tests that prove a change did something
- [Chapter 5: Supply chain](05-supply-chain.md) — relying on less, and pinning the rest
- [Chapter 6: Compiler checks and lints](06-compiler-checks-and-lints.md) — what should break a build
- [Chapter 7: Pre-registered audits](07-preregistered-audits.md) — publishing the question before the answer
- [Chapter 8: Formal verification](08-formal-verification.md) — proofs, and the specifications they lean on

The [organization profile](../profile/README.md) describes the projects themselves.
