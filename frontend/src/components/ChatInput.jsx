import { useState } from 'react';
import { Box, Button, TextField } from '@mui/material';

export default function ChatInput({ disabled, onSend }) {
  const [text, setText] = useState('');

  function submit(e) {
    e.preventDefault();
    if (!text.trim() || disabled) return;
    onSend(text);
    setText('');
  }

  return (
    <Box component="form" onSubmit={submit} sx={{ position: 'sticky', bottom: 0, display: 'flex', gap: 1, py: 2, bgcolor: 'background.default' }}>
      <TextField
        fullWidth
        size="small"
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder="e.g. Mobility activation in Ontario for a regular customer"
        autoComplete="off"
        disabled={disabled}
        inputProps={{ 'aria-label': 'What test data do you need?' }}
      />
      <Button type="submit" variant="contained" disabled={disabled || !text.trim()}>Send</Button>
    </Box>
  );
}
