import hmac
from collections import defaultdict, deque
from threading import Lock
from time import monotonic

from app.core.config import settings
from app.core.exceptions import Problem

_attempts = defaultdict(deque)
_lock = Lock()


def limit(ip: str):
    now = monotonic()
    with _lock:
        for key in list(_attempts):
            if _attempts[key][-1] <= now - 60:
                del _attempts[key]
        recent = _attempts[ip]
        while recent and recent[0] <= now - 60:
            recent.popleft()
        if len(recent) >= 20:
            raise Problem(429, "Try again later", "LOGIN_LIMIT")
        recent.append(now)


def digest(token: str) -> str:
    return hmac.digest(settings.secret_key.encode(), token.encode(), "sha256").hex()
