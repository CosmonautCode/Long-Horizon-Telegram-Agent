"""Ask the local den for real data without Telegram, as a given person.

    uv run python -m scripts.den_try                  # as the creator
    uv run python -m scripts.den_try 6325300607       # as someone else, by Telegram user id
    uv run python -m scripts.den_try 5 --port 8100    # a stranger: expect 403

It signs a login the way Telegram does, with the bot token from .env, sends it to
http://127.0.0.1:<DEN_PORT>/api/den and prints the answer. The token never leaves this machine.
"""

from __future__ import annotations

import argparse
import json
import time
from urllib.parse import urlencode

import httpx

from app.config import get_settings
from app.insight.den_service.functions.init_data import sign

__all__ = ["main"]


def main() -> None:
    settings = get_settings()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("user_id", nargs="?", type=int, default=settings.CREATOR_TELEGRAM_ID)
    parser.add_argument("--name", default="Tester")
    parser.add_argument("--port", type=int, default=settings.DEN_PORT or 8100)
    args = parser.parse_args()
    token = settings.TELEGRAM_BOT_TOKEN
    if token is None:
        raise SystemExit("TLLMX_TELEGRAM_BOT_TOKEN is not set in .env")
    fields = {"auth_date": str(int(time.time())),
              "user": json.dumps({"id": args.user_id, "first_name": args.name})}  # fmt: skip
    fields["hash"] = sign(fields, token.get_secret_value())
    url = f"http://127.0.0.1:{args.port}/api/den"
    try:
        response = httpx.post(url, json={"init_data": urlencode(fields), "tz": 0}, timeout=10)
    except httpx.HTTPError as err:
        message = f"The den is not answering on {url}: {err}. Is TLLMX_DEN_PORT set?"
        raise SystemExit(message) from err
    print(response.status_code)
    print(json.dumps(response.json(), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
