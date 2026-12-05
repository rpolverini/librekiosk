import json
import os
from dataclasses import replace
from remote.security import MAX_PAIR_FAILURES, RateLimiter, Security, WindowLimiter


class Clock:
    t = 1000.0
    def __call__(self): return self.t


def make(settings, **kw):
    clock = Clock()
    return Security(replace(settings, **kw), clock=clock), clock


def test_pairing_is_single_use(settings):
    sec, _ = make(settings)
    p = sec.pairing
    token = sec.pair(p.code, p.pin)
    assert token and sec.valid(token)
    assert sec.pair(p.code, p.pin) is None          # same code cannot pair twice
    assert sec.pairing.code != p.code


def test_wrong_pin_or_code(settings):
    sec, _ = make(settings)
    p = sec.pairing
    assert sec.pair(p.code, "000000" if p.pin != "000000" else "000001") is None
    assert sec.pair("x" * 24, p.pin) is None


def test_pin_not_required(settings):
    sec, _ = make(settings, pin_required=False)
    assert sec.pair(sec.pairing.code, "")


def test_failures_rotate_code(settings):
    sec, _ = make(settings)
    old = sec.pairing
    for _ in range(MAX_PAIR_FAILURES):
        sec.pair(old.code, "bad")
    assert sec.pairing.code != old.code
    assert sec.pair(old.code, old.pin) is None       # attacker who kept guessing loses the code


def test_pairing_code_expires(settings):
    sec, clock = make(settings)
    p = sec.pairing
    clock.t += settings.pair_timeout + 1
    assert sec.pair(p.code, p.pin) is None


def test_session_timeout_zero_never_expires(settings):
    sec, clock = make(settings, session_timeout=0)
    token = sec.pair(sec.pairing.code, sec.pairing.pin)
    clock.t += 10 * 365 * 86400
    assert sec.valid(token) and Security(settings, clock=clock).valid(token)   # also survives a restart


def test_session_expires(settings):
    sec, clock = make(settings, session_timeout=100)
    token = sec.pair(sec.pairing.code, sec.pairing.pin)
    clock.t += 99
    assert sec.valid(token)
    clock.t += 2
    assert not sec.valid(token)


def test_revoke_and_garbage(settings):
    sec, _ = make(settings)
    token = sec.pair(sec.pairing.code, sec.pairing.pin)
    sec.revoke(token)
    assert not sec.valid(token)
    assert not sec.valid(None) and not sec.valid("") and not sec.valid(123)


def test_sessions_persist_hashed_and_private(settings):
    sec, clock = make(settings)
    token = sec.pair(sec.pairing.code, sec.pairing.pin)
    raw = sec.path.read_text()
    assert token not in raw and os.stat(sec.path).st_mode & 0o777 == 0o600
    again = Security(settings, clock=clock)
    assert again.valid(token)
    clock.t += settings.session_timeout + 1
    assert not Security(settings, clock=clock).valid(token)


def test_corrupt_state_file_is_ignored(settings):
    os.makedirs(settings.state_dir)
    open(os.path.join(settings.state_dir, "sessions.json"), "w").write("{nope")
    assert Security(settings).sessions == {}


def test_rate_limiters():
    t = [0.0]
    b = RateLimiter(rate=1, burst=2, clock=lambda: t[0])
    assert b.allow() and b.allow() and not b.allow()
    t[0] += 1.1
    assert b.allow()
    w = WindowLimiter(2, 60, clock=lambda: t[0])
    assert w.allow("a") and w.allow("a") and not w.allow("a") and w.allow("b")
    t[0] += 61
    assert w.allow("a")
