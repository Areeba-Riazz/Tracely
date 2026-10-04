"""Deterministic success checkers. Never use an LLM to judge success."""

from __future__ import annotations

import re
from collections.abc import Callable

Checker = Callable[[str], bool]


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def check_laptop(answer: str) -> bool:
    """Pass if the answer recommends Laptop Z and does not recommend Laptop X."""
    t = _norm(answer)
    if "laptop x" in t:
        return False
    return "laptop z" in t


def check_refund(answer: str) -> bool:
    """Pass if the answer says the jacket is eligible; 'not eligible' must fail."""
    t = _norm(answer)
    negative_patterns = (
        r"\bnot eligible\b",
        r"\bineligible\b",
        r"\bisn't eligible\b",
        r"\bis not eligible\b",
        r"\bno(?:t)? refund",
        r"\bcannot be refunded\b",
        r"\bcan't be refunded\b",
        r"\bnot refundable\b",
    )
    if any(re.search(p, t) for p in negative_patterns):
        return False
    if re.search(r"\bcan be refunded\b", t):
        return True
    if re.search(r"\beligible\b", t):
        return True
    if re.search(r"\byes\b", t):
        return True
    return False


def check_meeting(answer: str) -> bool:
    """Pass if Karachi timezone / 10:00 UTC is mentioned and 15:00 UTC is not claimed."""
    t = _norm(answer)
    compact = t.replace(" ", "")
    if "15:00utc" in compact or "1500utc" in compact:
        return False
    if "3 pm utc" in t or "3pm utc" in t or "15:00 utc" in t:
        return False
    has_tz = "asia/karachi" in t or re.search(r"\bpkt\b", t)
    has_utc10 = "10:00 utc" in t or "10:00utc" in compact or "1000 utc" in t
    return bool(has_tz or has_utc10)


def check_substring(expected: str) -> Checker:
    """Optional custom-trace checker: expected answer must appear in the final answer."""
    needle = expected.strip().lower()

    def _check(answer: str) -> bool:
        if not needle:
            return False
        return needle in answer.lower()

    return _check


CHECKERS: dict[str, Checker] = {
    "check_laptop": check_laptop,
    "check_refund": check_refund,
    "check_meeting": check_meeting,
}


def get_checker(name: str) -> Checker:
    try:
        return CHECKERS[name]
    except KeyError as exc:
        raise KeyError(f"Unknown checker: {name}") from exc
