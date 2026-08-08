from pathlib import Path
from pydantic_settings import BaseSettings

BASE_DIR = Path(__file__).resolve().parent.parent  # backend/


class Settings(BaseSettings):
    # App
    app_name: str = "JEE AI Exam Platform"
    secret_key: str = "change-me-in-production-please"
    access_token_minutes: int = 60 * 12
    database_url: str = f"sqlite:///{BASE_DIR / 'jee.db'}"
    storage_dir: Path = BASE_DIR / "storage"

    # AI provider abstraction — swap models/runtimes here, no code changes
    ai_provider: str = "auto"  # ollama | mock | auto (ollama if reachable, else mock)
    ollama_base_url: str = "http://localhost:11434"
    vision_model: str = "qwen3-vl:8b"
    text_model: str = "qwen3:8b"
    verifier_model: str = "deepseek-r1:7b"
    ai_timeout_seconds: int = 300
    self_consistency_k: int = 2  # extra solves for agreement voting

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
settings.storage_dir.mkdir(parents=True, exist_ok=True)
(settings.storage_dir / "originals").mkdir(exist_ok=True)
(settings.storage_dir / "pages").mkdir(exist_ok=True)
