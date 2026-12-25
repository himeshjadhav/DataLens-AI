import requests
from config import settings


def generate_response(prompt: str, max_tokens: int | None = None) -> str:

    """Generate a response with an optional Ollama output-token cap."""

    token_limit = max_tokens or settings.max_tokens
    options = {"num_predict": int(token_limit)} if token_limit else {}

    response = requests.post(
        f"{settings.ollama_base_url}/api/generate",
        json={
            "model": settings.ollama_model,
            "prompt": prompt,
            "stream": False,
            "options": options,
        },
        timeout=120
    )

    response.raise_for_status()

    result = response.json()["response"]

    # Clean markdown formatting
    result = result.replace("```sql", "")
    result = result.replace("```", "")

    return result.strip()
