from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuración global del backend cargada desde variables de entorno."""

    DATABASE_URL: str = "postgresql://postgres:postgres@localhost:5432/monitoreo_aire"

    JWT_SECRET_KEY: str = "cambia_esta_clave_secreta_en_produccion"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480

    CORS_ORIGINS: str = (
        "http://localhost:5173,http://localhost:4173,"
        "http://127.0.0.1:5173,http://127.0.0.1:4173,http://localhost:3000"
    )

    AWS_ACCESS_KEY_ID: str | None = None
    AWS_SECRET_ACCESS_KEY: str | None = None
    AWS_SESSION_TOKEN: str | None = ""
    AWS_REGION: str = "us-east-1"
    S3_BUCKET_NAME: str = "monitoreo-aire-dem-bucket"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        raw = (self.CORS_ORIGINS or "").strip()
        if not raw or raw == "*":
            return ["*"]
        origins = [
            item.strip().rstrip("/")
            for item in raw.split(",")
            if item.strip()
        ]
        if not origins or "*" in origins:
            return ["*"]
        return origins


settings = Settings()
