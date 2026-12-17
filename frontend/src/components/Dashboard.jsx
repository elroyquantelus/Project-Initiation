import { useCallback, useEffect, useRef, useState } from 'react';
import { Alert, Box, Button, Chip, LinearProgress, Paper, Stack, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, Typography } from '@mui/material';
import { getHealth, getRetestStale, retestStale } from '../api.js';
import { BADGE_COLOR, BADGE_LABEL } from './badge.js';

const NEEDS_TEST = ['old', 'failed', 'untested'];
const ITEM_COLOR = { queued: 'default', running: 'info', ok: 'success', failed: 'error', skipped: 'warning' };

// The bank's health at a glance: every kit with its freshness badge, and one button that re-tests the stale ones.
export default function Dashboard() {
  const [repos, setRepos] = useState(null);
  const [error, setError] = useState(null);
  const [batch, setBatch] = useState(null);
  const timer = useRef(null);

  const load = useCallback(async () => {
    try {
      setRepos(await getHealth());
      setError(null);
    } catch (err) {
      setError(err.message);
    }
  }, []);

  useEffect(() => { load(); return () => clearTimeout(timer.current); }, [load]);

  async function poll(jobId) {
    try {
      const job = await getRetestStale(jobId);
      setBatch(job);
      if (job.done) { load(); return; }
      timer.current = setTimeout(() => poll(jobId), 2000);
    } catch (err) {
      setError(err.message);
      setBatch(null);
    }
  }

  async function start() {
    setError(null);
    try {
      const out = await retestStale();
      if (out.count === 0) { setBatch(null); return; }
      setBatch({ items: [], done: false });
      poll(out.jobId);
    } catch (err) {
      setError(err.message);
    }
  }

  if (!repos) {
    return error ? <Alert severity="error" sx={{ mt: 2 }}>{error}</Alert> : <LinearProgress sx={{ mt: 2 }} />;
  }

  const kits = repos.flatMap((r) => r.kits);
  const count = (state) => kits.filter((k) => k.badge.state === state).length;
  const staleCount = kits.filter((k) => NEEDS_TEST.includes(k.badge.state)).length;
  const running = batch && !batch.done;
  const finished = batch?.items.filter((i) => ['ok', 'failed', 'skipped'].includes(i.status)).length || 0;

  return (
    <Stack component="main" gap={2} sx={{ py: 2 }}>
      <Paper variant="outlined" sx={{ p: 2 }}>
        <Stack direction="row" justifyContent="space-between" alignItems="center" flexWrap="wrap" gap={1.5}>
          <Stack direction="row" gap={0.75} flexWrap="wrap" alignItems="center">
            <Typography variant="subtitle1" fontWeight={600} sx={{ mr: 1 }}>{kits.length} kits</Typography>
            {Object.keys(BADGE_LABEL).map((s) => count(s) > 0 && (
              <Chip key={s} size="small" color={BADGE_COLOR[s]} label={`${count(s)} ${BADGE_LABEL[s].toLowerCase()}`} />
            ))}
          </Stack>
          <Stack direction="row" gap={1}>
            <Button variant="outlined" onClick={load} disabled={running}>Refresh</Button>
            <Button variant="contained" onClick={start} disabled={running || staleCount === 0}>
              {running ? 'Re-testing…' : `Re-test stale (${staleCount})`}
            </Button>
          </Stack>
        </Stack>
        {running && <LinearProgress variant={batch.items.length ? 'determinate' : 'indeterminate'} value={batch.items.length ? (finished / batch.items.length) * 100 : 0} sx={{ mt: 2 }} />}
        {batch?.items.length > 0 && (
          <Stack gap={0.75} sx={{ mt: 2 }}>
            {batch.items.map((i) => (
              <Stack key={`${i.repo}-${i.kit}`} direction="row" gap={1} alignItems="center">
                <Chip size="small" color={ITEM_COLOR[i.status]} label={i.status} sx={{ minWidth: 76 }} />
                <Typography variant="body2" sx={{ wordBreak: 'break-word' }}>{i.name}{i.result ? ` · ${i.result}` : ''}</Typography>
              </Stack>
            ))}
          </Stack>
        )}
      </Paper>
      {error && <Alert severity="error">{error}</Alert>}

      {repos.map((r) => (
        <Paper key={r.name} variant="outlined" sx={{ p: 2 }}>
          <Stack direction="row" alignItems="center" gap={1} flexWrap="wrap" sx={{ mb: 1 }}>
            <Typography variant="h6" component="h2" sx={{ mr: 1 }}>{r.title}</Typography>
            <Chip size="small" variant="outlined" label={`limit ${r.limit} days`} />
            <Chip size="small" color={r.serversUp ? 'success' : 'warning'} label={r.serversUp ? 'servers up' : 'servers off'} />
          </Stack>
          {!r.serversUp && (
            <Alert severity="warning" sx={{ mb: 1 }}>
              The shell ({r.shell}) and BFF ({r.bff}) are not both running, so these kits cannot be re-tested yet.
            </Alert>
          )}
          <TableContainer>
            <Table size="small">
              <TableHead>
                <TableRow><TableCell>Kit</TableCell><TableCell>Status</TableCell><TableCell>Last tested</TableCell><TableCell>Result</TableCell></TableRow>
              </TableHead>
              <TableBody>
                {r.kits.map((k) => (
                  <TableRow key={k.id}>
                    <TableCell sx={{ minWidth: 220 }}>
                      <Typography variant="body2">{k.name}</Typography>
                      <Typography variant="caption" color="text.secondary" sx={{ wordBreak: 'break-all' }}>{k.id}</Typography>
                    </TableCell>
                    <TableCell><Chip size="small" color={BADGE_COLOR[k.badge.state]} label={BADGE_LABEL[k.badge.state]} title={k.badge.text} /></TableCell>
                    <TableCell sx={{ whiteSpace: 'nowrap' }}>{k.lastTested || 'never'}{k.badge.ageDays != null ? ` (${k.badge.ageDays} d)` : ''}</TableCell>
                    <TableCell><Box sx={{ maxWidth: 260, fontSize: 13, color: 'text.secondary', wordBreak: 'break-word' }}>{k.result || ''}</Box></TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
        </Paper>
      ))}
    </Stack>
  );
}
