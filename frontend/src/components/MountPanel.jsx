import { useEffect, useRef, useState } from 'react';
import { Accordion, AccordionDetails, AccordionSummary, Alert, Box, Button, LinearProgress, Stack, Typography } from '@mui/material';
import { startMount, getMount, saveKit } from '../api.js';

// Button that opens Chrome on the test shell and mounts the kit, then shows the shell's verdict.
export default function MountPanel({ kitId, swaps, repo }) {
  const [state, setState] = useState({ phase: 'idle', lines: [], result: null, error: null });
  const [job, setJob] = useState(null);
  const [saved, setSaved] = useState(null);
  const timer = useRef(null);

  useEffect(() => () => clearTimeout(timer.current), []);

  async function mount() {
    setState({ phase: 'running', lines: [], result: null, error: null });
    try {
      const { jobId, status, message } = await startMount(kitId, swaps, repo);
      if (status === 'error') throw new Error(message);
      setJob(jobId);
      setSaved(null);
      poll(jobId);
    } catch (err) {
      setState({ phase: 'idle', lines: [], result: null, error: err.message });
    }
  }

  async function poll(jobId) {
    try {
      const j = await getMount(jobId);
      // The shell stays open after it reports, so stop as soon as there is a verdict.
      const finished = j.done || j.lines.some((l) => l.startsWith('Browser left open'));
      setState({ phase: finished ? 'done' : 'running', lines: j.lines, result: j.result, error: null });
      if (!finished) timer.current = setTimeout(() => poll(jobId), 1200);
    } catch (err) {
      setState((s) => ({ ...s, phase: 'idle', error: err.message }));
    }
  }

  const ok = state.result?.includes('MOUNTED OK');
  const hasSwaps = Object.keys(swaps || {}).length > 0;

  async function save() {
    try {
      setSaved(await saveKit(job));
    } catch (err) {
      setSaved({ status: 'error', message: err.message });
    }
  }

  // Alerts the BFF raised during the mount. "MOUNTED OK" can hide them (e.g. a discount call that failed).
  const alerts = [...new Set(state.lines.filter((l) => /alert:|bffError:|downstream /.test(l)).map((l) => l.trim().replace(/^alert:\s*/, '')))];
  return (
    <Stack component="section" aria-label="Mount in test shell" gap={1} alignItems="flex-start">
      <Stack direction="row" alignItems="center" gap={1.5} flexWrap="wrap">
        <Button variant="contained" onClick={mount} disabled={state.phase === 'running'}>
          {state.phase === 'running' ? 'Mounting…' : state.phase === 'done' ? 'Mount again' : 'Mount in test shell'}
        </Button>
        {ok && hasSwaps && !saved?.kitId && (
          <Button variant="outlined" onClick={save}>Save as verified kit</Button>
        )}
      </Stack>
      {state.phase === 'running' && (
        <Box sx={{ width: '100%' }}>
          <Typography variant="body2" color="text.secondary">Opening Chrome and pasting the params…</Typography>
          <LinearProgress sx={{ mt: 0.5 }} />
        </Box>
      )}
      {state.error && <Alert severity="error">{state.error}</Alert>}
      {state.result && <Alert severity={ok ? 'success' : 'error'}>{state.result.replace('RESULT: ', '')}</Alert>}
      {ok && hasSwaps && !saved?.kitId && (
        <Typography variant="body2" color="text.secondary">Save adds this swapped version to the bank so the picker can offer it.</Typography>
      )}
      {saved?.kitId && <Alert severity="success">Saved as a verified kit: {saved.name}</Alert>}
      {saved?.status === 'error' && <Alert severity="error">{saved.message}</Alert>}
      {alerts.map((a) => <Alert key={a} severity="warning">{a}</Alert>)}
      {state.phase === 'done' && (
        <>
          <Typography variant="body2" color="text.secondary">Chrome stays open so you can use the shell. Close that window when you are done.</Typography>
          <Accordion disableGutters variant="outlined" sx={{ width: '100%' }}>
            <AccordionSummary expandIcon={<span aria-hidden="true">▾</span>}>Shell output</AccordionSummary>
            <AccordionDetails>
              <Box component="pre" sx={{ m: 0, fontSize: 12, whiteSpace: 'pre-wrap', overflowX: 'auto' }}>{state.lines.join('\n')}</Box>
            </AccordionDetails>
          </Accordion>
        </>
      )}
    </Stack>
  );
}
