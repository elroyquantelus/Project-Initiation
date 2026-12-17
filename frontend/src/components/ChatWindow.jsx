import { Box, Chip, Stack, Typography } from '@mui/material';
import MessageList from './MessageList.jsx';
import ChatInput from './ChatInput.jsx';

const SUGGESTIONS = {
  'rate-plan': [
    'Mobility activation in Ontario for a regular customer',
    'Streaming activation in BC, regular customer, dealer channel',
  ],
  addons: [
    'Koodo wireline add-ons in Ontario',
    'Telus mobility add-ons on the DL channel, as a renewal',
  ],
};

export default function ChatWindow({ messages, busy, onSend, repo = 'rate-plan' }) {
  return (
    <Box component="main" sx={{ flex: 1, display: 'flex', flexDirection: 'column', minHeight: 0 }}>
      {messages.length === 0 ? (
        <Box component="section" aria-label="Suggestions" sx={{ flex: 1, py: 3 }}>
          <Typography color="text.secondary" sx={{ mb: 1.5 }}>Try one of these:</Typography>
          <Stack alignItems="flex-start" gap={1}>
            {(SUGGESTIONS[repo] || []).map((s) => (
              <Chip key={s} label={s} variant="outlined" color="primary" onClick={() => onSend(s)} disabled={busy} />
            ))}
          </Stack>
        </Box>
      ) : (
        <MessageList messages={messages} />
      )}
      <ChatInput disabled={busy} onSend={onSend} />
    </Box>
  );
}
