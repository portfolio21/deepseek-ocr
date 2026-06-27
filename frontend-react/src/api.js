// api.js
// -------
// All calls to the FastAPI backend live here, so the React components never
// talk to the network directly.

// Backend base URL. Override by creating a .env with VITE_API_BASE=...
export const API_BASE =
  import.meta.env.VITE_API_BASE || "http://localhost:8000";

// File extensions we treat as images (everything else with a known type is
// sent to the image endpoint; .pdf goes to the PDF endpoint).
const IMAGE_EXTENSIONS = [
  ".png",
  ".jpg",
  ".jpeg",
  ".bmp",
  ".gif",
  ".tiff",
  ".tif",
  ".webp",
];

/** Decide which endpoint a file should go to, based on its extension. */
export function detectKind(filename) {
  const lower = (filename || "").toLowerCase();
  if (lower.endsWith(".pdf")) return "pdf";
  if (IMAGE_EXTENSIONS.some((ext) => lower.endsWith(ext))) return "image";
  return "unknown";
}

/**
 * Upload a file and run OCR on it.
 * Returns the backend JSON ({ extracted_text, total_pages?, ... }).
 * Throws an Error with a readable message on failure.
 */
export async function ocrFile(file) {
  const kind = detectKind(file.name);
  if (kind === "unknown") {
    throw new Error(
      "Unsupported file type. Upload an image (png, jpg, ...) or a PDF."
    );
  }
  const endpoint = kind === "pdf" ? "/ocr/pdf" : "/ocr/image";

  const form = new FormData();
  // The browser sets the filename + content type from the File object, so the
  // backend's extension/type validation passes.
  form.append("file", file);

  const res = await fetch(`${API_BASE}${endpoint}`, {
    method: "POST",
    body: form,
  });

  if (!res.ok) {
    throw new Error(await readError(res));
  }
  return res.json();
}

/**
 * Stream a chat reply from the backend.
 * Calls onToken(textChunk) for each chunk as it arrives.
 *
 * @param {Object}   opts
 * @param {Array}    opts.messages       [{role, content}, ...] conversation so far
 * @param {?string}  opts.documentText   OCR'd text to ground answers in
 * @param {Function} opts.onToken        called with each text chunk
 * @param {?AbortSignal} opts.signal     to cancel the stream (Stop button)
 */
export async function streamChat({ messages, documentText, onToken, signal }) {
  const res = await fetch(`${API_BASE}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ messages, document_text: documentText ?? null }),
    signal,
  });

  if (!res.ok) {
    throw new Error(await readError(res));
  }
  if (!res.body) {
    // Extremely old browsers; fall back to a single non-streamed read.
    onToken(await res.text());
    return;
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  // Read the response body chunk by chunk. TextDecoder({stream:true}) safely
  // handles multi-byte UTF-8 characters that get split across chunks.
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    const text = decoder.decode(value, { stream: true });
    if (text) onToken(text);
  }
}

/** Pull a human-readable message out of a non-OK response. */
async function readError(res) {
  try {
    const data = await res.json();
    return data.detail || JSON.stringify(data);
  } catch {
    try {
      return (await res.text()) || `Request failed (HTTP ${res.status})`;
    } catch {
      return `Request failed (HTTP ${res.status})`;
    }
  }
}
