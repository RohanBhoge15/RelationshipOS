"""Smart LLM Router — picks the best available API per task with automatic fallback."""
import json
import google.generativeai as genai
from groq import Groq
from openai import OpenAI
from config import GEMINI_API_KEY, GROQ_API_KEY, OPENROUTER_API_KEY, LLM_ROUTES


def _call_gemini(prompt: str, system: str = "") -> str:
    genai.configure(api_key=GEMINI_API_KEY)
    model = genai.GenerativeModel("gemini-2.5-flash-preview-05-20")
    full_prompt = f"{system}\n\n{prompt}" if system else prompt
    response = model.generate_content(full_prompt)
    return response.text


def _call_groq(prompt: str, system: str = "") -> str:
    client = Groq(api_key=GROQ_API_KEY)
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=messages,
        temperature=0.3,
        max_tokens=2048,
    )
    return response.choices[0].message.content


def _call_openrouter(prompt: str, system: str = "") -> str:
    client = OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=OPENROUTER_API_KEY,
    )
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    response = client.chat.completions.create(
        model="google/gemini-2.5-flash-preview",
        messages=messages,
        temperature=0.3,
        max_tokens=2048,
    )
    return response.choices[0].message.content


_PROVIDERS = {
    "gemini": _call_gemini,
    "groq": _call_groq,
    "openrouter": _call_openrouter,
}


def route_llm(prompt: str, task_type: str = "heavy_analysis", system: str = "") -> str:
    """Route a prompt to the best available LLM with automatic fallback."""
    chain = LLM_ROUTES.get(task_type, LLM_ROUTES["heavy_analysis"])
    errors = []
    for provider_name in chain:
        fn = _PROVIDERS.get(provider_name)
        if not fn:
            continue
        try:
            result = fn(prompt, system)
            if result and result.strip():
                return result.strip()
        except Exception as e:
            errors.append(f"{provider_name}: {e}")
            continue
    return f"[LLM_ERROR] All providers failed: {'; '.join(errors)}"


def route_llm_json(prompt: str, task_type: str = "heavy_analysis", system: str = "") -> dict:
    """Route and parse JSON response from LLM."""
    raw = route_llm(prompt, task_type, system)
    # Try to extract JSON from response
    try:
        # Handle markdown code blocks
        if "```json" in raw:
            raw = raw.split("```json")[1].split("```")[0]
        elif "```" in raw:
            raw = raw.split("```")[1].split("```")[0]
        return json.loads(raw.strip())
    except (json.JSONDecodeError, IndexError):
        return {"raw_response": raw, "parse_error": True}
