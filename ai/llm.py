"""Shared LLM access layer (BACKEND).

A single, dependency-free client for a free hosted LLM, used by the AI
interview (interview_ai.py). It supports:

  * Groq   — OpenAI-compatible Chat Completions API (free tier). DEFAULT.
  * Anthropic — Messages API (used only if a Groq key isn't set).

Only the Python standard library is used (urllib), so there is nothing extra
to install. Every call returns ``(text, error)``: ``text`` is the model's
reply, or ``None`` with a human-readable ``error`` when no key is configured
or the request fails. Callers fall back to a transparent heuristic in that
case, so the platform always works even with no API key.
"""
import json as _json
import re
import urllib.request
import urllib.error

# Free/low-cost default models. Groq serves Meta's Llama models for free.
DEFAULT_MODELS = {"groq": "llama-3.3-70b-versatile", "anthropic": "claude-haiku-5-5"}


def resolve_llm(config):
    """Choose a provider from configuration.

    Returns ``(provider, api_key, model)`` or ``(None, None, None)`` when no
    key is set. Groq is preferred when both keys are present; ``LLM_PROVIDER``
    forces a specific one; ``AI_MODEL`` overrides the model name.
    """
    forced = (config.get("LLM_PROVIDER") or "").lower()
    groq = config.get("GROQ_API_KEY")
    anth = config.get("ANTHROPIC_API_KEY")
    if forced == "anthropic" and anth:
        provider, key = "anthropic", anth
    elif forced == "groq" and groq:
        provider, key = "groq", groq
    elif groq:
        provider, key = "groq", groq
    elif anth:
        provider, key = "anthropic", anth
    else:
        return None, None, None
    return provider, key, config.get("AI_MODEL") or DEFAULT_MODELS[provider]


def chat(system, messages, provider=None, api_key=None, model=None,
         timeout=25, max_tokens=500, temperature=0.5):
    """Send a chat request and return ``(text, error)``.

    ``messages`` is a list of ``{"role": "user"|"assistant", "content": str}``
    in order. ``system`` is the system prompt (string).
    """
    api_key = (api_key or "").strip().strip('"').strip("'")
    if not api_key or provider not in ("groq", "anthropic"):
        return None, "No API key is set on the server (GROQ_API_KEY missing or empty)."

    # Normalise history: alternate roles, start with user, drop a trailing user
    # turn is not required here because callers append the real user turn last.
    cleaned = []
    for m in messages:
        role = m.get("role")
        content = str(m.get("content") or "")[:4000]
        if role not in ("user", "assistant") or not content.strip():
            continue
        if cleaned and cleaned[-1]["role"] == role:
            cleaned[-1] = {"role": role, "content": content}
        else:
            cleaned.append({"role": role, "content": content})
    while cleaned and cleaned[0]["role"] != "user":
        cleaned.pop(0)
    if not cleaned:
        return None, "No user message to send."

    headers = {"content-type": "application/json", "user-agent": "MERTI/1.0"}
    if provider == "groq":
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers["authorization"] = "Bearer " + api_key
        payload = {"model": model or DEFAULT_MODELS["groq"],
                   "max_tokens": max_tokens, "temperature": temperature,
                   "messages": [{"role": "system", "content": system}] + cleaned}
    else:
        url = "https://api.anthropic.com/v1/messages"
        headers["x-api-key"] = api_key
        headers["anthropic-version"] = "2023-06-01"
        payload = {"model": model or DEFAULT_MODELS["anthropic"],
                   "max_tokens": max_tokens, "temperature": temperature,
                   "system": system, "messages": cleaned}

    req = urllib.request.Request(url, data=_json.dumps(payload).encode(),
                                 method="POST", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = _json.loads(resp.read().decode())
        if provider == "groq":
            text = (data.get("choices") or [{}])[0].get("message", {}).get("content", "")
        else:
            text = "".join(b.get("text", "") for b in data.get("content", [])
                           if b.get("type") == "text")
        text = (text or "").strip()
        return (text, None) if text else (None, "The model returned an empty reply.")
    except urllib.error.HTTPError as e:
        try:
            detail = _json.loads(e.read().decode()).get("error", {})
            detail = detail.get("message") if isinstance(detail, dict) else str(detail)
        except Exception:
            detail = ""
        hint = {401: "API key rejected (wrong or revoked key).",
                403: "Request blocked (key not allowed or network blocked).",
                404: "Model not found - check AI_MODEL.",
                429: "Rate limit or quota reached on the provider."}.get(e.code, "")
        return None, f"{provider} HTTP {e.code}. {hint} {detail or ''}".strip()
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return None, f"Could not reach {provider}: {e}"
    except ValueError as e:
        return None, f"Bad response from {provider}: {e}"


def extract_json(text):
    """Best-effort: pull the first JSON object out of an LLM reply.

    Tolerant of trailing prose after the object and of a reply that was cut off
    mid-object (e.g. when max_tokens is hit): it scans for the matching closing
    brace, and if the object never closes it repairs the fragment (closes an
    open string and balances the braces/brackets) so the usable fields survive
    instead of the whole answer falling back to a generic template."""
    if not text:
        return None
    start = text.find("{")
    if start == -1:
        return None

    # 1) Simple span first (fast path for clean replies).
    end = text.rfind("}")
    if end > start:
        try:
            return _json.loads(text[start:end + 1])
        except ValueError:
            pass

    # 2) Scan for the first balanced object (ignores trailing prose).
    depth, in_str, esc = 0, False, False
    for i in range(start, len(text)):
        c = text[i]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                try:
                    return _json.loads(text[start:i + 1])
                except ValueError:
                    break

    # 3) Truncated reply: repair the fragment and try once more.
    return _repair_json(text[start:])


def _repair_json(frag):
    """Close an unterminated string and balance brackets on a truncated JSON
    fragment, then parse. Best-effort — returns None if it still won't parse."""
    s = frag.rstrip()
    if not s:
        return None
    s = re.sub(r",\s*$", "", s)                 # drop a dangling comma
    if len(re.findall(r'(?<!\\)"', s)) % 2 == 1:  # inside an open string?
        s += '"'
    s += "]" * max(0, s.count("[") - s.count("]"))
    s += "}" * max(0, s.count("{") - s.count("}"))
    try:
        return _json.loads(s)
    except ValueError:
        return None
