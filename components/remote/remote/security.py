"""Pairing, sessions and rate limiting. No state leaves this module except hashed session tokens on disk."""
from __future__ import annotations
import hashlib
import json
import math
import os
import secrets
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from pathlib import Path

MAX_PAIR_FAILURES = 5   # wrong attempts before the current QR code/PIN is thrown away


@dataclass
class Pairing:
    code: str
    pin: str
    expires: float


class RateLimiter:
    """Token bucket per key: `rate` events/s, bursts up to `burst`."""
    def __init__(self, rate: float, burst: int, clock=time.monotonic):
        self.rate, self.burst, self.clock = rate, burst, clock
        self.state: dict = {}

    def allow(self, key="") -> bool:
        now = self.clock()
        tokens, last = self.state.get(key, (self.burst, now))
        tokens = min(self.burst, tokens + (now - last) * self.rate)
        ok = tokens >= 1
        self.state[key] = (tokens - 1 if ok else tokens, now)
        return ok


class WindowLimiter:
    """At most `n` events per `window` seconds per key (pairing attempts per client IP)."""
    def __init__(self, n: int, window: float, clock=time.monotonic):
        self.n, self.window, self.clock = n, window, clock
        self.hits = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now, q = self.clock(), self.hits[key]
        while q and now - q[0] > self.window:
            q.popleft()
        if len(q) >= self.n:
            return False
        q.append(now)
        return True


def _h(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class Security:
    def __init__(self, settings, clock=time.time):
        self.s, self.clock = settings, clock
        self.sessions: dict[str, float] = {}   # sha256(token) -> expiry
        self.failures = 0
        self.path = Path(settings.state_dir) / "sessions.json"
        self._load()
        self.pairing = self._new_pairing()

    def _new_pairing(self) -> Pairing:
        self.failures = 0
        return Pairing(secrets.token_urlsafe(18), f"{secrets.randbelow(1_000_000):06d}",
                       self.clock() + self.s.pair_timeout)

    def ensure_pairing(self) -> Pairing:
        if self.clock() > self.pairing.expires:
            self.pairing = self._new_pairing()
        return self.pairing

    def pair(self, code: str, pin: str = "") -> str | None:
        """Single use: any attempt that succeeds rotates the code; repeated failures rotate it too."""
        p = self.ensure_pairing()
        ok = secrets.compare_digest(code.encode(), p.code.encode())
        if self.s.pin_required:
            ok = secrets.compare_digest(pin.encode(), p.pin.encode()) and ok
        if not ok:
            self.failures += 1
            if self.failures >= MAX_PAIR_FAILURES:
                self.pairing = self._new_pairing()
            return None
        token = secrets.token_urlsafe(32)
        self.sessions[_h(token)] = (self.clock() + self.s.session_timeout) if self.s.session_timeout else math.inf   # 0 = never expires
        self.pairing = self._new_pairing()
        self._save()
        return token

    def valid(self, token) -> bool:
        if not isinstance(token, str) or not token:
            return False
        exp = self.sessions.get(_h(token))
        if exp is None:
            return False
        if self.clock() > exp:
            self.sessions.pop(_h(token), None)
            self._save()
            return False
        return True

    def has_sessions(self) -> bool:
        now = self.clock()
        return any(exp > now for exp in self.sessions.values())

    def revoke(self, token) -> None:
        if isinstance(token, str) and self.sessions.pop(_h(token), None) is not None:
            self._save()

    def _load(self):
        try:
            data = json.loads(self.path.read_text())
            now = self.clock()
            self.sessions = {k: v for k, v in data.items() if isinstance(v, (int, float)) and v > now}
        except (OSError, ValueError, AttributeError):
            self.sessions = {}

    def _save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f:
                json.dump(self.sessions, f)
            os.replace(tmp, self.path)
        except OSError:
            pass  # shortcut: sessions then only live in memory; phones re-pair after a restart
