# Audit report: v0.1.0 to v0.2.0

Jager deletes things from your public life, so before 0.2.0 we asked three frontier models to attack it.

## Method

1. The source (`src/jager`, `pyproject.toml`, `Dockerfile`, `docker-compose.yml`, `.env.example`, `docs/SAFETY.md` and the safety tests, about 3,200 numbered lines) was sent to three models through OpenRouter: Claude Fable 5.2, GPT-6.2 Astra and Gemini 4 Neon.
2. Each was told to be adversarial, cite file and line numbers, and return strict JSON (severity, category, file, lines, problem, fix). Large requests were split into halves so none of them timed out. One chunk of Claude's answer (the middle of the source) was cut off at the token limit and discarded; the other two models covered the same code.
3. 67 raw findings came back. They collapse to about 40 distinct issues because the models often found the same thing independently. The raw output is in [`docs/audit/findings.json`](audit/findings.json).
4. A human (well, the maintainer's agent) read the code behind every finding before changing anything. Some findings were wrong or overstated; those are listed below with reasons. Every fix has a regression test in [`tests/test_audit_020.py`](../tests/test_audit_020.py).

The audit cost about four dollars of API credit. That is the cheapest security review you will get this year.

## Fixed

| Area | Finding (found by) | Fix |
|---|---|---|
| Config | `JAGER_DRY_RUN` fails open: any unknown value goes live (all three) | Strict parser; unknown spelling is a startup error |
| Intents | "ok", "go", "yeah" parsed as destructive confirmation (GPT) | Removed from the YES set |
| Store | YES not claimed atomically; double YES or YES racing cancel (Claude, GPT) | `claim_pending` is a single conditional UPDATE; `close_pending` only touches open rows |
| Core | AI-classified intents can send or hide with no explicit command (Claude, GPT) | AI-sourced send, edit and hide are refused; the owner must say it |
| Core | One failed delete marks every item in the batch as deleted (Gemini, Claude, GPT) | Only successful ids are flagged |
| Core | Confirmation lists numbers that will not be deleted; `delete 3 3` (Claude, Gemini) | Numbers come from the resolved posts and are de-duplicated |
| Core | Recap replaces the numbered list even when it was never delivered (Claude, GPT) | The list is saved only after a successful send |
| Core | AI-supplied rule parameters unvalidated (Claude) | Clamped to 1-24 hours and 1-1440 minutes |
| Core | Swallowed API errors look like "nothing to do" (Claude, GPT) | Failures are logged; all accounts failing raises an error |
| Scheduler | Weekly reminder fires again on Monday (Claude, Gemini, GPT) | Keyed on the due date instead of the ISO week |
| Scheduler | Stopping a rule does not stop an in-flight scan (GPT) | Rule re-checked before every delete |
| Scheduler | Dry run and failed deletes are marked handled forever (Claude, GPT, Gemini) | Dry-run state is separate; failures retry three times, then notify |
| Scheduler | `accounts()` called per rule and unguarded (Gemini) | Once per poll, with error handling |
| Server | Body cap applied after buffering; chunked upload DoS (Gemini, GPT, Claude) | Streaming read with early abort |
| Server | Forged signatures flood the log (Gemini, GPT, Claude) | One diary line a minute with a skipped counter |
| Server | Dedupe falls back to an unsigned header and vanishes without an id (Gemini, GPT, Claude) | Falls back to a hash of the signed body |
| Server | `is_owner` crashes on numeric ids and matches across networks (Gemini, Claude, GPT) | `str()` first; new `JAGER_OWNER_PLATFORM` pin |
| Server | Rate limit drops "stop" and "no" (GPT) | Control words bypass the limiter |
| Server | Proactive channel lost after restart (Claude, Gemini) | Re-bound at startup |
| Server | Concurrent background handlers (Gemini) | Messages are processed one at a time |
| Zernio | Client cache and pacing not thread-safe (Gemini) | Lock around shared state |
| Zernio | IDs interpolated into URL paths (Claude, Gemini) | `quote(..., safe="")` |
| Zernio | Unbounded cache growth (Gemini, GPT, Claude) | Capped at 128 entries with expiry sweep |
| Zernio | `r.json()` on a 2xx can raise a non-Zernio exception (Gemini, Claude) | Writes treat it as success; reads raise `ZernioError` |
| Zernio | Pagination can spin forever; undated or pinned posts end the listing (Gemini, GPT, Claude) | Page ceiling, seen-cursor guard, undated rows skipped, tail-based stop |
| Zernio | `iter_posts` swallows failures and its documented `errors` list does not exist (Claude, GPT) | Real `errors` parameter, used by the recap |
| Zernio | Needless backoff after the last network failure (Gemini, Claude) | Sleep only between attempts |
| Store | `chmod 0600` after WAL files exist (Claude, GPT) | File created 0600 before SQLite opens it |
| Compose | Bind-mounted `./data` unwritable by the container user (Claude, GPT) | Runs as your uid; documented in INSTALL and TROUBLESHOOTING |
| Brain | Link stripping misses `www.` and bare domains (Gemini) | Broader pattern |
| Config | Quiet hours accept 25:99; `PORT=abc` crashes (Gemini) | Validated with a clear message |
| Tests | Test depended on the wall clock (found while fixing) | `active_rules(now)` shares the scheduler's clock |

## Declined or only mitigated

| Finding | Decision and why |
|---|---|
| Global lock held across network calls (Claude) | Declined. Jager serves one owner; serialising everything is the safety feature, not a bug. Documented in ARCHITECTURE. |
| Webhook acknowledged before durable acceptance (GPT) | Declined. Zernio demands a 2xx within five seconds, and we prefer at-most-once for destructive commands. If the process dies mid-command you simply ask again. |
| Restart after a public reply can publish it twice (GPT) | Declined. The reply is marked handled right after the API call; the window is milliseconds and the write carries an idempotency key. |
| Usernames are mutable, so the owner check can be spoofed (Claude) | Mitigated, not removed. Prefer numeric ids and set `JAGER_OWNER_PLATFORM`; both are now documented in SAFETY. |
| Replay after the 7-day dedupe purge (Gemini, Claude) | Mitigated. Zernio signatures carry no timestamp, so there is nothing to compare; documented in the threat model. |
| An empty redirect response counts as a successful delete (GPT) | Declined. Zernio returns an empty body for success, and we cannot distinguish a proxy page without guessing at response shapes we have not seen. |
| Safety test for auto-delete never runs the scheduler (Claude) | Half right. That one test only covers creating and stopping a rule; deletion is exercised in `test_scheduler_brain_i18n.py`. Four new scheduler tests (Monday repeat, dry-run isolation, retry then notify, stop mid-scan) close the gap, and SAFETY.md now links them. |

## Honest caveats

- The models only saw the code, not a live Zernio account. Response shapes remain partly inferred from the public documentation, and the parser stays deliberately tolerant.
- Three models agreeing is evidence, not proof. If you find something they missed, [open a security advisory](https://github.com/paulfxyz/jager/security/advisories/new).
