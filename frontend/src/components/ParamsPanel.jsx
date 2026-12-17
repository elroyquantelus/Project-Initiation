import { useState } from 'react';
import { Box, Button, Stack, Typography } from '@mui/material';

// The button that opens the init params. Sits at the bottom right of the card.
export function ParamsToggle({ open, onClick }) {
  return (
    <Button variant="outlined" color="inherit" onClick={onClick} aria-expanded={open}>
      {open ? 'Hide init params' : '{ } View / copy init params'}
    </Button>
  );
}

// The init params (the shell's Initialize box) and all four shell boxes, with copy buttons.
export function ParamsView({ boxes }) {
  const [copied, setCopied] = useState('');
  if (!boxes) return null;

  let pretty = boxes.initialize;
  try { pretty = JSON.stringify(JSON.parse(boxes.initialize), null, 2); } catch { /* show as is */ }
  const allFour = `### bootstrap\n${boxes.bootstrap}\n\n### initialize\n${boxes.initialize}\n\n### display\n${boxes.display}\n\n### instance\n${boxes.instance}\n`;

  async function copy(label, text) {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(label);
    } catch {
      setCopied('Copy blocked by the browser. Select the text and copy it by hand.');
    }
    setTimeout(() => setCopied(''), 2500);
  }

  return (
    <Box sx={{ mt: 2 }}>
      <Stack direction="row" alignItems="center" gap={1} flexWrap="wrap" sx={{ mb: 1 }}>
        <Button size="small" variant="outlined" onClick={() => copy('Copied init params', pretty)}>Copy init params</Button>
        <Button size="small" variant="outlined" onClick={() => copy('Copied all four boxes', allFour)}>Copy all four boxes</Button>
        {copied && <Typography variant="body2" color="text.secondary" role="status">{copied}</Typography>}
      </Stack>
      <Box component="pre" sx={{ m: 0, p: 1.5, maxHeight: 260, overflow: 'auto', borderRadius: 2, bgcolor: 'action.hover', fontSize: 12 }}>{pretty}</Box>
    </Box>
  );
}
