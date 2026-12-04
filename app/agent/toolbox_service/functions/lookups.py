"""Free lookups with no API key: currency rates, word definitions, trivia questions.

Fixed hosts only; the model gives words and codes, never URLs. HTTP goes through the shared
client in ``web`` (``web.get_json``), which tests patch.
"""

from __future__ import annotations

import random
from urllib.parse import quote, unquote

from app.agent.toolbox_service.functions import web as toolbox_web

__all__ = ["convert_currency", "define", "trivia_question"]

_RATES = "https://api.frankfurter.dev/v1/latest"
_DICTIONARY = "https://api.dictionaryapi.dev/api/v2/entries/en/"
_TRIVIA = "https://opentdb.com/api.php"
_UNAVAILABLE = "The lookup service did not answer. Try again later."


async def convert_currency(amount: float, from_currency: str, to_currency: str) -> str:
    """Convert money between currencies at today's rate, e.g. 20 GBP to EUR.
    Use three-letter codes: GBP, EUR, USD, JPY, AUD and so on."""
    base, target = from_currency.strip().upper(), to_currency.strip().upper()
    if not (base.isalpha() and target.isalpha()) or len(base) != 3 or len(target) != 3:
        return "Use three-letter currency codes, like GBP or USD."
    if base == target:
        return f"{amount:,.2f} {base} is {amount:,.2f} {target}."
    data = await toolbox_web.get_json(_RATES, {"base": base, "symbols": target})
    if data is None:
        return f"Couldn't get a rate for {base} to {target}. Check the codes."
    rate = (data.get("rates") or {}).get(target)
    if rate is None:
        return f"No rate for {base} to {target}."
    converted = amount * rate
    return f"{amount:,.2f} {base} is about {converted:,.2f} {target} (rate {rate}, {data['date']})."


async def define(word: str) -> str:
    """What an English word means: part of speech and a short definition or two."""
    word = word.strip().lower()
    if not word or len(word) > 40 or " " in word:
        return "Give one English word."
    data = await toolbox_web.get_json(_DICTIONARY + quote(word, safe=""))
    if not isinstance(data, list) or not data:
        return f"No definition found for {word!r}."
    lines = []
    for meaning in data[0].get("meanings", [])[:3]:
        definitions = meaning.get("definitions") or []
        if definitions:
            lines.append(
                f"{meaning.get('partOfSpeech', '')}: {definitions[0].get('definition', '')}"
            )
    return f"{word}: " + " | ".join(lines) if lines else f"No definition found for {word!r}."


async def trivia_question(difficulty: str = "medium") -> str:
    """A random trivia question with four choices and the right answer, e.g. for a quiz poll.
    difficulty: easy, medium or hard."""
    level = difficulty.strip().lower() if difficulty else "medium"
    if level not in {"easy", "medium", "hard"}:
        level = "medium"
    params = {"amount": 1, "type": "multiple", "difficulty": level, "encode": "url3986"}
    data = await toolbox_web.get_json(_TRIVIA, params)
    if not data or data.get("response_code") != 0 or not data.get("results"):
        return _UNAVAILABLE
    item = data["results"][0]
    right = unquote(item["correct_answer"])
    choices = [unquote(a) for a in item["incorrect_answers"]] + [right]
    random.shuffle(choices)
    return (
        f"Question ({unquote(item['category'])}): {unquote(item['question'])}\n"
        f"Choices: {' | '.join(choices)}\nAnswer: {right}"
    )
