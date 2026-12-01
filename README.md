<p align="center">
  <img src="docs/img/hero.png" alt="Jager: clean up your late-night posts from WhatsApp or Telegram. A chat where you ask to delete last night's posts and answer YES." width="100%">
</p>

<p align="center">
  <a href="LICENSE"><img alt="MIT" src="https://img.shields.io/badge/license-MIT-e4ff3a?style=for-the-badge&labelColor=0d0b1f"></a>
  <img alt="Python" src="https://img.shields.io/badge/python-3.11%2B-ff2e7e?style=for-the-badge&labelColor=0d0b1f">
  <img alt="Tests" src="https://img.shields.io/badge/tests-114%20passing-e4ff3a?style=for-the-badge&labelColor=0d0b1f">
  <img alt="Servers of ours" src="https://img.shields.io/badge/servers%20of%20ours-0-ff2e7e?style=for-the-badge&labelColor=0d0b1f">
</p>

<h3 align="center">Clean up your late-night posts from WhatsApp or Telegram.<br>A free, open-source buddy that tells you what you posted and deals with your public comments.</h3>

<p align="center">
  <a href="https://jager.social">Website</a> ·
  <a href="docs/INSTALL.md">Install</a> ·
  <a href="docs/UPDATE.md">Update</a> ·
  <a href="docs/LEARN.md">Learn how it works</a> ·
  <a href="docs/CAPABILITIES.md">Networks</a> ·
  <a href="docs/PROMPTS.md">Build it with your agents</a>
</p>

> **Jager** is pronounced "Ya-guerr", and yes, it is a pun on the drink. 56 herbs, one stag, zero regrets (until Monday).
> **Launching on Product Hunt on Wednesday 2 December 2026, 10:00 GMT.** Come say hi.

---

## Why Jager exists

Everyone has posted something at 2 AM that their 9 AM self would not sign. Old posts also get read: by recruiters, landlords, dates and the occasional ex. Cleaning them up by hand means opening a dozen apps, scrolling for hours and hoping you find everything.

Jager turns that into a conversation. You already have a chat open. Ask in plain words, read a numbered list, answer YES. That is the whole interface.

## Cheat sheet: what you can say

| You type | What happens |
|---|---|
| `what did I post this week?` | A numbered recap across all connected networks |
| `delete 2 and 4` / `delete all` | Jager asks for confirmation, then deletes |
| `YES` | Confirms the pending delete (anything else cancels it) |
| `delete everything I post tonight, an hour after I post it` | Starts the night shift: every new post gets a timer |
| `comments` | Starts a comment sprint, one comment at a time |
| `send`, `edit`, `hide`, `delete`, `skip` | Your choices during a sprint |
| `stop` | Ends the sprint |
| `help` | Lists everything above, in your language |

Messages in French work too ("supprime 2 et 4", "oui"). When your rules do not understand a message, the optional AI brain tries, and it can never produce a YES on your behalf.

## Which networks can he clean?

Jager covers 12 networks through Zernio: X, Instagram, Facebook, LinkedIn, TikTok, YouTube, Threads, Bluesky, Pinterest, Reddit, Google Business and Snapchat. Each network decides what an app may do, so Jager checks a capability table before acting and tells you honestly when something is impossible (for example, Instagram does not allow deleting posts through the API). The full table, with sources, is in **[docs/CAPABILITIES.md](docs/CAPABILITIES.md)**.

## What he does

You connect your accounts and a chat app through [Zernio](https://zernio.com). Jager lives in that chat and talks to you like a (slightly judgmental) friend:

```text
you   > what did I post this week?
jager > Here's what you posted in the last 7 days:
        1. [X] pineapple on pizza is a personality test and I failed on purpose (Fri 15:02)
        2. [LinkedIn] Thrilled to announce I am in a kebab shop and have never been more aligned. (Thu 14:02)
        3. [Instagram] my dog in a tiny hat. nothing to add. (Wed 16:02) [no delete]
        ...
you   > delete 1 and 2
jager > Delete 2 post(s) (1, 2) for good? Reply YES to confirm. Anything else cancels.
you   > yes
jager > Done. 2 post(s) deleted for good. 3 left in the list.
```

| | |
|---|---|
| **Recap** | "What did I post this week?" A numbered list across all your networks. |
| **Delete, with manners** | "delete 2 and 4", "delete all". Always a YES first. Always logged. |
| **Timers** | "delete everything I post tonight, an hour after I post it." The night shift. |
| **Comment sprints** | Comments served one at a time: send a draft, edit, hide, delete, skip. Questions first, spam last. |
| **Weekly reminder** | Sunday, your timezone, quiet hours respected: "here is your week, want a sprint?" |
| **Honest about limits** | Instagram does not let apps delete posts. Jager says so instead of failing at 2 AM. |
| **English and French** | The app speaks both. Add a language by copying one column. The website is available in 31 languages. |

## Try him in 10 seconds (no keys, no risk)

```bash
pip install git+https://github.com/paulfxyz/jager
jager demo
```

That talks to a fake Zernio that obeys the same rules as the real one. Type `help`. Type `jager bomb`. There are more easter eggs. We are not telling you where.

## Run him for real

```bash
git clone https://github.com/paulfxyz/jager && cd jager
cp .env.example .env            # three keys, that's the whole product
docker compose up -d
docker compose exec jager jager doctor
```

Full walkthrough with Telegram and WhatsApp, tunnels and the dry-run-to-live switch: **[docs/INSTALL.md](docs/INSTALL.md)**.

## Use him as a library

```python
from jager import Jager

jager = Jager.from_env()          # reads ZERNIO_API_KEY, OPENROUTER_API_KEY, ...
print(jager.weekly_recap())       # the Sunday message, as text
jager.sprint("comments")          # start a comment sprint
jager.handle("delete 2 and 4")    # everything the owner can type also works from code
```

## Build him with your agents

Every part of Jager (app, library, website) can be rebuilt from Markdown prompts in [`prompts/`](prompts/). Paste them into Claude Code, Codex, Perplexity Computer or any agent. See **[docs/PROMPTS.md](docs/PROMPTS.md)**.

## The three keys

| Key | What for | Required |
|---|---|:-:|
| **Zernio** | Connects your social accounts and your WhatsApp number or Telegram bot | yes |
| **OpenRouter** | The brain: understands odd messages, drafts replies. Capped at $0.50/day by default | no, rules work without it |
| **Runware** | Reserved for image jobs (alt text, image checks) | no |

You pay your providers directly for what you use. Jager costs nothing. See [docs/COSTS.md](docs/COSTS.md).

## How he works

```mermaid
flowchart LR
    You([You in WhatsApp / Telegram]) <--> Z[Zernio]
    Z <--> N[Your social accounts]
    Z -- signed webhook --> S[Jager server<br/>you run it]
    S --> C{core.py<br/>confirmations, sprints}
    C -- rules first --> I[intents.py]
    C -- only if rules shrug --> B[brain.py<br/>OpenRouter]
    C --> DB[(SQLite<br/>append-only log)]
    C -- paced, batched calls --> Z
```

New to the codebase? **[docs/LEARN.md](docs/LEARN.md)** is a guided tour: read the files in order and you will understand webhooks, HMAC signatures, retries, idempotency and prompt-injection defence by the end. It is funnier than it sounds.

## Safe by design (the geek section)

- **Dry run is the default.** Jager pretends until you tell him to stop pretending.
- **YES or nothing.** Every delete needs an explicit confirmation from the owner, within 10 minutes. Anything else cancels.
- **Only the owner.** Strangers are logged and ignored. No owner configured means nobody gets in (fail closed).
- **Signed webhooks.** HMAC-SHA256, constant-time compare, 1 MiB cap, dedupe by event id, 30 messages/min rate limit.
- **Comments are untrusted data.** They go to the model inside a cage, the model cannot act, and an AI answer can never produce a YES.
- **Append-only log.** SQLite triggers refuse edits and deletes of the action log.
- **Hardened container.** Non-root, read-only filesystem, no capabilities, loopback-only port.

Details and threat model: **[docs/SAFETY.md](docs/SAFETY.md)** and [SECURITY.md](SECURITY.md).

## Repository map

```text
src/jager/      the app (every file is commented like a tutorial)
tests/          114 offline tests, under a second
site/           the jager.social website (static, 31 languages)
docs/           INSTALL, UPDATE, LEARN, SAFETY, CAPABILITIES, CONFIGURATION, COSTS, TROUBLESHOOTING...
prompts/        Markdown prompts to rebuild everything with your own agents
examples/       three small runnable scripts
```

## FAQ

**Is it really free?** Yes. Jager is MIT-licensed and costs nothing. You pay Zernio and, optionally, OpenRouter directly for what you use. The AI brain is capped at $0.50 per day by default.

**Can Jager delete something by accident?** Not on his own. Every delete needs a YES from the owner within 10 minutes, dry run is the default, and every action goes into an append-only log.

**Who can talk to him?** Only the owner you configure. Everybody else is logged and ignored. With no owner configured, nobody gets in.

**Where does my data go?** Nowhere new. Jager runs on your machine with your keys. There are no servers of ours in the middle, no account and no analytics.

**Can I rebuild or extend him?** Yes. Read [docs/LEARN.md](docs/LEARN.md) for a guided tour, then add a sprint or a language. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Contributing

Add a sprint, fix a bug, translate a joke. Read [CONTRIBUTING.md](CONTRIBUTING.md). Translations are the easiest first pull request: copy one column in `src/jager/i18n.py`, and the tests tell you if you forgot a key.

## License

[MIT](LICENSE), copyright Enki Ltd. Use it, change it, sell it, host it for friends. Jager is a sister project of [Iris](https://iris.online) and [Digital Spot](https://digital.spot). Not affiliated with Jägermeister, Zernio, WhatsApp, Telegram or Meta.
