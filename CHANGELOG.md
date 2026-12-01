# Changelog

Format: [Keep a Changelog](https://keepachangelog.com), versioning: [SemVer](https://semver.org).

## [0.2.2] - 2026-12-01 ("Clean timeline")

### Site
- New tagline everywhere: "Clean up your late-night posts from WhatsApp or Telegram". The drunk-mode toggle, its code and the related jokes are gone.
- The 13 changed strings were re-translated into all 29 other languages (OpenRouter, checked against the English HTML structure), and the per-language social images use the new tagline. `i18n/site-strings.json` is updated.

### Docs
- README: new hero image (`docs/img/hero.png`), a "Why Jager exists" section, a cheat sheet of chat commands, the supported-networks summary and an FAQ.
- A few extra teaching comments in `zernio.py`, `intents.py` and `store.py`.

## [0.2.1] - 2026-11-29 ("Lingua franca")

### Site
- The website now speaks all 31 languages in the selector, each on its own clean slug (`/de/`, `/ja/setup/`, ...), with right-to-left layout for Arabic, Urdu, Persian and Hebrew, a social image per language, and hreflang for every page. Translations were drafted with OpenRouter models from a proofread English and French source. The strings and their translations live in `i18n/site-strings.json`; corrections are welcome as pull requests.
- English and French copy proofread and tightened; the hero is calmer (no blurred subline).

## [0.2.0] - 2026-11-29 ("Hangover")

Audited by three frontier models (Claude Fable 5.2, GPT-6.2 Astra, Gemini 4 Neon) through OpenRouter, then triaged by hand. Full report: [docs/AUDIT.md](docs/AUDIT.md). 114 tests, up from 82.

### Security
- `JAGER_DRY_RUN` is now strict: a typo such as `flase` is a startup error instead of silently going live.
- "ok", "go", "yeah" and friends no longer count as confirmation. Say yes.
- Confirmations are claimed atomically: a double YES, or a YES racing a cancel or expiry, cannot run twice.
- An AI guess can no longer send, edit or hide a public comment. Only the owner's own clear command does.
- Webhook body cap is enforced while streaming (chunked uploads cannot exhaust memory); forged-signature floods write one diary line a minute; events without an id are deduplicated by body hash (the unsigned header fallback is gone).
- Owner matching survives numeric ids, and `JAGER_OWNER_PLATFORM` can pin the owner to one network.
- Safety words (no, stop, pause) bypass the rate limit.
- SQLite files are created 0600 before the first write, so WAL sidecars are never wider.
- IDs are URL-encoded before they enter an API path.

### Fixed
- A failed delete is no longer flagged as deleted in the list; the confirmation lists only what will really be deleted; `delete 3 3` deletes once.
- The weekly reminder no longer fires again on Monday morning.
- A rehearsal (dry run) or a failed attempt no longer marks a post "handled" forever; failures retry three times, then tell you.
- "Stop the rules" stops a scan already in flight.
- An undelivered weekly recap (quiet hours) no longer replaces the numbered list you are looking at.
- Pinned old posts and undated posts no longer end a listing early; a stuck pagination cursor cannot spin forever.
- Every account failing is now an error, not a cheerful "nothing to clean".
- After a restart the scheduler still knows where to reach you.
- Messages are processed one at a time, in order.
- Quiet hours reject impossible times; AI-supplied rule parameters are clamped; `from_ai` survives garbage.
- A test that quietly read the wall clock no longer breaks the day after.

### Changed
- Zernio client: thread-safe, bounded cache, no pointless sleep after the last retry, tolerant of non-JSON success bodies.
- Docker Compose runs as your user id so `./data` is writable on a fresh Linux install.

## [0.1.0] - 2026-11-27 ("Hirsch")

First public release. Launching on Product Hunt on Wednesday 2 December 2026, 10:00 GMT.

### Added
- Chat commands in English and French: recap, delete, keep, timers, comment sprints, cleanup sprint, status, pause.
- Weekly reminder with quiet hours and restart-safe delivery.
- Zernio client with retries, idempotency keys, caching and pacing.
- Honest capability matrix for 12 networks, generated into the docs and tested against them.
- Optional OpenRouter brain with model fallbacks, spend cap and an injection-hardened prompt.
- Signed-webhook server with dedupe, owner check, size cap and rate limit.
- SQLite store with an append-only action log.
- `jager demo` (offline), `jager doctor`, `jager capabilities`, `jager webhook-setup`, `jager export-log`.
- Hardened Docker image and compose file.
- Website (EN and FR) in `site/`, and Markdown build prompts in `prompts/`.
- Easter eggs. We are not saying how many.
