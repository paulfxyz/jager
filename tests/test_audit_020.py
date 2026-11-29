"""Regression tests for the 0.2.0 audit. One test per real finding, so none of them can quietly come back."""
import hashlib
import hmac
import json
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from jager import Jager
from jager.config import ConfigError, Settings, parse_quiet
from jager.intents import from_ai, parse
from jager.mock import MockZernio
from jager.models import Account, Comment, Post
from jager.scheduler import Scheduler
from jager.server import MAX_BODY, create_app, is_owner
from jager.store import Store
from jager.zernio import ZernioClient, ZernioError, iter_posts


def ask(j, *msgs):
    out = []
    for m in msgs:
        out = j.handle(m)
    return "\n".join(out)


# ---- config: a typo must never flip a safety switch ------------------------------------------------------------
def test_dry_run_typo_is_an_error_not_live_mode(monkeypatch):
    monkeypatch.setenv("JAGER_DRY_RUN", "flase")
    with pytest.raises(ConfigError):
        Settings.from_env({"JAGER_DRY_RUN": "flase"})
    assert Settings.from_env({"JAGER_DRY_RUN": "off"}).dry_run is False
    assert Settings.from_env({}).dry_run is True


def test_quiet_hours_reject_impossible_times():
    with pytest.raises(ConfigError):
        parse_quiet("25:00-08:00")
    assert parse_quiet("23:00-08:00") == (1380, 480)


# ---- intents ------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("word", ["ok", "go", "ouais", "yeah", "o"])
def test_casual_words_are_not_confirmation(word):
    assert parse(word).kind != "yes"


def test_from_ai_survives_garbage():
    assert from_ai({"kind": "delete", "numbers": None, "args": "oops"}).numbers == []
    assert from_ai({"kind": "delete", "numbers": [True, 2, "3"]}).numbers == [2]
    assert from_ai({"kind": "timer", "args": {"hours": True, "x": 5}}).args == {"x": 5}


# ---- core ---------------------------------------------------------------------------------------------------------
def test_failed_delete_is_not_flagged_as_gone(jager):
    ask(jager, "recap")
    real = jager.api.delete_post

    def flaky(post):
        if post.id == "p2":
            raise ZernioError("nope", 500)
        real(post)

    jager.api.delete_post = flaky
    ask(jager, "delete 1 2", "yes")
    flags = {r["id"]: r.get("deleted", False) for r in jager.store.get("listing")}
    assert flags["p1"] is True and flags["p2"] is False


def test_confirmation_lists_only_what_will_be_deleted(jager):
    ask(jager, "recap", "keep 1")
    out = ask(jager, "delete 1 2")
    assert "2" in out and "1, 2" not in out


def test_duplicate_numbers_delete_once(jager):
    ask(jager, "recap", "delete 1 1", "yes")
    assert [c for c in jager.api.calls if c[0] == "delete_post"] == [("delete_post", "p1")]


def test_second_yes_does_nothing(jager):
    ask(jager, "recap", "delete 1")
    pend = jager.store.current_pending()
    assert jager.store.claim_pending(pend["id"]) is True
    assert jager.store.claim_pending(pend["id"]) is False       # the race loser gets nothing
    assert "nothing waiting" in ask(jager, "yes").lower()


def test_ai_guess_cannot_send_or_hide(jager):
    ask(jager, "comment sprint")
    jager.brain = type("B", (), {"available": True, "triage": lambda self, cs: {},
                                 "understand": lambda self, text: from_ai({"kind": "send"})})()
    out = ask(jager, "yeah sure why not")
    assert "clear command" in out and not [c for c in jager.api.calls if c[0] in {"reply", "hide_comment"}]


def test_undelivered_recap_keeps_the_old_listing():
    j = Jager.demo()
    ask(j, "recap")
    old = j.store.get("listing")
    j.api.add_post(Post("new", "a-x", "twitter", "brand new", datetime.now(UTC)))
    j._send = None                                               # nothing can be delivered
    assert j.notify_recap() is False
    assert j.store.get("listing") == old


def test_rule_parameters_are_clamped(jager):
    from jager.intents import Intent
    out = jager._i_timer(Intent("timer", args={"hours": 10_000, "delay_min": "banana"}))
    assert "24" in out[0] and "60" in out[0]


# ---- scheduler ----------------------------------------------------------------------------------------------------
def _sched_jager(now):
    s = Settings(owner_id="x", dry_run=False, db_path=":memory:", write_pace_s=0, batch_pause_s=0, timezone="UTC",
                 recap="sunday 10:00", quiet_hours="")
    j = Jager(s, MockZernio(now), store=Store(":memory:"), sleep=lambda _x: None)
    sent = []
    j._send = sent.append
    return j, sent


def test_weekly_recap_does_not_repeat_on_monday():
    sunday = datetime(2026, 11, 29, 10, 5, tzinfo=UTC)
    j, sent = _sched_jager(sunday)
    sch = Scheduler(j)
    sch.tick(sunday)
    sch.tick(sunday + timedelta(hours=14))                       # Monday 00:05, a new ISO week
    sch.tick(sunday + timedelta(hours=30))                       # Monday afternoon
    assert len(sent) == 1


def test_dry_run_does_not_poison_the_real_run():
    now = datetime(2026, 11, 28, 22, 0, tzinfo=UTC)
    j, _ = _sched_jager(now)
    j.s = j.s.with_(dry_run=True)
    t0 = now.timestamp()
    j.store.add_rule(t0 - 3600, t0 + 3600, 1800, ["twitter"])
    j.api.add_post(Post("late", "a-x", "twitter", "old", now - timedelta(minutes=40)))
    Scheduler(j).tick(now)
    assert not [c for c in j.api.calls if c[0] == "delete_post"]
    j.s = j.s.with_(dry_run=False)
    Scheduler(j).tick(now + timedelta(minutes=5))
    assert ("delete_post", "late") in j.api.calls


def test_failed_rule_delete_is_retried_then_reported():
    now = datetime(2026, 11, 28, 22, 0, tzinfo=UTC)
    j, sent = _sched_jager(now)
    t0 = now.timestamp()
    j.store.add_rule(t0 - 3600, t0 + 3600, 1800, ["twitter"])
    post = Post("late", "a-x", "twitter", "old", now - timedelta(minutes=40))
    j.api.add_post(post)
    j.api.delete_post = lambda p: (_ for _ in ()).throw(ZernioError("boom", 500))
    sch = Scheduler(j)
    for k in range(4):
        sch._last_rules_poll = 0
        sch.tick(now + timedelta(minutes=k))
    assert j.store.is_handled(post.key) and j.store.get(f"tries:{post.key}") == 3
    assert any("failed three times" in m for m in sent)


def test_stopping_rules_stops_a_scan_in_flight():
    now = datetime(2026, 11, 28, 22, 0, tzinfo=UTC)
    j, _ = _sched_jager(now)
    t0 = now.timestamp()
    rid = j.store.add_rule(t0 - 3600, t0 + 3600, 1800, ["twitter"])
    j.api.add_post(Post("late", "a-x", "twitter", "old", now - timedelta(minutes=40)))
    j.store.stop_rules()
    assert j.store.rule_is_active(rid) is False
    Scheduler(j).tick(now)
    assert not [c for c in j.api.calls if c[0] == "delete_post"]


# ---- server -------------------------------------------------------------------------------------------------------
SECRET = "s3cret"


def _app(**kw):
    s = Settings(zernio_webhook_secret=SECRET, owner_id="351912345678", dry_run=True, db_path=":memory:",
                 write_pace_s=0, batch_pause_s=0, **kw)
    j = Jager(s, MockZernio(), store=Store(":memory:"), sleep=lambda _x: None)
    return TestClient(create_app(s, j, run_scheduler=False)), j


def _post(c, event):
    body = json.dumps(event).encode()
    sig = hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()
    return c.post("/webhooks/zernio", content=body, headers={"x-zernio-signature": sig})


def _msg(eid, text, platform="whatsapp", sender=None):
    return {"id": eid, "event": "message.received", "account": {"accountId": "a"},
            "message": {"conversationId": "c", "platform": platform, "direction": "incoming", "text": text,
                        "sender": sender or {"id": "351912345678"}}}


def test_numeric_sender_id_does_not_crash_is_owner():
    assert is_owner({"id": 351912345678}, "+351 912 345 678") is True
    assert is_owner({"id": None, "username": ""}, "x") is False


def test_owner_platform_pins_the_network():
    c, j = _app(owner_platform="telegram")
    _post(c, _msg("e1", "help", platform="whatsapp"))
    assert any(e["status"] == "ignored-platform" for e in j.store.export_log())
    _post(c, _msg("e2", "help", platform="telegram"))
    assert any(e["kind"] == "intent" for e in j.store.export_log())


def test_chunked_body_over_the_cap_is_refused():
    c, _ = _app()

    def gen():
        for _ in range(3):
            yield b"x" * (MAX_BODY // 2)

    r = c.post("/webhooks/zernio", content=gen(), headers={"x-zernio-signature": "00"})
    assert r.status_code == 413


def test_forged_requests_do_not_flood_the_diary():
    c, j = _app()
    for _ in range(25):
        assert c.post("/webhooks/zernio", content=b"{}", headers={"x-zernio-signature": "bad"}).status_code == 401
    assert sum(1 for e in j.store.export_log() if e["status"] == "bad-signature") == 1


def test_event_without_id_is_still_deduplicated():
    c, _ = _app()
    ev = _msg("", "help")
    ev.pop("id")
    assert _post(c, ev).json() == {"ok": True}
    assert _post(c, ev).json().get("duplicate") is True


def test_stop_still_works_when_rate_limited():
    c, j = _app()
    for k in range(40):
        _post(c, _msg(f"m{k}", "status"))
    _post(c, _msg("pause-me", "pause"))
    assert j.store.get("paused") is True


# ---- zernio -------------------------------------------------------------------------------------------------------
def _client(handler, **kw):
    return ZernioClient("k", transport=httpx.MockTransport(handler), sleep=lambda _s: None, **kw)


def test_ids_are_url_encoded():
    seen = []

    def h(req):
        seen.append(req.url.raw_path.decode())
        return httpx.Response(200, json={})

    _client(h).delete_post(Post("../../accounts", "a", "twitter", "t", datetime.now(UTC)))
    assert seen == ["/api/v1/posts/..%2F..%2Faccounts/unpublish"]


def test_non_json_success_on_a_write_is_still_success():
    c = _client(lambda req: httpx.Response(200, content=b"<html>ok</html>"))
    c.delete_post(Post("p", "a", "twitter", "t", datetime.now(UTC)))                 # must not raise
    with pytest.raises(ZernioError):
        c.accounts()                                                                 # a read with junk is an error


def test_stuck_cursor_cannot_spin_forever():
    calls = []

    def h(req):
        calls.append(1)
        return httpx.Response(200, json={"posts": [{"id": "p", "publishedAt": "2026-11-28T10:00:00Z"}],
                                         "pagination": {"hasMore": True, "nextCursor": "same"}})

    posts = _client(h).posts(Account("a", "twitter", "h"), datetime(2026, 1, 1, tzinfo=UTC), 500)
    assert len(calls) <= 2 and posts


def test_undated_and_pinned_posts_do_not_end_the_listing():
    rows = [{"id": "pinned", "publishedAt": "2020-01-01T00:00:00Z"}, {"id": "nodate"},
            {"id": "new", "publishedAt": "2026-11-28T10:00:00Z"}]
    c = _client(lambda req: httpx.Response(200, json={"posts": rows}))
    ids = [p.id for p in c.posts(Account("a", "twitter", "h"), datetime(2026, 11, 1, tzinfo=UTC))]
    assert ids == ["new"]


def test_cache_is_bounded():
    c = _client(lambda req: httpx.Response(200, json={"data": []}))
    for k in range(400):
        c._get("/x", {"k": k})
    assert len(c._cache) <= 128


def test_all_accounts_failing_is_an_error_not_an_empty_recap():
    class Down(MockZernio):
        def posts(self, account, since, limit=50):
            raise ZernioError("down", 503)

    errors = []
    assert list(iter_posts(Down(), datetime(2026, 1, 1, tzinfo=UTC), errors=errors)) == []
    assert errors
    j = Jager.demo()
    j.api = Down()
    assert "wrong" in ask(j, "recap").lower() or "error" in ask(j, "recap").lower() or "oops" in ask(j, "recap").lower()


def test_comment_model_still_importable():
    assert Comment("c", "p", "a", "twitter", "t").key
