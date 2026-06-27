// Sidebar.jsx
// Left rail, ChatGPT-style: a "New chat" button, the currently attached
// document's status, and a small footer.

function statusLabel(status) {
  switch (status) {
    case "processing":
      return "Reading document…";
    case "ready":
      return "Ready — ask away";
    case "error":
      return "Failed to read";
    default:
      return "";
  }
}

export default function Sidebar({ onNewChat, docName, docStatus }) {
  return (
    <aside className="sidebar">
      <button className="new-chat-btn" onClick={onNewChat}>
        <span className="plus">+</span> New chat
      </button>

      <div className="sidebar-section">
        <div className="sidebar-heading">Document</div>
        {docName ? (
          <div className={`doc-card doc-${docStatus}`}>
            <div className="doc-icon">📄</div>
            <div className="doc-meta">
              <div className="doc-name" title={docName}>
                {docName}
              </div>
              <div className="doc-status">{statusLabel(docStatus)}</div>
            </div>
          </div>
        ) : (
          <div className="doc-empty">
            No document yet. Attach an image or PDF below to start.
          </div>
        )}
      </div>

      <div className="sidebar-footer">
        <div>DeepSeek-OCR · local</div>
        <div className="muted">Runs entirely on your machine via Ollama</div>
      </div>
    </aside>
  );
}
