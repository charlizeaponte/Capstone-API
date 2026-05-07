from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    database_url: str = "mysql+asyncmy://root:@localhost:3306/cultura_co"
    jwt_secret: str = "dev-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_access_expiry_seconds: int = 900        # 15 minutes
    jwt_refresh_expiry_seconds: int = 604800    # 7 days
    app_debug: bool = True

    admin1_email: str = "admin1@cultura.co"
    admin1_password: str | None = None
    admin2_email: str = "admin2@cultura.co"
    admin2_password: str | None = None


settings = Settings()