"""Simple tools with no I/O: the time, dice, coins, picking, arithmetic.

Module-level state: the default time zone (``configure``).
"""

from __future__ import annotations

import ast
import operator
import secrets
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

__all__ = [
    "calculate",
    "configure",
    "current_time",
    "flip_coin",
    "pick_one",
    "reset",
    "roll_dice",
]

_timezone = "UTC"
_MAX_DICE, _MAX_SIDES, _MAX_POWER, _MAX_CHARS = 20, 1000, 100, 200
_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def configure(timezone: str) -> None:
    global _timezone
    _timezone = timezone


def reset() -> None:
    configure("UTC")


def current_time(timezone: str | None = None) -> str:
    """The current date, time and weekday. timezone: an IANA name like "Europe/London"."""
    name = timezone or _timezone
    try:
        zone = ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return f"Unknown time zone {name!r}. Use a name like 'Europe/London'."
    return datetime.now(zone).strftime(f"%A %d %B %Y, %H:%M ({name})")


def roll_dice(sides: int = 6, count: int = 1) -> str:
    """Roll dice. sides: faces per die. count: how many dice."""
    if not 2 <= sides <= _MAX_SIDES or not 1 <= count <= _MAX_DICE:
        return f"Use 2 to {_MAX_SIDES} sides and 1 to {_MAX_DICE} dice."
    rolls = [secrets.randbelow(sides) + 1 for _ in range(count)]
    return f"{', '.join(map(str, rolls))} (total {sum(rolls)})" if count > 1 else str(rolls[0])


def flip_coin() -> str:
    """Flip a coin."""
    return secrets.choice(["heads", "tails"])


def pick_one(options: list[str]) -> str:
    """Pick one of the options at random."""
    choices = [o.strip() for o in options if o and o.strip()]
    if len(choices) < 2:
        return "Give at least two options."
    return secrets.choice(choices)


def _eval(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        left, right = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > _MAX_POWER:
            raise ValueError("exponent too large")
        return _OPS[type(node.op)](left, right)
    raise ValueError("only numbers and + - * / // % ** ( ) are allowed")


def calculate(expression: str) -> str:
    """Work out an arithmetic expression, like "12 * (3 + 4) / 2". Numbers and + - * / // % **
    and brackets only."""
    if len(expression) > _MAX_CHARS:
        return "That expression is too long."
    try:
        value = _eval(ast.parse(expression.replace("^", "**"), mode="eval"))
    except (SyntaxError, ValueError, ZeroDivisionError, OverflowError) as err:
        return f"Can't work that out: {err}"
    if isinstance(value, float) and value.is_integer() and abs(value) < 1e15:
        value = int(value)
    shown = f"{value:,}" if isinstance(value, int) else f"{value:.10g}"
    return f"{expression.strip()} = {shown}"
