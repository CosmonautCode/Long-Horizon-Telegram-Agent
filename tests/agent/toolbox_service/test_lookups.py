"""Currency, dictionary and trivia lookups (HTTP patched at web.get_json's boundary)."""

import pytest

from app.agent.toolbox_service.functions import lookups, web


@pytest.fixture
def answers(monkeypatch):
    replies: dict[str, object] = {}

    async def fake_get(url, params=None):
        return next((v for k, v in replies.items() if url.startswith(k)), None)

    monkeypatch.setattr(web, "_get_json", fake_get)
    return replies


async def test_currency_converts_at_the_days_rate(answers):
    answers[lookups._RATES] = {"date": "2026-12-03", "rates": {"USD": 1.3}}
    assert await lookups.convert_currency(20, "gbp", "usd") == (
        "20.00 GBP is about 26.00 USD (rate 1.3, 2026-12-03)."
    )
    assert "three-letter" in await lookups.convert_currency(1, "pounds", "usd")


async def test_define_gives_parts_of_speech(answers):
    answers[lookups._DICTIONARY] = [{"meanings": [
        {"partOfSpeech": "noun", "definitions": [{"definition": "A doglike carnivore."}]},
    ]}]  # fmt: skip
    assert await lookups.define("Hyena") == "hyena: noun: A doglike carnivore."
    assert await lookups.define("two words") == "Give one English word."


async def test_trivia_decodes_and_includes_the_answer(answers):
    answers[lookups._TRIVIA] = {"response_code": 0, "results": [{
        "category": "Animals", "question": "Which%20animal%20laughs%3F",
        "correct_answer": "Hyena", "incorrect_answers": ["Cat", "Dog", "Owl"],
    }]}  # fmt: skip
    text = await lookups.trivia_question("hard")
    assert text.startswith("Question (Animals): Which animal laughs?")
    assert text.endswith("Answer: Hyena") and "Owl" in text


async def test_lookups_say_so_when_the_service_is_down(answers):
    assert "did not answer" in await lookups.trivia_question()
    assert "Couldn't get a rate" in await lookups.convert_currency(1, "GBP", "EUR")
