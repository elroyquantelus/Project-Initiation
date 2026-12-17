import { useEffect, useState } from 'react';
import ChatWindow from './components/ChatWindow.jsx';
import { askAssistant, getRepos } from './api.js';

let nextId = 1;
const newId = () => nextId++;

export default function App() {
  const [messages, setMessages] = useState([]);
  const [busy, setBusy] = useState(false);
  const [repo, setRepo] = useState('rate-plan');
  const [repos, setRepos] = useState([{ name: 'rate-plan', title: 'Rate Plan Selection' }]);

  useEffect(() => { getRepos().then(setRepos).catch(() => {}); }, []);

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
      reply = await askAssistant(message, repo);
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
        <label className="repo-pick">MFE:{' '}
          <select value={repo} onChange={(e) => setRepo(e.target.value)} disabled={busy}>
            {repos.map((r) => <option key={r.name} value={r.name}>{r.title}</option>)}
          </select>
        </label>
      </header>
      <ChatWindow messages={messages} busy={busy} onSend={send} repo={repo} />
    </div>
  );
}
