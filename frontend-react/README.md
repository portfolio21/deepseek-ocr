# DeepSeek OCR Chat — React frontend

A ChatGPT-style web UI for the DeepSeek OCR App. Attach an image or PDF, it's
read with **DeepSeek-OCR**, and then you can **chat** with its contents — the
answers come from a local **chat model** in Ollama, grounded in the extracted
text and streamed token-by-token.

This is an alternative to the simple Gradio frontend in `../frontend/`.

## How it works

```
You ─► React UI (5173) ─► FastAPI (8000) ─► Ollama (11434)
                              │                 ├─ deepseek-ocr  (reads the file)
                              │                 └─ llama3.2       (answers questions)
   1. Attach file  ──────────┘  POST /ocr/image | /ocr/pdf  ── extracted text
   2. Send message ─────────────  POST /chat (streamed)     ── grounded answer
```

## Prerequisites

- **Node.js 18+** and npm (check with `node -v`)
- The **FastAPI backend** running (see the main README) on port 8000
- Ollama running with **two** models pulled:
  ```bash
  ollama pull deepseek-ocr:3b   # extracts text from images/PDFs
  ollama pull llama3.2          # answers your questions (the chat model)
  ```
  > Don't want `llama3.2`? Use any chat model you have and start the backend
  > with `CHAT_MODEL=<name>` (e.g. `qwen2.5:3b`, `mistral`, `phi3`).

## Setup & run

```bash
cd frontend-react
npm install
npm run dev
```

Then open the URL Vite prints — **http://localhost:5173**.

To build a production bundle:

```bash
npm run build      # outputs to dist/
npm run preview    # serve the built bundle locally
```

## Configuration

By default the UI calls the backend at `http://localhost:8000`. To change that,
copy `.env.example` to `.env` and set:

```
VITE_API_BASE=http://localhost:8000
```

## Usage

1. Click the **📎** button and pick an image or PDF. The file type is detected
   automatically (`.pdf` → PDF endpoint, image extensions → image endpoint).
2. Wait for the "Processed …" note. Expand **View extracted text** to see the
   raw OCR output.
3. Ask questions in the box ("What's the total?", "Summarize this", "List the
   dates"). Answers stream in like ChatGPT. Use **■** to stop generation.
4. **New chat** clears the conversation and the attached document.

## Notes & limits

- DeepSeek-OCR is built for **printed** documents; messy handwriting may read
  poorly or not at all — answers can only be as good as the extracted text.
- Very long documents are truncated before being sent to the chat model
  (configurable on the backend via `MAX_DOC_CHARS`) to fit its context window.
- Assistant replies are rendered as plain text. To get rich Markdown (tables,
  bold, code blocks), add `react-markdown` and render `message.content` with it.
