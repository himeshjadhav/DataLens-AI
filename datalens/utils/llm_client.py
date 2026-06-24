import requests
from config import settings


def generate_response(prompt: str) -> str:

    response = requests.post(
        f"{settings.ollama_base_url}/api/generate",
        json={
            "model": settings.ollama_model,
            "prompt": prompt,
            "stream": False
        },
        timeout=120
    )

    response.raise_for_status()

    result = response.json()["response"]

    # Clean markdown formatting
    result = result.replace("```sql", "")
    result = result.replace("```", "")

    return result.strip()