import os
from dataclasses import dataclass, field

from dotenv import load_dotenv



# Required database env variables
REQUIRED_DB_ENV_VARS = (
    "DB_HOST",
    "DB_NAME",
    "DB_USER",
    "DB_PASSWORD",
    "DB_PORT",
)

@dataclass(frozen=True)
class DatabaseSettings:
    host: str
    name: str
    user: str
    password: str = field(repr=False)
    port: int

def load_database_settings() -> DatabaseSettings:
    """Load and validate database configuration."""

    # Load .env without overriding existng env variables
    load_dotenv(override=False)


    missing_vars = [
        var
        for var in REQUIRED_DB_ENV_VARS
        if os.getenv(var) is None or os.getenv(var).strip() == ""
    ]

    if missing_vars:
        raise ValueError("Missing required environment variables: " + ", ".join(missing_vars)
        )
    # Validate DB_PORT separately
    try:
        db_port = int(os.environ["DB_PORT"].strip())
    except ValueError:
        raise ValueError(
            "Invalid DB_PORT value: must be an integer"
        ) from None
    
    return DatabaseSettings(
        host=os.environ["DB_HOST"].strip(),
        name=os.environ["DB_NAME"].strip(),
        user=os.environ["DB_USER"].strip(),
        password=os.environ["DB_PASSWORD"],
        port=db_port
    )


