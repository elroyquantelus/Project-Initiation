import { useState } from 'react';
import { Accordion, AccordionDetails, AccordionSummary, Alert, Box, Chip, Stack, Table, TableBody, TableCell, TableHead, TableRow, Typography } from '@mui/material';
import ValidationReport from './ValidationReport.jsx';
import MountPanel from './MountPanel.jsx';
import RetestButton from './RetestButton.jsx';
import { ParamsToggle, ParamsView } from './ParamsPanel.jsx';
import { BADGE_COLOR, BADGE_LABEL } from './badge.js';

// The assistant's answer when it picked a kit: what it is, why, the file checks, and the mount button.
export default function KitCard({ result }) {
  const { kit, reason, report, counts, applied = [], refused = [], unmet = [], swaps = {}, changes = [], boxes } = result;
  const [showParams, setShowParams] = useState(false);
  const [fresh, setFresh] = useState(kit.freshness);
  // A re-test from this card changes the badge straight away; the bank is updated by the server.
  const onRetest = (out) => setFresh(out.status === 'ok'
    ? { state: 'fresh', text: 'Tested today' }
    : { state: 'failed', text: 'Failed its last re-test. Do not trust it.' });
  return (
    <Stack gap={1.5}>
      <Box>
        {result.repoTitle && <Chip size="small" color="primary" label={`MFE: ${result.repoTitle}`} sx={{ mb: 1 }} />}
        <Typography variant="h6" component="h2" sx={{ lineHeight: 1.35, mb: 1 }}>{applied.length ? 'Base kit: ' : ''}{kit.name}</Typography>
        <Stack direction="row" flexWrap="wrap" gap={0.75}>
          {Object.entries(kit.tags || {}).map(([k, v]) => <Chip key={k} size="small" variant="outlined" label={v} title={k} />)}
        </Stack>
      </Box>

      {applied.length > 0 && (
        <Stack direction="row" flexWrap="wrap" gap={0.75} alignItems="center" title="What you are getting after the swaps">
          <Chip size="small" color="primary" label="With swaps" />
          {applied.map((a) => <Chip key={a.field} size="small" label={a.option} />)}
        </Stack>
      )}

      <Typography>{reason}</Typography>

      <Stack direction="row" alignItems="center" gap={1} flexWrap="wrap">
        {fresh && <Chip size="small" color={BADGE_COLOR[fresh.state]} label={BADGE_LABEL[fresh.state]} title={fresh.text} />}
        <Typography variant="body2" color="text.secondary">
          {fresh?.text?.replace(/\.$/, '')}. Verified {kit.verifiedOn} on {kit.environment}{kit.result ? ` · ${kit.result}` : ''}
        </Typography>
      </Stack>

      <Stack gap={0.75}>
        {applied.map((a) => <Alert key={a.field} severity="success" variant="outlined">Swapped: {a.label} → {a.option} (tested: {a.tested})</Alert>)}
        {unmet.map((u) => <Alert key={u} severity="warning" variant="outlined">Not what you asked: {u}</Alert>)}
        {refused.map((r) => <Alert key={r.field} severity="warning" variant="outlined">Not swapped, {r.field}: {r.reason}</Alert>)}
      </Stack>

      {changes.length > 0 && (
        <Accordion disableGutters variant="outlined">
          <AccordionSummary expandIcon={<span aria-hidden="true">▾</span>}>
            <Typography variant="body2">What changed: {changes.length} value{changes.length === 1 ? '' : 's'} differ from the verified kit</Typography>
          </AccordionSummary>
          <AccordionDetails sx={{ p: 0 }}>
            <Table size="small" sx={{ tableLayout: 'fixed' }}>
              <TableHead><TableRow><TableCell>Field</TableCell><TableCell>Kit</TableCell><TableCell>Now</TableCell></TableRow></TableHead>
              <TableBody>
                {changes.map((c) => (
                  <TableRow key={c.field}>
                    <TableCell sx={{ wordBreak: 'break-all' }}>{c.field}</TableCell>
                    <TableCell sx={{ wordBreak: 'break-all', color: 'error.main', textDecoration: 'line-through' }}>{String(c.before ?? '(none)')}</TableCell>
                    <TableCell sx={{ wordBreak: 'break-all', color: 'success.main' }}>{String(c.after ?? '(removed)')}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </AccordionDetails>
        </Accordion>
      )}

      <ValidationReport report={report} counts={counts} />

      <Stack direction="row" justifyContent="space-between" alignItems="flex-start" flexWrap="wrap" gap={1.5}>
        <Stack gap={1.5} sx={{ flex: '1 1 280px', minWidth: 0 }}>
          <MountPanel kitId={kit.id} swaps={swaps} repo={result.repo} />
          <RetestButton kitId={kit.id} verifiedOn={kit.verifiedOn} repo={result.repo} onResult={onRetest} />
        </Stack>
        {boxes && <ParamsToggle open={showParams} onClick={() => setShowParams((v) => !v)} />}
      </Stack>
      {showParams && <ParamsView boxes={boxes} />}
    </Stack>
  );
}
