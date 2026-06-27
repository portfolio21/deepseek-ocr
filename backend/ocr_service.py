"""
ocr_service.py
--------------
All logic for talking to the local Ollama server and running OCR with the
DeepSeek-OCR model lives here.

Keeping this isolated from the web layer (main.py) makes it easy to later:
  - swap the model,
  - tweak the prompt,
  - point at a different Ollama host,
  - or add retries / streaming.

Nothing in this file knows anything about FastAPI or HTTP requests coming in
from users -- it only knows how to turn image bytes into text.
"""

import base64
import os

import httpx

# ---------------------------------------------------------------------------
# Configuration
#
# Everything below can be overridden with environment variables, so you never
# have to edit the code to change hosts/models. Sensible local defaults are
# used when the variables are not set.
# ---------------------------------------------------------------------------

# Base address of the local Ollama server.
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

# Ollama's text/vision generation endpoint.
OLLAMA_GENERATE_URL = f"{OLLAMA_BASE_URL}/api/generate"

# The OCR model to use. Pull it first with:  ollama pull deepseek-ocr
OCR_MODEL = os.getenv("OCR_MODEL", "deepseek-ocr:3b")

# How long (seconds) to wait for Ollama. OCR on CPU can be slow, and the very
# first request also has to load the model into memory, so keep this generous.
OLLAMA_TIMEOUT = float(os.getenv("OLLAMA_TIMEOUT", "300"))

# OCR prompt.
#
# IMPORTANT: DeepSeek-OCR is a specialized OCR model, NOT a general
# instruction-following chat model. It works best with its own short PRESET
# prompts and is sensitive to wording/whitespace -- long custom instructions
# can make it return empty or garbled text. Recommended presets:
#   "Free OCR."                                       -> clean plain text (default)
#   "<|grounding|>Convert the document to markdown."  -> keeps layout/tables
#   "<|grounding|>OCR this image."                    -> text with positions
#   "Extract the text in the image."
# Override without editing code by setting the OCR_PROMPT environment variable.
OCR_PROMPT = os.getenv("OCR_PROMPT", "Free OCR.")


class OCRError(Exception):
    """
    Raised when something goes wrong talking to Ollama (connection refused,
    model missing, timeout, bad response, etc.).

    main.py catches this and turns it into a clean HTTP error for the user,
    so the rest of the app never has to deal with raw httpx exceptions.
    """

    pass


def encode_image_to_base64(image_bytes: bytes) -> str:
    """Convert raw image bytes into a base64 string for the Ollama API."""
    return base64.b64encode(image_bytes).decode("utf-8")


def run_ocr_on_image_bytes(image_bytes: bytes, prompt: str = OCR_PROMPT) -> str:
    """
    Send a single image (as raw bytes) to Ollama DeepSeek-OCR and return the
    extracted text.

    Args:
        image_bytes: The image file contents.
        prompt:      The instruction sent to the model. Defaults to OCR_PROMPT,
                     but is a parameter so you can experiment without editing
                     this file.

    Returns:
        The extracted text as a plain string.

    Raises:
        OCRError: For any problem reaching or using the model.
    """
    # Ollama's /api/generate accepts images as a list of base64 strings.
    image_b64 = encode_image_to_base64(image_bytes)

    payload = {
        "model": OCR_MODEL,
        "prompt": prompt,
        "images": [image_b64],
        # stream=False -> Ollama returns the whole answer in one JSON object
        # instead of a stream of tokens, which is much simpler to handle.
        "stream": False,
    }

    try:
        response = httpx.post(OLLAMA_GENERATE_URL, json=payload, timeout=OLLAMA_TIMEOUT)
    except httpx.ConnectError as exc:
        raise OCRError(
            f"Could not connect to Ollama at {OLLAMA_BASE_URL}. "
            "Make sure Ollama is installed and running (run 'ollama serve' "
            "or open the Ollama app)."
        ) from exc
    except httpx.TimeoutException as exc:
        raise OCRError(
            "The OCR request to Ollama timed out. The image may be very large, "
            "or the model may still be loading on the first request. Try again, "
            "use a smaller image, or increase OLLAMA_TIMEOUT."
        ) from exc

    # A 404 from /api/generate almost always means the model name is wrong or
    # the model has not been pulled yet -- give a precise, actionable message.
    if response.status_code == 404:
        raise OCRError(
            f"Model '{OCR_MODEL}' was not found in Ollama. "
            f"Pull it first with:  ollama pull {OCR_MODEL}"
        )

    if response.status_code != 200:
        raise OCRError(
            f"Ollama returned HTTP {response.status_code}: {response.text}"
        )

    data = response.json()

    # Ollama reports model-side problems in an 'error' field even on HTTP 200.
    if "error" in data:
        raise OCRError(f"Ollama error: {data['error']}")

    # The generated text lives in the 'response' field.
    return data.get("response", "").strip()
