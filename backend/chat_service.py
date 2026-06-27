"""
chat_service.py
---------------
Logic for "chatting with a document".

DeepSeek-OCR can only *extract* text -- it cannot answer questions. So this
module talks to a separate, general-purpose **chat model** in Ollama (default
'llama3.2') via the /api/chat endpoint, giving it the OCR'd document text as
context so the model can answer questions about it.

Kept separate from ocr_service.py so the two responsibilities (read text vs.
reason about text) stay independent and either model can be swapped freely.
"""

import json
import os

import httpx

# ---------------------------------------------------------------------------
# Configuration (overridable via environment variables)
# ---------------------------------------------------------------------------

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_CHAT_URL = f"{OLLAMA_BASE_URL}/api/chat"

# A general chat model (NOT the OCR model). Pull it with:  ollama pull llama3.2
# Good alternatives: qwen2.5:3b, llama3.1, mistral, phi3.
CHAT_MODEL = os.getenv("CHAT_MODEL", "llama3.2")

# How long to wait for the chat model (seconds).
CHAT_TIMEOUT = float(os.getenv("CHAT_TIMEOUT", "300"))

# Safety cap on how much document text we stuff into the prompt, so a huge PDF
# doesn't blow past the model's context window. Characters, not tokens.
MAX_DOC_CHARS = int(os.getenv("MAX_DOC_CHARS", "24000"))

# System prompt used when a document is attached.
SYSTEM_PROMPT_WITH_DOC = (
    "You are a helpful assistant. The user uploaded a document whose text was "
    "extracted with OCR and is provided below between triple backticks. Answer "
    "the user's questions using this document as the source of truth. If the "
    "answer is not contained in the document, say so plainly instead of "
    "guessing. Keep answers concise unless asked for detail.\n\n"
    "Document:\n```\n{document}\n```"
)

# System prompt used for a plain chat with no document attached.
SYSTEM_PROMPT_NO_DOC = "You are a helpful assistant."


def build_messages(messages, document_text=None):
    """
    Turn the incoming conversation into the message list Ollama expects,
    prepending a system message that injects the document text (if any).

    `messages` is a list of objects with `.role` and `.content` (Pydantic
    models from main.py, or any object exposing those attributes).
    """
    if document_text and document_text.strip():
        doc = document_text.strip()
        if len(doc) > MAX_DOC_CHARS:
            # Truncate overly long documents and tell the model we did so.
            doc = doc[:MAX_DOC_CHARS] + "\n\n[Document truncated due to length.]"
        system_content = SYSTEM_PROMPT_WITH_DOC.format(document=doc)
    else:
        system_content = SYSTEM_PROMPT_NO_DOC

    out = [{"role": "system", "content": system_content}]
    for m in messages:
        out.append({"role": m.role, "content": m.content})
    return out


def stream_chat(messages, document_text=None):
    """
    Generator that yields the assistant's reply as text chunks, streamed from
    Ollama's /api/chat.

    Errors are yielded as readable text (prefixed with a warning sign) rather
    than raised, because once an HTTP stream has started we can no longer change
    the status code -- so surfacing the problem inside the stream is the
    cleanest way for the chat UI to show it.
    """
    payload = {
        "model": CHAT_MODEL,
        "messages": build_messages(messages, document_text),
        "stream": True,
    }

    try:
        with httpx.stream(
            "POST", OLLAMA_CHAT_URL, json=payload, timeout=CHAT_TIMEOUT
        ) as response:
            # Model not pulled / wrong name.
            if response.status_code == 404:
                yield (
                    f"⚠️ Chat model '{CHAT_MODEL}' was not found in Ollama. "
                    f"Pull it first with:  ollama pull {CHAT_MODEL}"
                )
                return
            if response.status_code != 200:
                body = response.read().decode("utf-8", "replace")
                yield f"⚠️ Ollama returned HTTP {response.status_code}: {body}"
                return

            # Ollama streams one JSON object per line (NDJSON). Each line carries
            # a small piece of the answer in message.content.
            for line in response.iter_lines():
                if not line:
                    continue
                try:
                    data = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if "error" in data:
                    yield f"\n⚠️ Ollama error: {data['error']}"
                    return
                content = data.get("message", {}).get("content", "")
                if content:
                    yield content
                if data.get("done"):
                    return

    except httpx.ConnectError:
        yield (
            f"⚠️ Could not connect to Ollama at {OLLAMA_BASE_URL}. "
            "Make sure Ollama is installed and running."
        )
    except httpx.TimeoutException:
        yield (
            "⚠️ The chat request timed out. Try a smaller document, a "
            "shorter question, or a faster/smaller chat model."
        )
