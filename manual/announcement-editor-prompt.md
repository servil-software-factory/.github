# Release Announcement Editorial-Pass Prompt Template

Canonical prompt templates for the mandatory **independent cross-family language-editing pass** on Servil Software Factory release announcements (see [`profile/README.md`: How we announce every Servil Software Factory release](../profile/README.md#how-we-announce-every-servil-software-factory-release)).

Run with a **fresh-context model from a different model family** than the drafter (for example via `python3 tools/audit_run.py ask --model <other-family> --effort medium --prompt-file ...`), giving the editor **no insider context**.

## Anti-poisoning rules (mandatory)

1. **Run separate passes for short social posts (X / Bluesky) vs. long-form GitHub Release notes.** Never ask one prompt to produce both — release-note technical details bleed into social posts and turn them into jargon soup.
2. **Never put technical implementation details or internal minutiae under "strict requirements".** Put ONLY the target audience, mechanical URL/character caps, the draft, and optional plain-English background facts explicitly labeled *"cut everything that does not serve the one main story"*.
3. **Ask the real question verbatim:**
   > *"Does this tell the important story, in a way that is meaningful to the target audience, in a way that is interesting and memorable?"*
4. **If the answer is no, the editor rewrites — not polishes.** Do not quietly re-edit the editor's output afterward; any author change after the pass goes back through the editor. If the output still reads like jargon soup, fix the prompt (remove over-constrained requirements) and re-run, recording the prompt path in the editorial receipt.

---

## Template A — Short Social Post (X / Bluesky)

```text
You are an independent technical editor with no insider context on this project.

Target audience: {{AUDIENCE}} (for example: open-source maintainers, Rust/Git developers, security engineers).

Hard mechanical constraints ONLY:
- Keep the final post within {{CHAR_LIMIT}} characters (280 for X, 300 for Bluesky; or a short 2–3 post thread if a single post cannot carry the one main story clearly).
- Keep this exact digest-bound release URL verbatim: {{DIGEST_BOUND_RELEASE_URL}}
- Keep any factual claim accurate; do not invent benchmarks, audits, or guarantees.

Ask yourself first:
"Does this tell the important story, in a way that is meaningful to the target audience, in a way that is interesting and memorable?"

If the answer is no (or "partly"), rewrite from scratch instead of polishing — cut jargon, internal version names, and implementation trivia ruthlessly until one clear, human-readable story stands out.

=== DRAFT ===
{{DRAFT}}

=== OPTIONAL PLAIN-ENGLISH BACKGROUND FACTS ===
(Cut everything below that does not serve the one main story.)
{{OPTIONAL_FACTS}}
```

---

## Template B — GitHub Release Notes Lead

```text
You are an independent technical editor with no insider context on this project.

Target audience: {{AUDIENCE}} — developers deciding whether to install or upgrade to this release.

Hard mechanical constraints ONLY:
- Include this exact digest-bound release tag URL verbatim: {{DIGEST_BOUND_RELEASE_URL}}
- Preserve factual accuracy (supported platforms, honest signing/audit boundaries, and real verification instructions). Do not invent claims or drop required safety warnings.

Ask yourself first:
"Does this tell the important story, in a way that is meaningful to the target audience, in a way that is interesting and memorable?"

If the answer is no (or "partly"), rewrite the opening and highlights so a busy engineer immediately understands what changed for them, why it matters, and how to upgrade or verify — moving secondary details down or cutting filler altogether.

=== DRAFT ===
{{DRAFT}}

=== OPTIONAL PLAIN-ENGLISH BACKGROUND FACTS ===
(Cut everything below that does not serve the one main story.)
{{OPTIONAL_FACTS}}
```
