import { useEffect, useRef } from 'react';
import { Stack } from '@mui/material';
import MessageBubble from './MessageBubble.jsx';

export default function MessageList({ messages }) {
  const endRef = useRef(null);
  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [messages]);

  return (
    <Stack role="log" aria-live="polite" aria-label="Conversation" gap={2} sx={{ flex: 1, py: 2 }}>
      {messages.map((m) => (
        <MessageBubble key={m.id} message={m} />
      ))}
      <div ref={endRef} style={{ scrollMarginBottom: 96 }} />
    </Stack>
  );
}
