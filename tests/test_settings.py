
import pytest

from config.settings import (
    REQUIRED_DB_ENV_VARS,
    DatabaseSettings,
    load_database_settings,
)


@pytest.mark.parametrize("value", [None, "", "    "])
def test_missing_or_blank_variables_are_reported(monkeypatch, value):
    # Stop load_dotenv from refilling values from the real .env file
    monkeypatch.setattr("config.settings.load_dotenv", lambda *a, **k: None)

    for var in REQUIRED_DB_ENV_VARS:
        if value is None:
            monkeypatch.delenv(var, raising=False)
        else:
            monkeypatch.setenv(var, value)

    with pytest.raises(ValueError) as exc_info:
        load_database_settings()

    error_message = str(exc_info.value)
    assert "Missing required environment variables" in error_message
    for var in REQUIRED_DB_ENV_VARS:
        assert var in error_message


def test_only_missing_variables_are_named(monkeypatch):
    monkeypatch.setattr("config.settings.load_dotenv", lambda *a, **k: None)
    monkeypatch.setenv("DB_HOST", "localhost")
    monkeypatch.setenv("DB_NAME", "analytics")
    monkeypatch.setenv("DB_USER", "postgres")
    monkeypatch.delenv("DB_PASSWORD", raising=False)
    monkeypatch.delenv("DB_PORT", raising=False)

    with pytest.raises(ValueError) as exc_info:
        load_database_settings()

    error_message = str(exc_info.value)
    assert "DB_PASSWORD" in error_message
    assert "DB_PORT" in error_message
    assert "DB_HOST" not in error_message
    assert "DB_NAME" not in error_message
    assert "DB_USER" not in error_message


def test_password_is_not_exposed_in_repr(monkeypatch):
    monkeypatch.setenv("DB_HOST", "localhost")
    monkeypatch.setenv("DB_NAME", "analytics")
    monkeypatch.setenv("DB_USER", "postgres")
    monkeypatch.setenv("DB_PASSWORD", "super_secret_value")
    monkeypatch.setenv("DB_PORT", "5432")

    db_settings = load_database_settings()

    assert "super_secret_value" not in repr(db_settings)
    assert "super_secret_value" not in str(db_settings)

def test_database_settings_load_successfully(monkeypatch):
    # Provide all required environment variables
    monkeypatch.setenv("DB_HOST", "localhost")
    monkeypatch.setenv("DB_NAME", "analytics")
    monkeypatch.setenv("DB_USER", "postgres")
    monkeypatch.setenv("DB_PASSWORD", "test_password")
    monkeypatch.setenv("DB_PORT", "5432")

    db_settings = load_database_settings()

    assert isinstance(db_settings, DatabaseSettings)
    assert db_settings.host == "localhost"
    assert db_settings.name == "analytics"
    assert db_settings.user == "postgres"
    assert db_settings.password == "test_password"
    assert db_settings.port == 5432


def test_invalid_database_port(monkeypatch):
    # Provide all required variables, but use an invalid port
    monkeypatch.setenv("DB_HOST", "localhost")
    monkeypatch.setenv("DB_NAME", "analytics")
    monkeypatch.setenv("DB_USER", "postgres")
    monkeypatch.setenv("DB_PASSWORD", "test_password")
    monkeypatch.setenv("DB_PORT", "not_a_port")

    with pytest.raises(
        ValueError,
        match="Invalid DB_PORT value: must be an integer",
    ):
        load_database_settings()
