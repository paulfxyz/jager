"""The scheduler: Jager's alarm clock and night watchman.

Two jobs, both tiny:

1. **Weekly reminder.** At the configured day and time (default Sunday 10:00,
   in YOUR timezone) Jager sends the recap and offers a sprint.
2. **Auto-delete rules.** While a rule is active ("delete what I post tonight,
   an hour after"), look for posts whose timer has run out and delete them.

Why a plain thread and not APScheduler? Two jobs do not need a framework.
Fewer dependencies means fewer things to update, audit and break.

Stability notes
---------------
* ``tick()`` is a pure-ish function of "now": the thread just calls it every
  few seconds. Tests call it directly with a fake clock. No sleeping in tests.
* The weekly reminder is remembered by its due date in the database
  (``last_recap_due``). A restart cannot double-send it, and a restart at
  10:05 still sends it (catch-up), unless it is quiet hours, in which case it
  waits until the quiet window ends.
* A rule tick that crashes is logged and retried next time. The thread itself
  never dies: a watchman who quits on the first noise is not a watchman.
* Efficiency: we only poll the networks while a rule is active AND something
  can actually be due. On X every read costs money, so we do not idle-poll.
"""

from __future__ import annotations

import threading
from datetime import UTC, datetime, timedelta

from . import capabilities as cap
from .config import parse_recap
from .core import Jager
from .zernio import ZernioError


class Scheduler:
    def __init__(self, jager: Jager, tick_s: float = 20.0):
        self.j, self.tick_s = jager, tick_s
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_rules_poll = 0.0

    # ---------------------------------------------------------------- thread
    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="jager-scheduler", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)

    def _run(self) -> None:
        while not self._stop.wait(self.tick_s):          # wait() doubles as an interruptible sleep
            try:
                self.tick()
            except Exception as exc:                      # never let the watchman die
                self.j.store.log("scheduler", "error", error=type(exc).__name__)

    # ------------------------------------------------------------------ tick
    def tick(self, now: datetime | None = None) -> None:
        now = now or datetime.now(UTC)
        self._weekly(now)
        self._rules(now)
        if int(now.timestamp()) % 3600 < self.tick_s:     # about once an hour: tidy old dedupe rows
            self.j.store.purge()

    def _weekly(self, now: datetime) -> None:
        wd, hh, mm = parse_recap(self.j.s.recap)
        local = now.astimezone(self.j.s.tz)
        due = local.replace(hour=hh, minute=mm, second=0, microsecond=0)
        due = due - timedelta(days=(local.weekday() - wd) % 7)    # the most recent scheduled moment, this week or last
        # Keyed on the DUE DATE, not the ISO week. (Audit 0.2.0: a Sunday reminder checked on Monday morning
        # belongs to the previous ISO week, so the old key fired it a second time every Monday.)
        slot = due.date().isoformat()
        if local < due or self.j.store.get("last_recap_due") == slot:
            return
        # Past the scheduled moment and not yet sent for this slot.
        if self.j.notify_available() and self.j.notify_recap():
            self.j.store.set("last_recap_due", slot)
            self.j.store.log("weekly", "sent", due=slot)

    def _rules(self, now: datetime) -> None:
        rules = self.j.store.active_rules(now.timestamp())
        if not rules or now.timestamp() - self._last_rules_poll < self.j.s.rule_poll_s:
            return
        self._last_rules_poll = now.timestamp()
        deleted = 0
        try:
            accounts = self.j.api.accounts()                # once per poll, not once per rule (audit 0.2.0)
        except ZernioError:
            return
        for rule in rules:
            if now.timestamp() < rule["starts"] + rule["delay_s"]:
                continue                                    # nothing can be due yet: do not spend API calls
            since = datetime.fromtimestamp(rule["starts"], UTC)
            for acc in accounts:
                if acc.platform not in rule["platforms"] or not cap.can(acc.platform, "delete_post"):
                    continue
                try:
                    posts = self.j.api.posts(acc, since, 50)
                except ZernioError:
                    continue
                for p in posts:
                    t = p.created.timestamp()
                    due = t + rule["delay_s"] <= now.timestamp()
                    if not (rule["starts"] <= t <= rule["ends"] and due):
                        continue
                    if self.j.store.is_handled(p.key) or self.j.store.is_protected(p.key):
                        continue
                    if not self.j.store.rule_is_active(rule["id"]):
                        break                               # "stop the rules" means NOW, even mid-scan (audit 0.2.0)
                    deleted += self._delete_by_rule(p, rule["id"])
        if deleted:
            self.j.notify(self.j.t("rule_ran", n=deleted))

    MAX_TRIES = 3                                       # a post the network refuses is retried, then given up on

    def _delete_by_rule(self, p, rule_id: int) -> int:
        """The user created this rule with a clear scope and expiry, so no per-post YES is needed."""
        st = self.j.store
        if self.j.s.dry_run:
            # Dry-run results live in their own namespace: rehearsing must never stop the real thing later.
            if st.get(f"dry:{p.key}"):
                return 0
            st.set(f"dry:{p.key}", True)
            st.log("delete_post", "dry-run", post=p.key, rule=rule_id)
            return 1
        try:
            self.j.api.delete_post(p)
            st.mark_handled(p.key)
            st.log("delete_post", "ok", post=p.key, rule=rule_id)
            self.j._sleep(self.j.s.write_pace_s)            # polite guest, same as the manual path
            return 1
        except ZernioError as exc:
            tries = int(st.get(f"tries:{p.key}", 0)) + 1
            st.set(f"tries:{p.key}", tries)
            st.log("delete_post", "failed", post=p.key, rule=rule_id, status=exc.status, attempt=tries)
            if tries >= self.MAX_TRIES:
                st.mark_handled(p.key)                      # stop hammering, but TELL the owner (audit 0.2.0)
                self.j.notify(self.j.t("rule_gave_up", why=str(exc)[:120]), urgent=True)
            return 0
