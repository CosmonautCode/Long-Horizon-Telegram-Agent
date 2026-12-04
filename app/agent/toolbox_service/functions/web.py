"""Free lookups with no API key: weather from Open-Meteo, summaries from Wikipedia.

Only the fixed hosts below are ever called; the model supplies a place or a
topic, never a URL. Module-level state: one pooled HTTP client (``close``).
``_get_json`` is the I/O boundary that tests patch.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

import httpx

from app.foundation.common_service.models.tools import ToolOption
from app.foundation.common_service.tool_options import OptionStore

__all__ = ["close", "get_json", "options", "weather", "wikipedia"]

_GEOCODE = "https://geocoding-api.open-meteo.com/v1/search"
_FORECAST = "https://api.open-meteo.com/v1/forecast"
_WIKI_SEARCH = "https://en.wikipedia.org/w/rest.php/v1/search/title"
_WIKI_SUMMARY = "https://en.wikipedia.org/api/rest_v1/page/summary/"
_HEADERS = {"User-Agent": "SavanaControlDesk/1.0 (Telegram chat bot)"}
_UNAVAILABLE = "The lookup service did not answer. Try again later."
_WEATHER = {
    0: "clear", 1: "mostly clear", 2: "partly cloudy", 3: "overcast", 45: "fog", 48: "fog",
    51: "light drizzle", 53: "drizzle", 55: "heavy drizzle", 61: "light rain", 63: "rain",
    65: "heavy rain", 66: "freezing rain", 67: "freezing rain", 71: "light snow", 73: "snow",
    75: "heavy snow", 77: "snow grains", 80: "showers", 81: "showers", 82: "heavy showers",
    85: "snow showers", 86: "snow showers", 95: "thunderstorm", 96: "thunderstorm with hail",
    99: "thunderstorm with hail",
}  # fmt: skip


def _specs() -> dict[str, list[ToolOption]]:
    return {
        "wikipedia": [
            ToolOption(key="max_chars", label="Longest summary (characters)", default=700,
                       minimum=100, maximum=3000)
        ],
        "weather": [
            ToolOption(key="days", label="Forecast days", default=3, minimum=1, maximum=7)
        ],
    }  # fmt: skip


options = OptionStore(_specs)
_client: httpx.AsyncClient | None = None


def _http() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(timeout=8.0, headers=_HEADERS, follow_redirects=False)
    return _client


async def close() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


async def _get_json(url: str, params: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """``None`` on any network or HTTP error, or a body that is not JSON."""
    try:
        response = await _http().get(url, params=params)
        response.raise_for_status()
        return response.json()
    except (httpx.HTTPError, ValueError):
        return None


async def get_json(url: str, params: dict[str, Any] | None = None) -> Any:
    """GET ``url`` with the shared client; ``None`` on any error. For other lookup modules."""
    return await _get_json(url, params)


async def weather(place: str) -> str:
    """Current weather and a short forecast for a town or city."""
    found = await _get_json(_GEOCODE, {"name": place.strip()[:80], "count": 1, "language": "en"})
    if found is None:
        return _UNAVAILABLE
    if not found.get("results"):
        return f"Couldn't find a place called {place!r}."
    spot = found["results"][0]
    days = options.get("weather", "days")
    params = {
        "latitude": spot["latitude"],
        "longitude": spot["longitude"],
        "current": "temperature_2m,apparent_temperature,weather_code,wind_speed_10m",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code",
        "timezone": "auto",
        "forecast_days": days,
    }
    data = await _get_json(_FORECAST, params)
    if data is None or "current" not in data:
        return _UNAVAILABLE
    now, daily = data["current"], data.get("daily", {})
    name = ", ".join(p for p in (spot.get("name"), spot.get("country")) if p)
    lines = [
        f"{name}: {now['temperature_2m']}°C (feels {now['apparent_temperature']}°C), "
        f"{_WEATHER.get(now['weather_code'], 'unknown')}, wind {now['wind_speed_10m']} km/h."
    ]
    for i, day in enumerate(daily.get("time", [])[:days]):
        lines.append(
            f"{day}: {daily['temperature_2m_min'][i]} to {daily['temperature_2m_max'][i]}°C, "
            f"{_WEATHER.get(daily['weather_code'][i], 'unknown')}, "
            f"rain chance {daily['precipitation_probability_max'][i]}%."
        )
    return "\n".join(lines)


async def wikipedia(topic: str) -> str:
    """A short summary of a topic from English Wikipedia."""
    found = await _get_json(_WIKI_SEARCH, {"q": topic.strip()[:120], "limit": 1})
    if found is None:
        return _UNAVAILABLE
    pages = found.get("pages") or []
    if not pages:
        return f"Wikipedia has nothing on {topic!r}."
    summary = await _get_json(_WIKI_SUMMARY + quote(pages[0]["key"], safe=""))
    if summary is None or not summary.get("extract"):
        return _UNAVAILABLE
    most = options.get("wikipedia", "max_chars")
    text = summary["extract"]
    text = text if len(text) <= most else text[: most - 1].rsplit(" ", 1)[0] + "…"
    return f"{summary.get('title', pages[0]['key'])}: {text}"
