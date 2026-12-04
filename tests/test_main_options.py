"""Command-line options and loading local models."""

from app.config import Settings
from app.foundation.common_service import hf_models
from app.main import _options


def test_port_and_host_options_override_the_settings():
    settings = Settings(_env_file=None)
    assert _options(settings, ["--port", "3000"]).WEB_PORT == 3000
    assert _options(settings, ["--host", "0.0.0.0"]).WEB_HOST == "0.0.0.0"
    assert _options(settings, []).WEB_PORT == settings.WEB_PORT


def test_models_load_from_the_cache_and_download_only_when_missing():
    calls = []

    def loader(name, **kwargs):
        calls.append(kwargs)
        if kwargs.get("local_files_only"):
            raise OSError("not cached")
        return name

    assert hf_models.from_pretrained(loader, "m") == "m"
    assert calls == [{"local_files_only": True}, {}]
