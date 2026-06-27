// Composer.jsx
// The bottom input area: attach button (paperclip), auto-growing textarea,
// and a send / stop button. Mirrors the ChatGPT composer.

import { useRef } from "react";

const ACCEPT =
  ".png,.jpg,.jpeg,.bmp,.gif,.tiff,.tif,.webp,.pdf,image/*,application/pdf";

export default function Composer({
  input,
  setInput,
  onSend,
  onAttach,
  onStop,
  attaching,
  streaming,
  docName,
  onClearDoc,
}) {
  const fileRef = useRef(null);
  const textareaRef = useRef(null);

  // Grow the textarea with its content (up to a max set in CSS).
  function handleInput(e) {
    setInput(e.target.value);
    const el = textareaRef.current;
    if (el) {
      el.style.height = "auto";
      el.style.height = Math.min(el.scrollHeight, 200) + "px";
    }
  }

  // Enter sends, Shift+Enter inserts a newline.
  function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submit();
    }
  }

  function submit() {
    if (streaming || attaching) return;
    const text = input.trim();
    if (!text) return;
    onSend(text);
    // Reset the textarea height after sending.
    if (textareaRef.current) textareaRef.current.style.height = "auto";
  }

  function pickFile() {
    fileRef.current?.click();
  }

  function onFileChange(e) {
    const file = e.target.files?.[0];
    if (file) onAttach(file);
    // Reset so selecting the same file again still fires onChange.
    e.target.value = "";
  }

  return (
    <div className="composer-wrap">
      {docName ? (
        <div className="doc-chip">
          <span className="doc-chip-icon">📎</span>
          <span className="doc-chip-name" title={docName}>
            {docName}
          </span>
          <button
            className="doc-chip-x"
            onClick={onClearDoc}
            title="Remove document"
            aria-label="Remove document"
          >
            ×
          </button>
        </div>
      ) : null}

      <div className="composer">
        <input
          ref={fileRef}
          type="file"
          accept={ACCEPT}
          onChange={onFileChange}
          style={{ display: "none" }}
        />
        <button
          className="icon-btn attach-btn"
          onClick={pickFile}
          disabled={attaching}
          title="Attach image or PDF"
          aria-label="Attach image or PDF"
        >
          {attaching ? "…" : "📎"}
        </button>

        <textarea
          ref={textareaRef}
          className="composer-input"
          rows={1}
          placeholder={
            attaching
              ? "Reading your document…"
              : "Message your document…  (Enter to send, Shift+Enter for newline)"
          }
          value={input}
          onChange={handleInput}
          onKeyDown={handleKeyDown}
        />

        {streaming ? (
          <button
            className="icon-btn stop-btn"
            onClick={onStop}
            title="Stop generating"
            aria-label="Stop generating"
          >
            ■
          </button>
        ) : (
          <button
            className="icon-btn send-btn"
            onClick={submit}
            disabled={!input.trim() || attaching}
            title="Send"
            aria-label="Send"
          >
            ↑
          </button>
        )}
      </div>
      <div className="composer-hint">
        DeepSeek-OCR can misread messy handwriting. Verify important details.
      </div>
    </div>
  );
}
