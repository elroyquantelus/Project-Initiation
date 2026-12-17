import { useState } from 'react';
import { Alert, Button, CircularProgress, Stack, Typography } from '@mui/material';
import { retestKit } from '../api.js';

// Mounts the plain kit in a hidden Chrome and stamps today's date on it if it still loads plans.
export default function RetestButton({ kitId, verifiedOn, repo, onResult }) {
  const [state, setState] = useState({ busy: false, out: null, error: null });

  async function run() {
    setState({ busy: true, out: null, error: null });
    try {
      const out = await retestKit(kitId, repo);
      setState({ busy: false, out, error: null });
      if (out.status !== 'unreachable') onResult?.(out);  // servers off says nothing about the kit
    } catch (err) {
      setState({ busy: false, out: null, error: err.message });
    }
  }

  const { busy, out, error } = state;
  const severity = out?.status === 'ok' ? 'success' : out?.status === 'unreachable' ? 'warning' : 'error';
  return (
    <Stack gap={1} alignItems="flex-start">
      <Stack direction="row" alignItems="center" gap={1.5} flexWrap="wrap">
        <Button variant="outlined" onClick={run} disabled={busy} startIcon={busy ? <CircularProgress size={16} /> : null}>
          {busy ? 'Re-testing (about 20 s)…' : 'Re-test the base kit'}
        </Button>
        {!out && !busy && verifiedOn && <Typography variant="body2" color="text.secondary">Last verified {verifiedOn}</Typography>}
      </Stack>
      {out && (
        <Alert severity={severity}>
          {out.status === 'ok' ? `Still works. Verified ${out.verifiedOn}. ${out.result}`
            : out.status === 'unreachable' ? `Not tested. ${out.result}`
            : `FAILED: ${out.result}. This kit may be stale.`}
        </Alert>
      )}
      {error && <Alert severity="error">{error}</Alert>}
    </Stack>
  );
}
