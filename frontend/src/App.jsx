import { useState } from 'react';
import ChatWindow from './components/ChatWindow.jsx';
import { askAssistant } from './api.js';

let nextId = 1;
const newId = () => nextId++;

export default function App() {
  const [messages, setMessages] = useState([]);
  const [busy, setBusy] = useState(false);

  async function send(text) {
    const message = text.trim();
    if (!message || busy) return;
    const pendingId = newId();
    setMessages((m) => [
      ...m,
      { id: newId(), role: 'user', kind: 'text', text: message },
      { id: pendingId, role: 'assistant', kind: 'pending' },
    ]);
    setBusy(true);
    let reply;
    try {
      reply = await askAssistant(message);
    } catch (err) {
      reply = { status: 'error', message: err.message };
    }
    setMessages((m) => m.map((x) => (x.id === pendingId ? { ...x, ...reply, kind: reply.status } : x)));
    setBusy(false);
  }

  return (
    <div className="app">
      <header className="app-header">
        <h1>Test Data Assistant</h1>
        <p>Describe the test you need. I pick a verified kit, check it, and can mount it in the test shell.</p>
      </header>
      <ChatWindow messages={messages} busy={busy} onSend={send} />
    </div>
  );
}
