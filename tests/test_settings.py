
import pytest

from config.settings import (
    DatabaseSettings,
    REQUIRED_DB_ENV_VARS,
    load_database_settings,
)


def test_missing_database_environment_variables(monkeypatch):
    # Set all required variables to empty strings
    for var in REQUIRED_DB_ENV_VARS:
        monkeypatch.setenv(var, "")

    with pytest.raises(ValueError) as exc_info:
        load_database_settings()

    error_message = str(exc_info.value)

    assert "Missing required environment variables" in error_message

    for var in REQUIRED_DB_ENV_VARS:
        assert var in error_message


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
