// App.jsx
// Top-level component: owns all state and wires the sidebar, message list, and
// composer together. Flow:
//   1. User attaches a file  -> OCR it on the backend, store the text.
//   2. User sends a message  -> stream a grounded reply from the chat model.

import { useRef, useState } from "react";
import Sidebar from "./components/Sidebar.jsx";
import MessageList from "./components/MessageList.jsx";
import Composer from "./components/Composer.jsx";
import { ocrFile, streamChat } from "./api.js";

// Small helper for unique message ids (works in localhost secure context).
function uid() {
  if (typeof crypto !== "undefined" && crypto.randomUUID) {
    return crypto.randomUUID();
  }
  return `${Date.now()}-${Math.floor(Math.random() * 1e9)}`;
}

export default function App() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");

  // Attached document state.
  const [docText, setDocText] = useState(null);
  const [docName, setDocName] = useState(null);
  const [docStatus, setDocStatus] = useState("none"); // none | processing | ready | error

  // In-flight flags.
  const [attaching, setAttaching] = useState(false);
  const [streaming, setStreaming] = useState(false);

  // Lets the Stop button abort an in-progress chat stream.
  const abortRef = useRef(null);

  function addMessage(msg) {
    const id = uid();
    setMessages((prev) => [...prev, { id, ...msg }]);
    return id;
  }

  function updateMessage(id, updater) {
    setMessages((prev) =>
      prev.map((m) => (m.id === id ? { ...m, ...updater(m) } : m))
    );
  }

  // --- 1) Attach + OCR a file -------------------------------------------
  async function handleAttach(file) {
    setDocName(file.name);
    setDocStatus("processing");
    setAttaching(true);
    try {
      const data = await ocrFile(file);
      const text = data.extracted_text || "";
      setDocText(text);
      setDocStatus(text.trim() ? "ready" : "error");

      const pages = data.total_pages ? ` · ${data.total_pages} page(s)` : "";
      if (text.trim()) {
        addMessage({
          role: "system",
          content: `Processed "${file.name}"${pages} — ${text.length.toLocaleString()} characters extracted. Ask me anything about it.`,
          details: text,
        });
      } else {
        addMessage({
          role: "system",
          content: `Read "${file.name}" but found no text. It may be blank, very low quality, or handwriting that DeepSeek-OCR can't read.`,
        });
      }
    } catch (err) {
      setDocStatus("error");
      setDocText(null);
      addMessage({
        role: "system",
        content: `Could not read "${file.name}": ${err.message}`,
      });
    } finally {
      setAttaching(false);
    }
  }

  function clearDoc() {
    setDocText(null);
    setDocName(null);
    setDocStatus("none");
  }

  // --- 2) Send a message + stream the reply -----------------------------
  async function handleSend(text) {
    if (streaming) return;
    setInput("");

    // Conversation sent to the model = prior user/assistant turns + this one.
    const history = messages
      .filter((m) => m.role === "user" || m.role === "assistant")
      .map((m) => ({ role: m.role, content: m.content }));
    history.push({ role: "user", content: text });

    addMessage({ role: "user", content: text });
    const assistantId = addMessage({ role: "assistant", content: "" });

    setStreaming(true);
    const controller = new AbortController();
    abortRef.current = controller;

    try {
      await streamChat({
        messages: history,
        documentText: docText,
        signal: controller.signal,
        onToken: (chunk) => {
          updateMessage(assistantId, (m) => ({ content: m.content + chunk }));
        },
      });
    } catch (err) {
      if (err.name !== "AbortError") {
        updateMessage(assistantId, (m) => ({
          content: (m.content || "") + `\n\n⚠️ ${err.message}`,
        }));
      }
    } finally {
      setStreaming(false);
      abortRef.current = null;
    }
  }

  function handleStop() {
    abortRef.current?.abort();
  }

  function handleNewChat() {
    abortRef.current?.abort();
    setMessages([]);
    setInput("");
    clearDoc();
  }

  return (
    <div className="app">
      <Sidebar
        onNewChat={handleNewChat}
        docName={docName}
        docStatus={docStatus}
      />
      <main className="main">
        <header className="topbar">
          <span className="topbar-title">DeepSeek OCR Chat</span>
        </header>

        <div className="chat-area">
          <MessageList messages={messages} isStreaming={streaming} />
        </div>

        <Composer
          input={input}
          setInput={setInput}
          onSend={handleSend}
          onAttach={handleAttach}
          onStop={handleStop}
          attaching={attaching}
          streaming={streaming}
          docName={docName}
          onClearDoc={clearDoc}
        />
      </main>
    </div>
  );
}
