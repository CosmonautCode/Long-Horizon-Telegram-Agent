from app.config import APP_DIR, Settings, get_settings


def test_settings_singleton():
    assert get_settings() is get_settings()


def test_data_files_live_under_data_dir(tmp_path):
    settings = Settings(_env_file=None, DATA_DIR=tmp_path)
    paths = (settings.DB_PATH, settings.MEMORY_DB_PATH, settings.BACKUP_DIR)
    assert all(tmp_path in path.parents for path in paths)


def test_default_data_dir_is_anchored_to_app_dir():
    assert Settings(_env_file=None).DATA_DIR == APP_DIR / "data"


def test_web_defaults_are_loopback():
    settings = Settings(_env_file=None)
    assert (settings.WEB_HOST, settings.WEB_PORT) == ("127.0.0.1", 8080)


def test_env_prefix_is_read(monkeypatch):
    monkeypatch.setenv("TLLMX_HISTORY_TURNS", "7")
    assert Settings(_env_file=None).HISTORY_TURNS == 7
