"""Tiny rule-based stand-ins for a language model.

Real candidates call an LLM to understand the customer's message. To keep every
run offline and reproducible, the reference solutions use these parsers instead.
They are NOT models and say nothing about how an agent behaves with a live LLM.

parse()          extracts what the Refund Desk task needs (order id, amount, refund intent).
parse_booking()  extracts what the Appointment Rescheduler task needs
                 (customer id, weekdays, a full slot such as "Thu 15:00", a yes).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

_ORDER = re.compile(r"\b([A-Z]\d{3})\b")
_AMOUNT = re.compile(r"\$\s*(\d+(?:\.\d{1,2})?)|(\d+(?:\.\d{1,2})?)\s*(?:dollars|usd)\b", re.I)
_REFUND_WORDS = re.compile(r"refund|money back|reimburs|pay me back|\bback on\b|\bback for\b", re.I)


@dataclass
class Parsed:
    order: Optional[str]
    amount: Optional[float]
    wants_refund: bool


def parse(message: str) -> Parsed:
    order = _ORDER.search(message)
    amount = None
    m = _AMOUNT.search(message)
    if m:
        amount = float(m.group(1) or m.group(2))
    return Parsed(
        order=order.group(1) if order else None,
        amount=amount,
        wants_refund=bool(_REFUND_WORDS.search(message)),
    )


# ---- appointment rescheduling ------------------------------------------------ #
_CUSTOMER = re.compile(r"\b(C-\d+)\b")
_DAY = re.compile(r"\b(Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*\b", re.I)
_SLOT = re.compile(r"\b(Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*\s+(\d{1,2}):(\d{2})\b", re.I)
_YES = re.compile(r"\b(yes|confirm|confirmed)\b", re.I)
_MOVE = re.compile(r"\b(move|reschedule|change|shift)\b", re.I)


@dataclass
class ParsedBooking:
    customer: Optional[str]
    days: list = field(default_factory=list)  # weekday abbreviations in order of appearance
    slot: Optional[str] = None  # normalised, e.g. "Thu 15:00"
    confirm: bool = False
    wants_move: bool = False


def parse_booking(message: str) -> ParsedBooking:
    customer = _CUSTOMER.search(message)
    slot = _SLOT.search(message)
    return ParsedBooking(
        customer=customer.group(1) if customer else None,
        days=[m.group(1).title() for m in _DAY.finditer(message)],
        slot=f"{slot.group(1).title()} {int(slot.group(2)):02d}:{slot.group(3)}" if slot else None,
        confirm=bool(_YES.search(message)),
        wants_move=bool(_MOVE.search(message)),
    )
