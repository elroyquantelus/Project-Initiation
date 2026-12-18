import { useEffect, useState } from 'react';
import { Box, Container, FormControl, InputLabel, MenuItem, Select, Stack, Tab, Tabs, Typography } from '@mui/material';
import ChatWindow from './components/ChatWindow.jsx';
import Dashboard from './components/Dashboard.jsx';
import { askAssistant, getRepos } from './api.js';

let nextId = 1;
const newId = () => nextId++;

export default function App() {
  const [tab, setTab] = useState('chat');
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
    <Container maxWidth="md" sx={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
      <Box component="header" sx={{ pt: 3, pb: 1 }}>
        <Typography variant="h5" component="h1" color="primary" fontWeight={700}>Test Data Assistant</Typography>
        <Typography variant="body2" color="text.secondary">
          Describe the test you need. I pick a verified kit, check it, and can mount it in the test shell.
        </Typography>
        <Stack direction="row" justifyContent="space-between" alignItems="center" flexWrap="wrap" gap={1} sx={{ mt: 1 }}>
          <Tabs value={tab} onChange={(_, v) => setTab(v)} aria-label="Screens">
            <Tab value="chat" label="Chat" />
            <Tab value="dashboard" label="Dashboard" />
          </Tabs>
          {tab === 'chat' && (
            <FormControl size="small" sx={{ minWidth: 220 }}>
              <InputLabel id="mfe-label">MFE</InputLabel>
              <Select labelId="mfe-label" label="MFE" value={repo} onChange={(e) => setRepo(e.target.value)} disabled={busy}>
                {repos.map((r) => <MenuItem key={r.name} value={r.name}>{r.title}</MenuItem>)}
              </Select>
            </FormControl>
          )}
        </Stack>
      </Box>
      {tab === 'chat' ? <ChatWindow messages={messages} busy={busy} onSend={send} suggestions={repos.find((r) => r.name === repo)?.suggestions} /> : <Dashboard />}
    </Container>
  );
}
