// MessageList.jsx
// Renders the conversation. Three message roles are supported:
//   user      -> right-aligned bubble
//   assistant -> left-aligned plain text (ChatGPT style)
//   system    -> centered note (e.g. "document processed"), with an optional
//                collapsible <details> showing the full extracted OCR text.

import { useEffect, useRef } from "react";

function Avatar({ role }) {
  const label = role === "assistant" ? "AI" : "You";
  return <div className={`avatar avatar-${role}`}>{label}</div>;
}

function Message({ message, isStreaming }) {
  const { role, content, details } = message;

  if (role === "system") {
    return (
      <div className="msg-system">
        <div className="system-bubble">
          <div>{content}</div>
          {details ? (
            <details className="ocr-details">
              <summary>View extracted text</summary>
              <pre>{details}</pre>
            </details>
          ) : null}
        </div>
      </div>
    );
  }

  // Show a blinking caret on the assistant message while it is still streaming
  // and hasn't produced any text yet.
  const showTyping = role === "assistant" && isStreaming && !content;

  return (
    <div className={`msg-row msg-${role}`}>
      <Avatar role={role} />
      <div className="msg-content">
        {showTyping ? (
          <span className="typing">
            <span></span>
            <span></span>
            <span></span>
          </span>
        ) : (
          <div className="bubble">{content}</div>
        )}
      </div>
    </div>
  );
}

export default function MessageList({ messages, isStreaming }) {
  const bottomRef = useRef(null);

  // Auto-scroll to the newest content whenever messages change.
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  if (messages.length === 0) {
    return (
      <div className="empty-state">
        <h1>Chat with your document</h1>
        <p>
          Attach an image or PDF below. It's read with DeepSeek-OCR, then you
          can ask questions about its contents.
        </p>
      </div>
    );
  }

  return (
    <div className="messages">
      {messages.map((m, i) => (
        <Message
          key={m.id}
          message={m}
          // Only the last message can be the one currently streaming.
          isStreaming={isStreaming && i === messages.length - 1}
        />
      ))}
      <div ref={bottomRef} />
    </div>
  );
}
