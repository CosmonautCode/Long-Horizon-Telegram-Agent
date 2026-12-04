"""Toolbox tools: simple tools, outside lookups (HTTP patched) and Telegram actions."""

from types import SimpleNamespace

import pytest

from app.agent.toolbox_service.functions import actions, catalog, fun, web
from app.foundation.common_service.models.tools import ToolActionFailed, ToolContext, ToolRun


class FakeActions:
    """Mirrors ``ChatActions``: records what it was asked to do."""

    def __init__(self):
        self.reactions, self.reminders, self.polls = [], [], []
        self.fail: Exception | None = None

    async def react(self, chat_id, tg_message_id, emoji):
        if self.fail:
            raise self.fail
        self.reactions.append((chat_id, tg_message_id, emoji))

    async def remind(self, chat_id, text, send_at):
        self.reminders.append((chat_id, text, send_at))
        return len(self.reminders)

    async def pending_reminders(self, chat_id):
        return sum(1 for r in self.reminders if r[0] == chat_id)

    async def poll(self, chat_id, question, options, correct=None):
        self.polls.append(
            (chat_id, question, options) + ((correct,) if correct is not None else ())
        )


def _ctx(fake=None, *, trust=50, chat_id=-100, message_id=42, now=1_000_000):
    context = ToolContext(
        chat_id=chat_id, chat_type="supergroup", sender_user_id=7, tg_message_id=message_id,
        trust=trust, now=now,
    )  # fmt: skip
    return SimpleNamespace(deps=ToolRun(context=context, actions=fake or FakeActions()))


def test_calculate_does_arithmetic_and_refuses_anything_else():
    assert fun.calculate("12 * (3 + 4) / 2") == "12 * (3 + 4) / 2 = 42"
    assert fun.calculate("2^10") == "2^10 = 1,024"
    assert fun.calculate("1/3") == "1/3 = 0.3333333333"
    assert fun.calculate("__import__('os')").startswith("Can't work that out")
    assert fun.calculate("9 ** 9999").startswith("Can't work that out")
    assert fun.calculate("1/0").startswith("Can't work that out")


def test_dice_coin_and_pick_stay_in_range():
    for _ in range(50):
        assert 1 <= int(fun.roll_dice(6)) <= 6
    assert fun.roll_dice(1).startswith("Use 2 to")
    assert fun.roll_dice(6, 3).count(",") == 2
    assert fun.flip_coin() in {"heads", "tails"}
    assert fun.pick_one(["tea", "coffee"]) in {"tea", "coffee"}
    assert fun.pick_one(["only"]) == "Give at least two options."


def test_current_time_uses_the_named_zone_or_says_it_is_unknown():
    assert "(Europe/London)" in fun.current_time("Europe/London")
    assert fun.current_time("Mars/Olympus").startswith("Unknown time zone")
    fun.configure("Asia/Tokyo")
    assert "(Asia/Tokyo)" in fun.current_time()


async def test_weather_formats_the_forecast(monkeypatch):
    answers = {
        web._GEOCODE: {
            "results": [{"name": "Leeds", "country": "UK", "latitude": 1, "longitude": 2}]
        },
        web._FORECAST: {
            "current": {"temperature_2m": 9.5, "apparent_temperature": 7, "weather_code": 61,
                        "wind_speed_10m": 20},
            "daily": {"time": ["2026-12-03"], "temperature_2m_min": [4], "temperature_2m_max": [10],
                      "weather_code": [3], "precipitation_probability_max": [80]},
        },
    }  # fmt: skip

    async def fake_get(url, params=None):
        return answers.get(url)

    monkeypatch.setattr(web, "_get_json", fake_get)
    text = await web.weather("Leeds")
    assert text.startswith("Leeds, UK: 9.5°C (feels 7°C), light rain")
    assert "2026-12-03: 4 to 10°C, overcast, rain chance 80%." in text


async def test_lookups_say_so_when_the_service_is_down_or_finds_nothing(monkeypatch):
    async def down(url, params=None):
        return None

    monkeypatch.setattr(web, "_get_json", down)
    assert await web.weather("Leeds") == web._UNAVAILABLE

    async def empty(url, params=None):
        return {"results": [], "pages": []}

    monkeypatch.setattr(web, "_get_json", empty)
    assert "Couldn't find" in await web.weather("Atlantis")
    assert "nothing on" in await web.wikipedia("qwxzv")


async def test_wikipedia_summary_is_cut_to_the_limit(monkeypatch):
    async def fake_get(url, params=None):
        if url == web._WIKI_SEARCH:
            return {"pages": [{"key": "Spotted_hyena"}]}
        assert url == web._WIKI_SUMMARY + "Spotted_hyena"
        return {"title": "Spotted hyena", "extract": "word " * 400}

    monkeypatch.setattr(web, "_get_json", fake_get)
    web.options.set({"wikipedia": {"max_chars": 100}})
    text = await web.wikipedia("spotted hyena")
    assert text.startswith("Spotted hyena: word") and len(text) < 130


async def test_reaction_only_from_the_list_and_once_per_message():
    fake = FakeActions()
    assert (await actions.react(_ctx(fake), "🖕")).startswith("Pick one of")
    assert await actions.react(_ctx(fake), "🔥") == "Reacted with 🔥."
    assert await actions.react(_ctx(fake), "👍") == "You already reacted to this message."
    assert fake.reactions == [(-100, 42, "🔥")]


async def test_actions_only_work_inside_a_chat():
    assert await actions.react(SimpleNamespace(deps=None), "🔥") == "This only works inside a chat."
    assert (await actions.remind(_ctx(trust=10), "hi", 5)).startswith("Reminder 1 set")


@pytest.mark.parametrize("name", ["react", "remind", "make_poll"])
def test_action_tools_are_not_for_wary_people(name):
    spec = next(s for s in catalog.tool_specs() if s.name == name)
    assert spec.wary_allowed is False


async def test_reminders_are_limited_in_count_and_distance():
    fake = FakeActions()
    assert (await actions.remind(_ctx(fake), "stretch", 60)).startswith("Reminder 1 set")
    assert fake.reminders == [(-100, "stretch", 1_000_000 + 60 * 60_000)]
    assert "Pick a time" in await actions.remind(_ctx(fake), "later", 31 * 1440)
    for _ in range(4):
        await actions.remind(_ctx(fake), "again", 5)
    assert "too many reminders" in await actions.remind(_ctx(fake), "one more", 5)


async def test_polls_wait_for_the_cooldown():
    fake = FakeActions()
    assert await actions.make_poll(_ctx(fake), "Pizza?", ["yes", "no"]) == "Poll sent."
    assert "Wait a bit" in await actions.make_poll(
        _ctx(fake, now=1_000_000 + 60_000), "Again?", ["a", "b"]
    )
    later = _ctx(fake, now=1_000_000 + 11 * 60_000)
    assert await actions.make_poll(later, "Again?", ["a", "b"]) == "Poll sent."
    assert "2 to 10 answers" in await actions.make_poll(later, "Solo?", ["a"])


async def test_a_failed_telegram_action_is_reported_not_raised():
    fake = FakeActions()
    fake.fail = ToolActionFailed("chat not found")
    assert await actions.react(_ctx(fake), "🔥") == "Couldn't react: chat not found"


@pytest.mark.parametrize("name", ["react", "remind", "make_poll"])
def test_action_tools_are_off_by_default(name):
    spec = next(s for s in catalog.tool_specs() if s.name == name)
    assert spec.default_enabled is False and spec.group == "actions"
