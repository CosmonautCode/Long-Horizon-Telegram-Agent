import logging

from app.config import Settings
from app.foundation.system_service.log_redaction import RedactingFilter, redact

KEY = "nvapi-AbCdEf1234567890xyz"
TOKEN = "123456789:AAH" + "x" * 32


def test_api_key_and_bot_token_are_masked():
    masked = redact(f"key={KEY} token={TOKEN}")
    assert KEY not in masked and TOKEN not in masked
    assert "nvapi-••••0xyz" in masked


def test_api_key_never_appears_in_logs(caplog):
    logger = logging.getLogger("test.redaction")
    caplog.handler.addFilter(RedactingFilter())
    with caplog.at_level(logging.INFO, logger="test.redaction"):
        logger.info("calling provider with %s", KEY)
    assert KEY not in caplog.text and "nvapi-" in caplog.text


def test_nvidia_key_is_read_from_plain_or_prefixed_env(monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", KEY)
    assert Settings(_env_file=None).NVIDIA_API_KEY.get_secret_value() == KEY
    monkeypatch.delenv("NVIDIA_API_KEY")
    monkeypatch.setenv("TLLMX_NVIDIA_API_KEY", KEY)
    assert Settings(_env_file=None).NVIDIA_API_KEY.get_secret_value() == KEY


def test_bot_token_inside_a_telegram_api_url_is_masked():
    url = f'POST https://api.telegram.org/bot{TOKEN}/getUpdates "HTTP/1.1 200 OK"'
    masked = redact(url)
    assert TOKEN not in masked
    assert masked.startswith("POST https://api.telegram.org/bot123456••••")
