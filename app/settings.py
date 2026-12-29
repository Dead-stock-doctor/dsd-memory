"""Settings for memory, read from the environment (see .env.example)."""
from urllib.parse import urlsplit

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from dsd_common.secrets import load_key_vault

load_key_vault()  # D52: secrets from Azure Key Vault when AZURE_KEYVAULT_URL is set, else .env


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: str = "dev"
    log_level: str = "INFO"
    database_url: str = "postgresql+asyncpg://dsd:dsd@db:5432/dsd"
    azure_openai_endpoint: str = ""
    azure_openai_api_key: str = ""
    azure_openai_api_version: str = ""
    azure_openai_embed: str = "text-embedding-3-small"
    feedback_decay: float = 0.9  # a lesson's old feedback x this on each new one; 1.0 = never forget

    @field_validator("azure_openai_endpoint")
    @classmethod
    def _resource_url(cls, v: str) -> str:
        """LangChain wants the bare resource URL; accept the portal's '.../openai/v1' form too."""
        u = urlsplit(v.strip())
        return f"{u.scheme}://{u.netloc}/" if u.scheme and u.netloc else v.strip()


settings = Settings()
