"""
app.py
------
Gradio frontend for the DeepSeek OCR App.

This UI does NO OCR itself. It simply:
  1. lets the user pick a file and say whether it's an Image or a PDF,
  2. uploads that file to the FastAPI backend, and
  3. shows the extracted text (or a friendly error message).

Run the backend first (port 8000), then run this with:  python app.py
"""

import mimetypes
import os

import gradio as gr
import requests

# ---------------------------------------------------------------------------
# Configuration (overridable via environment variables)
# ---------------------------------------------------------------------------

# Where the FastAPI backend is running.
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

# How long to wait for the backend. OCR can be slow on CPU and PDFs run page by
# page, so keep this generous.
REQUEST_TIMEOUT = float(os.getenv("FRONTEND_TIMEOUT", "600"))


def extract_text(file_path, file_type):
    """
    Send the uploaded file to the correct backend endpoint.

    Returns a tuple (extracted_text, status_message). The UI wires these to the
    two output boxes, so on success the status box is empty, and on failure the
    text box is empty and the status box explains what went wrong.
    """
    # Basic guard: nothing uploaded yet.
    if not file_path:
        return "", "Please upload a file before clicking 'Extract Text'."

    # Choose the endpoint based on the dropdown selection.
    if file_type == "Image":
        endpoint = f"{BACKEND_URL}/ocr/image"
    else:
        endpoint = f"{BACKEND_URL}/ocr/pdf"

    filename = os.path.basename(file_path)
    # Guess a MIME type from the extension so the backend's validation passes
    # (otherwise requests sends a generic application/octet-stream).
    content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"

    # --- Send the request, handling the common failure modes clearly. ---
    try:
        with open(file_path, "rb") as f:
            files = {"file": (filename, f, content_type)}
            response = requests.post(endpoint, files=files, timeout=REQUEST_TIMEOUT)
    except requests.exceptions.ConnectionError:
        return "", (
            f"Could not reach the backend at {BACKEND_URL}.\n"
            "Is the FastAPI server running? Start it with:\n"
            "    cd backend\n"
            "    uvicorn main:app --reload --host 0.0.0.0 --port 8000"
        )
    except requests.exceptions.Timeout:
        return "", (
            "The request timed out. The file may be large, or the model may "
            "still be loading on the first request. Try again, use a smaller "
            "file, or raise FRONTEND_TIMEOUT / OLLAMA_TIMEOUT."
        )
    except Exception as exc:  # noqa: BLE001 - show any unexpected client error
        return "", f"Unexpected error while sending the file: {exc}"

    # The backend returns helpful messages in a JSON 'detail' field on errors.
    if response.status_code != 200:
        try:
            detail = response.json().get("detail", response.text)
        except Exception:  # noqa: BLE001 - response body wasn't JSON
            detail = response.text
        return "", f"Backend error (HTTP {response.status_code}): {detail}"

    data = response.json()
    text = data.get("extracted_text", "")

    if not text.strip():
        return "", "No text was extracted. The document may be blank or unreadable."

    return text, ""


def build_interface():
    """Build and return the Gradio Blocks UI."""
    with gr.Blocks(title="DeepSeek OCR App") as demo:
        gr.Markdown("# DeepSeek OCR App")
        gr.Markdown(
            "Upload an image or PDF and extract text using **DeepSeek-OCR** "
            "running locally with **Ollama**."
        )

        with gr.Row():
            # Left column: inputs
            with gr.Column(scale=1):
                file_type = gr.Dropdown(
                    choices=["Image", "PDF"],
                    value="Image",
                    label="File type",
                    info="Choose what kind of file you are uploading.",
                )
                file_input = gr.File(
                    label="Upload image or PDF",
                    type="filepath",
                )
                extract_button = gr.Button("Extract Text", variant="primary")

            # Right column: outputs
            with gr.Column(scale=2):
                output_text = gr.Textbox(
                    label="Extracted text",
                    lines=20,
                    placeholder="Extracted text will appear here...",
                )
                error_box = gr.Textbox(
                    label="Status / errors",
                    lines=3,
                    interactive=False,
                    placeholder="Any problems will be shown here...",
                )

        # Wire the button: inputs -> extract_text -> outputs.
        extract_button.click(
            fn=extract_text,
            inputs=[file_input, file_type],
            outputs=[output_text, error_box],
        )

    return demo


if __name__ == "__main__":
    demo = build_interface()
    # 127.0.0.1 keeps the UI private to this machine. Use "0.0.0.0" if you want
    # other devices on your network to reach it. share=False -> no public link.
    demo.launch(server_name="127.0.0.1", server_port=7860, share=False)
