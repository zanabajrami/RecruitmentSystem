from pydantic_ai.models.google import GoogleModel
from pydantic_ai.providers.google import GoogleProvider

from app.core.config import settings


def get_llm_model() -> GoogleModel:
    """Initialize the active LLM model using configuration from settings."""
    provider = GoogleProvider(api_key=settings.GEMINI_API_KEY)
    return GoogleModel(settings.GEMINI_MODEL, provider=provider)