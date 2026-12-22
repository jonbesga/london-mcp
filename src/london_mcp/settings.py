from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime config, loaded from environment variables / .env."""

    model_config = SettingsConfigDict(env_prefix="LONDON_MCP_", env_file=".env")

    host: str = "0.0.0.0"
    port: int = 8000
