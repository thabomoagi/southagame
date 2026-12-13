from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str
    better_auth_url: str = ""
    secret_key: str
    neon_auth_url: str | None = None
    google_api_key: str | None = None
    gemini_chat_model: str = "gemini-3.5-flash-lite"
    gemini_embedding_model: str = "gemini-embedding-2-preview"
    gemini_embedding_dimensions: int = 768

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()