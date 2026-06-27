"""
main.py
-------
FastAPI application that exposes OCR endpoints backed by Ollama DeepSeek-OCR.

Endpoints
    GET  /            -> health check ("DeepSeek OCR API is running")
    POST /ocr/image   -> OCR a single uploaded image
    POST /ocr/pdf     -> OCR every page of an uploaded PDF

Design notes
    * This file is the "web layer" only. The actual OCR logic lives in
      ocr_service.py and PDF handling in pdf_utils.py, so this stays small and
      easy to extend (add auth, new endpoints, batch upload, etc.).
    * Endpoints are defined with plain `def` (not `async def`). FastAPI runs
      these in a worker threadpool automatically, so the slow, blocking work
      (calling Ollama, rendering PDFs) does not freeze the server -- and the
      code stays simple, with no async/await to get wrong.
    * Uploaded files are streamed to a securely-created temporary file and are
      always deleted afterwards (even on error) via the `temporary_upload`
      context manager.
"""

import contextlib
import os
import tempfile
from typing import List, Optional

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from chat_service import CHAT_MODEL, stream_chat
from ocr_service import OCR_MODEL, OCRError, run_ocr_on_image_bytes
from pdf_utils import (
    PDFConversionError,
    convert_pdf_to_images,
    pil_image_to_png_bytes,
)

app = FastAPI(title="DeepSeek OCR API", version="1.0.0")

# Allow the Gradio frontend (or any other client) to call this API.
# For a local app this is safe; tighten allow_origins for public deployments.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Accepted file extensions for basic upload validation.
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tiff", ".tif", ".webp"}
PDF_EXTENSIONS = {".pdf"}

# Read uploads from disk in 1 MB chunks so a huge file never has to sit fully
# in memory just to be saved.
CHUNK_SIZE = 1024 * 1024


def _extension(filename: str) -> str:
    """Return the lowercase file extension (including the dot), or ''."""
    return os.path.splitext(filename or "")[1].lower()


@contextlib.contextmanager
def temporary_upload(upload: UploadFile, suffix: str):
    """
    Save an uploaded file to a securely-created temp file and GUARANTEE it is
    deleted afterwards -- even if processing raises an error.

    Yields the path to the temp file.

    tempfile.mkstemp creates the file with a random, non-guessable name and
    safe permissions, which avoids the classic insecure /tmp pitfalls.
    """
    fd, path = tempfile.mkstemp(suffix=suffix)
    try:
        # Stream the upload to disk in chunks (memory-friendly for big files).
        with os.fdopen(fd, "wb") as tmp:
            while True:
                chunk = upload.file.read(CHUNK_SIZE)
                if not chunk:
                    break
                tmp.write(chunk)
        yield path
    finally:
        # Clean up no matter what happened above.
        try:
            os.remove(path)
        except OSError:
            pass


# --- Request models for the chat endpoint ---


class ChatMessageIn(BaseModel):
    """One turn in the conversation. role is 'user' or 'assistant'."""

    role: str
    content: str


class ChatRequest(BaseModel):
    """
    The full chat request from the frontend: the conversation so far plus the
    OCR'd document text to ground the answers in (optional -> plain chat).
    """

    messages: List[ChatMessageIn]
    document_text: Optional[str] = None


@app.get("/")
def root():
    """Simple health check so you can confirm the API is up."""
    return {
        "message": "DeepSeek OCR API is running",
        "ocr_model": OCR_MODEL,
        "chat_model": CHAT_MODEL,
    }


@app.post("/ocr/image")
def ocr_image(file: UploadFile = File(...)):
    """
    Accept an image upload, run OCR with DeepSeek-OCR, and return the text.

    Response JSON:
        { "filename": ..., "model": ..., "extracted_text": ... }
    """
    # 1) Validate the file type (by extension, falling back to content type).
    ext = _extension(file.filename)
    is_image = ext in IMAGE_EXTENSIONS or (file.content_type or "").startswith("image/")
    if not is_image:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported file type '{ext or file.content_type}'. "
                "Please upload an image (png, jpg, jpeg, bmp, gif, tiff, webp)."
            ),
        )

    # 2) Save to a temp file, run OCR, and always clean up.
    with temporary_upload(file, suffix=ext or ".png") as tmp_path:
        if os.path.getsize(tmp_path) == 0:
            raise HTTPException(status_code=400, detail="The uploaded file is empty.")

        with open(tmp_path, "rb") as f:
            image_bytes = f.read()

        try:
            text = run_ocr_on_image_bytes(image_bytes)
        except OCRError as exc:
            # 502 Bad Gateway: we failed talking to the upstream model server.
            raise HTTPException(status_code=502, detail=str(exc))

    return {
        "filename": file.filename,
        "model": OCR_MODEL,
        "extracted_text": text,
    }


@app.post("/ocr/pdf")
def ocr_pdf(file: UploadFile = File(...)):
    """
    Accept a PDF upload, OCR each page, and return combined + per-page text.

    Response JSON:
        {
          "filename": ...,
          "model": ...,
          "total_pages": <int>,
          "extracted_text": "--- Page 1 ---\\n...\\n\\n--- Page 2 ---\\n...",
          "page_results": [ {"page": 1, "text": "..."}, ... ]
        }
    """
    # 1) Validate the file type.
    ext = _extension(file.filename)
    is_pdf = ext in PDF_EXTENSIONS or (file.content_type == "application/pdf")
    if not is_pdf:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported file type '{ext or file.content_type}'. "
                "Please upload a .pdf file."
            ),
        )

    # 2) Save to a temp file, convert + OCR, and always clean up.
    with temporary_upload(file, suffix=".pdf") as tmp_path:
        if os.path.getsize(tmp_path) == 0:
            raise HTTPException(status_code=400, detail="The uploaded file is empty.")

        # 2a) Turn each PDF page into an image.
        try:
            images = convert_pdf_to_images(tmp_path)
        except PDFConversionError as exc:
            raise HTTPException(status_code=500, detail=str(exc))

        if not images:
            raise HTTPException(
                status_code=400, detail="The PDF appears to have no pages."
            )

        # 2b) Run OCR on each page and collect the results.
        page_results = []
        combined_parts = []
        try:
            for index, image in enumerate(images, start=1):
                png_bytes = pil_image_to_png_bytes(image)
                page_text = run_ocr_on_image_bytes(png_bytes)
                page_results.append({"page": index, "text": page_text})
                # Combine page by page with a clear separator for readability.
                combined_parts.append(f"--- Page {index} ---\n{page_text}")
        except OCRError as exc:
            raise HTTPException(status_code=502, detail=str(exc))

    combined_text = "\n\n".join(combined_parts)

    return {
        "filename": file.filename,
        "model": OCR_MODEL,
        "total_pages": len(images),
        "extracted_text": combined_text,
        "page_results": page_results,
    }


@app.post("/chat")
def chat(req: ChatRequest):
    """
    Chat about an uploaded document.

    The frontend sends the whole conversation plus the previously-extracted
    document text. We stream the chat model's reply back token-by-token as
    plain text (media_type text/plain), which the React UI reads incrementally
    to get the ChatGPT-style "typing" effect.
    """
    generator = stream_chat(req.messages, req.document_text)
    return StreamingResponse(generator, media_type="text/plain; charset=utf-8")
