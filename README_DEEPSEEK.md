# DeepSeek OCR App

A simple, fully **local** OCR system. Upload an image or PDF, and the app
extracts the text using the **DeepSeek-OCR** model running through **Ollama**
on your own machine. Nothing is sent to any cloud service.

- **Backend:** FastAPI (REST API)
- **Frontend:** Gradio (web UI)
- **OCR engine:** DeepSeek-OCR via the local Ollama API
- **PDF support:** each page is rendered to an image with `pdf2image` + Poppler

---

## 1. Project overview

```
You ──► Gradio UI (port 7860) ──HTTP──► FastAPI (port 8000) ──HTTP──► Ollama (port 11434) ──► DeepSeek-OCR
```

1. You pick a file and choose **Image** or **PDF** in the Gradio interface.
2. Gradio uploads the file to the FastAPI backend.
3. The backend converts the image (or each PDF page) to base64 and sends it to
   the local Ollama server running DeepSeek-OCR.
4. The extracted text comes back and is displayed in the UI.

The project is split into small, single-responsibility files so it is easy to
read and easy to extend later.

---

## 2. Features

- Upload an **image** (`png, jpg, jpeg, bmp, gif, tiff, webp`) and extract text.
- Upload a **PDF** — every page is OCR'd and the text is combined page by page:
  ```
  --- Page 1 ---
  ...text...

  --- Page 2 ---
  ...text...
  ```
- A strong OCR prompt that preserves headings, paragraphs, line breaks, tables,
  numbers, dates, currency, and describes signatures/stamps — no summarizing.
- Clean REST API you can call from anything (not just the Gradio UI).
- Robust error handling and file-type validation.
- 100% local and private — **no OpenAI / cloud OCR**, only the local Ollama API.
- Configurable (model, host, timeout, DPI) via environment variables — no code
  edits required.

---

## 3. Requirements

- **Python 3.9+**
- **Ollama** installed and running locally
- The **`deepseek-ocr`** model pulled into Ollama
- **Poppler** installed (only needed for PDF support — `pdf2image` uses it)
- Pip packages listed in `backend/requirements.txt` and `frontend/requirements.txt`

### Project structure

```
deepseek-ocr-app/
│
├── backend/
│   ├── main.py            # FastAPI app + endpoints (web layer)
│   ├── ocr_service.py     # Talks to Ollama / DeepSeek-OCR (extracts text)
│   ├── chat_service.py    # Talks to Ollama chat model (answers questions)
│   ├── pdf_utils.py       # PDF -> images (pdf2image + Poppler)
│   └── requirements.txt
│
├── frontend/              # Simple Gradio UI (upload -> extracted text)
│   ├── app.py
│   └── requirements.txt
│
├── frontend-react/        # ChatGPT-style React UI (chat with your document)
│   ├── src/
│   ├── package.json
│   └── README.md          # React-specific setup & run instructions
│
├── README.md
└── .gitignore
```

---

## 4. Installation steps

> **Tip:** Use a separate virtual environment for the backend and the frontend
> (or one shared environment) so dependencies stay clean.

```bash
# 1. Get the project and enter it
cd deepseek-ocr-app

# 2. (Recommended) create and activate a virtual environment
python -m venv .venv

# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# Windows (cmd):
# .venv\Scripts\activate.bat
# macOS / Linux:
# source .venv/bin/activate
```

Then install dependencies (see sections 7 and 8).

You also need **Ollama** (section 5), the **DeepSeek-OCR model** (section 6),
and **Poppler** for PDFs:

| OS       | Install Poppler |
|----------|-----------------|
| Windows  | Download a build from the [poppler-windows releases](https://github.com/oschwartz10612/poppler-windows/releases), unzip to e.g. `C:\poppler`, then either add `C:\poppler\Library\bin` to your PATH **or** set `POPPLER_PATH` (see section 10). |
| macOS    | `brew install poppler` |
| Linux    | `sudo apt-get install poppler-utils` (Debian/Ubuntu) |

---

## 5. How to install Ollama

1. Download Ollama for your OS from **https://ollama.com/download** and install it.
2. Start it:
   - **Windows / macOS:** launch the **Ollama** app (it runs in the background).
   - **Linux / any OS from a terminal:** run `ollama serve`.
3. Verify it's running — this should return JSON, not a connection error:
   ```bash
   curl http://localhost:11434/api/tags
   ```

Ollama listens on **http://localhost:11434** by default, which is exactly what
this app expects.

---

## 6. How to pull DeepSeek-OCR

Pull the model once (this downloads it locally):

```bash
ollama pull deepseek-ocr
```

Confirm it's installed:

```bash
ollama list
```

> **If `deepseek-ocr` is not found in the registry:** the exact tag can vary.
> Run `ollama list` to see what you have, search the model library at
> https://ollama.com/library, and if needed set a different name via the
> `OCR_MODEL` environment variable (see section 10) instead of editing code.

---

## 7. How to run the FastAPI backend

Open a terminal:

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Check it works:

- Open **http://localhost:8000** → you should see
  `{"message":"DeepSeek OCR API is running"}`
- Open **http://localhost:8000/docs** → interactive Swagger UI where you can try
  the `/ocr/image` and `/ocr/pdf` endpoints directly.

Leave this terminal running.

---

## 8. How to run the Gradio frontend

Open a **second** terminal (keep the backend running in the first):

```bash
cd frontend
pip install -r requirements.txt
python app.py
```

Then open the URL it prints, which is **http://127.0.0.1:7860**.

### Optional: ChatGPT-style React frontend (chat with your document)

There's a second, richer frontend in `frontend-react/` that looks like ChatGPT:
attach an image/PDF, it's OCR'd, then you **chat** with its contents (answers
stream in live). This needs **Node.js 18+** and a **chat model** in Ollama:

```bash
ollama pull llama3.2          # the chat model that answers your questions

cd frontend-react
npm install
npm run dev                   # opens http://localhost:5173
```

The backend exposes a `POST /chat` endpoint (server-sent token stream) used by
this UI. See [frontend-react/README.md](frontend-react/README.md) for details.
Use a different chat model by starting the backend with `CHAT_MODEL=<name>`.

---

## 9. Example usage

### Using the UI
1. Make sure Ollama is running and the backend + frontend are started.
2. In the Gradio page, set **File type** to `Image` or `PDF`.
3. Upload your file and click **Extract Text**.
4. The transcribed text appears on the right (with a copy button). Any problem
   appears in the **Status / errors** box.

### Calling the API directly (no UI)

Image:
```bash
curl -X POST http://localhost:8000/ocr/image \
  -F "file=@/path/to/receipt.png"
```

PDF:
```bash
curl -X POST http://localhost:8000/ocr/pdf \
  -F "file=@/path/to/document.pdf"
```

Example PDF response:
```json
{
  "filename": "document.pdf",
  "model": "deepseek-ocr",
  "total_pages": 2,
  "extracted_text": "--- Page 1 ---\nInvoice #1042 ...\n\n--- Page 2 ---\nTerms ...",
  "page_results": [
    { "page": 1, "text": "Invoice #1042 ..." },
    { "page": 2, "text": "Terms ..." }
  ]
}
```

---

## 10. Troubleshooting

### Configuration (environment variables)
You can change behavior without editing code. Set these **before** starting the
server they apply to.

| Variable          | Applies to | Default                  | Purpose |
|-------------------|-----------|--------------------------|---------|
| `OLLAMA_BASE_URL` | backend   | `http://localhost:11434` | Where Ollama is. |
| `OCR_MODEL`       | backend   | `deepseek-ocr:3b`        | Which Ollama model to use. |
| `OCR_PROMPT`      | backend   | `Free OCR.`              | Instruction sent to the model. Use a DeepSeek-OCR preset (see below). |
| `OLLAMA_TIMEOUT`  | backend   | `300`                    | Seconds to wait for Ollama. |
| `PDF_DPI`         | backend   | `200`                    | PDF render resolution (higher = sharper/slower). |
| `POPPLER_PATH`    | backend   | *(unset)*                | Path to Poppler's `bin` folder (Windows). |
| `BACKEND_URL`     | frontend  | `http://localhost:8000`  | Where the FastAPI backend is. |
| `FRONTEND_TIMEOUT`| frontend  | `600`                    | Seconds the UI waits for the backend. |

Example (Windows PowerShell):
```powershell
$env:OCR_MODEL = "deepseek-ocr"
$env:POPPLER_PATH = "C:\poppler\Library\bin"
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Example (macOS / Linux):
```bash
export OLLAMA_TIMEOUT=600
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Ollama not running
**Symptom:** `Could not connect to Ollama ...` / connection refused.
- Start the Ollama app, or run `ollama serve` in a terminal.
- Verify: `curl http://localhost:11434/api/tags` returns JSON.
- If Ollama runs on another host/port, set `OLLAMA_BASE_URL`.

### DeepSeek-OCR model not found
**Symptom:** `Model 'deepseek-ocr' was not found in Ollama` (HTTP 404).
- Pull it: `ollama pull deepseek-ocr`.
- List what you have: `ollama list`.
- If your tag differs, start the backend with `OCR_MODEL=<your-model-name>`.

### No text extracted / empty or garbled output
**Symptom:** "No text was extracted", or the result is empty/nonsense even though
the image clearly has text.
- **Use a preset prompt.** DeepSeek-OCR is a specialized OCR model, not a chat
  model. It is sensitive to wording and works best with its built-in prompts.
  The default is now `Free OCR.`. If results are poor, try a different preset
  via the `OCR_PROMPT` env var:
  - `Free OCR.` — clean plain text (best default)
  - `<|grounding|>Convert the document to markdown.` — keeps headings/tables
  - `<|grounding|>OCR this image.` — text with positions
  Long custom instructions ("Extract all text, preserve headings, ...") often
  make this model return empty or broken output — avoid them.
- **Test the model directly** (isolates the model from the app):
  ```
  ollama run deepseek-ocr:3b "Free OCR. C:\path\to\your\image.png"
  ```
  If this prints nothing useful either, it's the model/image, not the app.
- **Confirm the pipeline with printed text first.** Try a clean screenshot of
  printed text. If that works but your image doesn't, see handwriting below.
- **Handwriting is hard.** DeepSeek-OCR is trained mainly on *printed* documents.
  Messy or stylized handwriting (and tricks like `$` used for `S`) may not be
  recognized well — or at all — regardless of the prompt. For handwriting you
  may need a dedicated handwriting (HTR) model or a cloud OCR service.
- **Try higher resolution** for small/faint text (raise `PDF_DPI`, or upload a
  larger, sharper image).

### PDF conversion errors
**Symptom:** `Failed to convert the PDF to images ... poppler ...`.
- Poppler is not installed or not on PATH. Install it (section 4).
- **Windows:** set `POPPLER_PATH` to the unzipped `...\Library\bin` folder.
- Verify Poppler is reachable: `pdftoppm -h` should print help text.
- Make sure the file really is a valid, non-corrupt PDF.

### Large file timeout
**Symptom:** the UI shows a timeout, or the request hangs for a long time.
- OCR is compute-heavy; the **first** request is slowest (the model loads).
- Increase timeouts: `OLLAMA_TIMEOUT` (backend) and `FRONTEND_TIMEOUT` (frontend).
- Lower `PDF_DPI` (e.g. `150`) to speed up large PDFs.
- Split very large PDFs, or run Ollama on a machine with a GPU for big speedups.

---

## 11. Future improvements

- **Docker support** — `Dockerfile` + `docker-compose` for backend, frontend,
  and Ollama in one command.
- **Authentication** — API keys / login before OCR is allowed.
- **Batch OCR** — upload and process many files at once.
- **Export options** — download results as **TXT, CSV, DOCX, and PDF**.
- **OCR confidence scoring** — per-page / per-field confidence indicators.
- **Database storage** — persist documents and extracted text (e.g. SQLite /
  PostgreSQL) with search and history.

---

### Notes
- Endpoints are intentionally simple and decoupled (`main.py` web layer,
  `ocr_service.py` model layer, `pdf_utils.py` PDF layer) so new features slot
  in without rewrites.
- This app uses **only** the local Ollama API. It never calls OpenAI or any
  cloud OCR service.
```
