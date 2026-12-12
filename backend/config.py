import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass
class Settings:
    app_name: str = os.getenv("APP_NAME", "TRACE-LAB")
    model_provider: str = os.getenv("MODEL_PROVIDER", "ollama").lower()
    ollama_base_url: str = os.getenv(
        "OLLAMA_BASE_URL",
        "http://localhost:11434/v1"
    )
    ollama_model: str = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
    hosted_model_api_key: str = os.getenv("HOSTED_MODEL_API_KEY", "")
    hosted_model_base_url: str = os.getenv("HOSTED_MODEL_BASE_URL", "")
    hosted_model_name: str = os.getenv("HOSTED_MODEL_NAME", "")
    sentry_dsn: str = os.getenv("SENTRY_DSN", "")
    sentry_environment: str = os.getenv("SENTRY_ENVIRONMENT", "development")

    def provider_config(self):
        if self.model_provider == "ollama":
            if not self.ollama_model:
                raise ValueError("OLLAMA_MODEL is not configured")

            return {
                "base_url": self.ollama_base_url,
                "model": self.ollama_model,
                "api_key": ""
            }

        if self.model_provider == "hosted":
            if not all([
                self.hosted_model_api_key,
                self.hosted_model_base_url,
                self.hosted_model_name
            ]):
                raise ValueError("Hosted model configuration is incomplete")

            return {
                "base_url": self.hosted_model_base_url,
                "model": self.hosted_model_name,
                "api_key": self.hosted_model_api_key
            }

        raise ValueError("MODEL_PROVIDER must be ollama or hosted")


settings = Settings()
