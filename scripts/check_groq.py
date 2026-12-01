"""Check that the Groq API key in .env works, without ever printing the key.

Usage (from the project root):
    python scripts/check_groq.py

Reads GROQ_API_KEY (and optional GROQ_MODEL) from the environment or from the
project's .env file, lists the models this account can use, sends one tiny chat completion
and prints the model, latency and token usage.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import requests

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = PROJECT_ROOT / ".env"
GROQ_BASE_URL = "https://api.groq.com/openai/v1"
# Tried in this order when GROQ_MODEL is not set or not available.
PREFERRED_MODELS = (
    "openai/gpt-oss-20b",
    "llama-3.3-70b-versatile",
    "openai/gpt-oss-120b",
    "llama-3.1-8b-instant",
)


def read_env_file(path: Path) -> dict[str, str]:
    """Parse simple KEY=value lines; tolerate a UTF-8 BOM and quotes."""
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for raw_line in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def main() -> int:
    file_values = read_env_file(ENV_FILE)
    api_key = os.environ.get("GROQ_API_KEY") or file_values.get("GROQ_API_KEY", "")
    requested_model = os.environ.get("GROQ_MODEL") or file_values.get("GROQ_MODEL", "")

    print(f".env found: {'yes' if ENV_FILE.exists() else 'no'}")
    if not api_key:
        print("GROQ_API_KEY not found. Add it to .env (see .env.example).")
        return 1
    print("GROQ_API_KEY found (value not shown).")

    headers = {"Authorization": f"Bearer {api_key}"}

    # Step 1: list the models this key can use (costs no tokens).
    try:
        models_response = requests.get(
            f"{GROQ_BASE_URL}/models", headers=headers, timeout=30
        )
    except requests.RequestException as error:
        print(f"Network error: {type(error).__name__}")
        return 1
    if models_response.status_code == 401:
        print("HTTP 401: the key was rejected. Create a new key and update .env.")
        return 1
    if models_response.status_code != 200:
        print(f"HTTP {models_response.status_code}: {models_response.text[:300]}")
        return 1

    available = sorted(item["id"] for item in models_response.json().get("data", []))
    print(f"Models available to this key ({len(available)}):")
    for model_id in available:
        print(f"  - {model_id}")

    candidates = ([requested_model] if requested_model else []) + list(PREFERRED_MODELS)
    model = next((name for name in candidates if name in available), None)
    if requested_model and requested_model not in available:
        print(f"GROQ_MODEL={requested_model} is not available to this key.")
    if model is None:
        print("None of the preferred text models is available. Set GROQ_MODEL in .env.")
        return 1
    print(f"Testing model: {model}")

    # Step 2: one tiny chat completion.
    started = time.perf_counter()
    try:
        response = requests.post(
            f"{GROQ_BASE_URL}/chat/completions",
            headers=headers,
            json={
                "model": model,
                "messages": [
                    {"role": "user", "content": "Responda apenas: ok"}
                ],
                # Reasoning models (gpt-oss) spend tokens thinking first.
                "max_tokens": 200,
                "temperature": 0,
            },
            timeout=30,
        )
    except requests.RequestException as error:
        print(f"Network error: {type(error).__name__}")
        return 1
    latency = time.perf_counter() - started

    if response.status_code != 200:
        print(f"HTTP {response.status_code}: {response.text[:300]}")
        return 1

    body = response.json()
    usage = body.get("usage", {})
    answer = (body["choices"][0]["message"].get("content") or "").strip()
    print(f"Model: {body.get('model', model)}")
    print(f"Answer: {answer!r}")
    print(f"Latency: {latency:.2f} s")
    print(
        f"Tokens: {usage.get('prompt_tokens')} in / "
        f"{usage.get('completion_tokens')} out"
    )
    print("Groq OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
