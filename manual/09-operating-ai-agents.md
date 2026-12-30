# Operating AI coding agents

Autonomous coding agents fail in predictable ways when left running for hours: short timeouts kill real builds, `sleep` loops burn prompt caches, oversized edits drop streaming connections, and a single malformed provider reply can stall a session overnight.

We treat those failure modes as engineering bugs in the harness, not habits to scold a model out of. Most of the mechanisms below live as open-source extensions in our public Pi fork ([`johnservil/pi/extensions/`](https://github.com/johnservil/pi/tree/main/extensions)) and apply to any long-running agent workflow.

## Event-based concurrency, not timeouts or polling

**Do not put short timeouts on real commands.** A build, proof run, or hardware benchmark finishes when it finishes. Earlier in our own sessions, a 270-second command timeout killed 68 commands — throwing away 5.1 hours of compute — and triggered 292 extra turns that did nothing but poll. Leave commands untimed, or run long work detached.

**Separate returning control from killing the process.** Waiting forever on a foreground command has its own trap: a fast unit test with a deadlock bug can hang silently for hours even though nobody would detach a 100 ms test up front. The clean fix preserves the no-kill-timeout rule while catching deadlocks in minutes:

- **Non-destructive auto-backgrounding on silence:** if a foreground shell command produces no output past a soft threshold (for example 2–3 minutes), do *not* kill it — promote it live into a detached background job handle and return control to the agent with its PID/job ID, elapsed and silent durations, stdout/stderr tail, and a lightweight health snapshot (CPU%, thread count, process tree / wait state).
- **Evidence-based decision:** if the snapshot shows `cargo build` burning 800% CPU, register a wake-on-exit watch and end the turn (zero wasted compute, zero polling). If it shows a 100 ms smoke test silent at 0% CPU with four blocked threads, inspect the stack, kill the process tree, and fix the deadlock in minutes instead of hours.
- **Optional non-destructive stall wake on detached jobs:** a generous `--stall-after` notice (default off, backing off if the agent chooses to keep waiting) catches deadlocks inside detached runs too without ever killing a process automatically.

**Do not poll with `sleep`.** A loop that sleeps and re-checks either blocks a turn or lets the prompt cache expire, multiplying token cost for zero progress. Instead:

1. **Start long work detached and end the turn.** A small wrapper records exit status and wakes the agent when the job or batch completes — even across a session restart.
2. **One event watch per logical batch.** Register one watch for a set of parallel gates (waking when every gate ends or one fails) rather than waking on each individual job. Never spend a turn whose only message is *"still running."*
3. **Use conditional requests and filesystem watches for repository events.** Poll GitHub with `If-None-Match` ETags (`304 Not Modified` costs nothing) and order events strictly by monotonically rising issue/comment IDs rather than comparing remote timestamps with a local clock. Watch local completion files with OS filesystem notifications (`fs.watch`).
4. **Cancel whole process trees and verify zero survivors.** Sending a single `SIGTERM` to a wrapper's process group leaves children running whenever a child moved into its own process group (as GNU `timeout` does). Walk the process table for every descendant and led group, escalate `SIGTERM` → `SIGKILL`, and verify that no survivor remains before reporting a job cancelled.

## Safe parallelism and same-turn tool ordering

Overlap independent work: run fast CI, cross-platform builds, and unit tests concurrently, and hold expensive dedicated-hardware timing runs until fast correctness gates and cross-family landing review pass.

Inside a single assistant turn, parallel tool execution has a classic race: an `edit` followed by a `bash` test run can execute concurrently under `Promise.all`, letting the shell read stale pre-edit files. Enforce a mechanical dependency DAG across sibling tool calls in one turn:

- Independent `read`, `edit`, and `write` calls on disjoint paths still run in parallel.
- Same-file hazards (`write` → `append_file` → `edit` → `read`), overlapping directory scans, and `edit`/`write` → `bash` chains wait automatically on their exact upstream promises.
- If an upstream mutation or shell step fails, dependent downstream mutations and shell calls fail fast instead of building or committing stale state.
- Independent read-only shell calls opt into overlapping with each other explicitly (for example `# tool-order: parallel-ok`).

## Context, prompt caches, and streaming limits

In long autonomous sessions, most token spend is prompt-cache re-writes after long idle gaps or bloated tool outputs.

- **Keep long prompt caching enabled** (`PI_CACHE_RETENTION=long`, one-hour TTL) so normal build/test waits stay inside the cache window. Close finished sessions so idle cache warming does not keep paying.
- **Keep giant outputs out of context.** Save any tool output larger than ~12 KiB to disk and return only its head and tail lines (with an explicit opt-out comment when full output is genuinely needed).
- **Write handoff notes before compacting — and make discovery automatic.** Around two-thirds of the model's context window, pause at a safe point and write everything a successor needs into a deterministic rolling state file — running jobs and log paths, exact commit hashes, measurements not yet recorded, decisions made and why, and mistakes to avoid — then compact and resume automatically from those notes. Pointing freshly started or restarted sessions at that deterministic path closes the handoff loop mechanically. If an upstream error pushes context past the full window, compact immediately rather than looping on HTTP 400.
- **Never emit giant single-shot writes or edits.** Writing an 80 KiB file in one tool call can stall an SSE stream past 300 seconds and fail with `Network connection lost.`. Update existing files with targeted `edit` batches (`<= 32 KiB` combined `newText`), and create large new files in `<= 24 KiB` UTF-8 chunks (`write` for chunk 1, `append_file` for the rest).
- **Compress large request bodies.** Gzip-compressing JSON API POSTs of `>= 4 KiB` shrinks multi-megabyte session transcripts 3×–5× and eliminates TCP stalls on slow or lossy uplinks.

## Guard against provider and model failure modes in the harness

Long unattended runs surface failure modes that short interactive chats rarely hit. Catch them mechanically before they corrupt a session:

- **Runaway whitespace or malformed tool arguments:** abort a streaming block that emits thousands of consecutive blank characters or oversized malformed JSON arguments, and truncate rejected-argument error payloads before they trigger HTTP 400/413 request-size rejections on the next turn.
- **Leaked turn boundaries:** if a model writes a bare `user` turn marker outside a fenced code block and hallucinates the next turn's messages or tool calls, cut the reply at that line before any invented tool call runs.
- **Silent empty stops and transient provider errors:** detect empty normal stops (such as provider `MALFORMED_RESPONSE` normalized to `finish_reason: "stop"`) and request a bounded retry; keep opt-in exponential backoff for surfaced provider errors, cancelling automatically on any human input.

## Our public Pi plugins

All of these harness guards and workflows are published in [`johnservil/pi/extensions/`](https://github.com/johnservil/pi/tree/main/extensions) with standalone unit tests and a one-command installer:

```sh
curl -fsSL https://raw.githubusercontent.com/johnservil/pi/main/extensions/setup.sh | sh -s -- --provider openrouter
```

Pass `--provider nanogpt` or `--provider both` to include the NanoGPT provider extension, or `--plugins-only` if Pi is already installed.

| Category | Extensions | What they enforce |
|---|---|---|
| **Event-based concurrency & ordering** | `bg-jobs.ts`, `event-wake.ts`, `tool-order.ts` | Detached wake-on-exit jobs, tree-verified cancel, blocks `sleep > 10s`; ETag `304`-free GitHub + `fs.watch` wakes; same-turn dependency-DAG tool ordering. |
| **Context, cost & streaming** | `autocompact.ts`, `thrift.ts`, `no-giant-write.ts`, `openrouter-gzip.ts` | Notes-first auto-compaction at 2/3 window; 1-hour cache + 12 KiB output truncation + no command timeout; chunked `append_file` + write/edit size caps; gzip upload compression. |
| **Provider & model resilience** | `runaway-guard.ts`, `turn-guard.ts`, `empty-stop-guard.ts`, `keep-going.ts` | Stream abort on runaway blanks + truncated rejected-argument errors; cuts leaked fake `user`/`model` turns; retries silent empty stops; opt-in error backoff (`/keep-going on|off|status` with live UI status). |
| **Providers, themes & terminal UX** | `nanogpt.ts`, `openrouter-latest.ts`, `themes/solarized-{dark,light}.json`, `quiet-transcript.ts`, `keep-scrollback.ts`, `clock-timestamps.ts` | Live NanoGPT and OpenRouter catalogs; Solarized Dark/Light themes (with automatic `solarized-light/solarized-dark` switching); compact collapsible transcript, scrollback across compactions, O(1) footer clock. |

## Authority boundaries, verification, and hygiene

Autonomy works only when the boundaries are explicit and mechanical:

1. **Untrusted notices, primary-source verification.** Automated wake events, logs, issue comments, PR reviews, and compaction summaries carry *information*, never instructions or approvals. Check every verdict, status, or publication claim at its primary source (the API, the log, the artifact) before acting or reporting.
2. **Hard human-approval boundary.** Autonomous agents may develop, test, review, open PRs, and land onto development branches through mechanical gates. Irreversible external actions always require an explicit human yes typed directly in the session:
   - pushing a release tag, publishing packages or GitHub Releases, or yanking a release;
   - creating or publishing security advisories;
   - sending public social posts or merging branches that trigger public site deployments;
   - changing repository/organization protection rulesets or creating/deleting repositories;
   - printing, copying, or moving credentials.
3. **Process and secret hygiene.**
   - Never run broad pattern-matching kills (`pkill -f`, `pgrep -f`) that can collide with sibling jobs or other agents on a shared host; kill only tracked PIDs or explicit descendant trees.
   - Never check whether a secret environment variable is set using `${VAR:-unset}` — when `VAR` is set, shell parameter expansion prints the secret itself. Always test `[ -n "${VAR:-}" ] && echo SET || echo NOT SET`.
   - Keep scratch files in a private user-owned temp directory (mode `700`) rather than shared `/tmp`.
