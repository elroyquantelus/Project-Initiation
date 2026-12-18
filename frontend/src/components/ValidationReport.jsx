import { useState } from 'react';
import { Accordion, AccordionDetails, AccordionSummary, Chip, Stack, Table, TableBody, TableCell, TableRow, Typography } from '@mui/material';

const LABEL = { ERROR: 'Error', WARN: 'Warning', OK: 'OK', INFO: 'Note' };
const COLOR = { ERROR: 'error', WARN: 'warning', OK: 'success', INFO: 'default' };

// Summary line with an expandable list of every file check.
export default function ValidationReport({ report = [], counts = {} }) {
  const [open, setOpen] = useState(counts.ERROR > 0); // warnings stay collapsed so the Mount button stays in view
  const status = counts.ERROR ? 'error' : counts.WARN ? 'warning' : 'success';

  return (
    <Accordion disableGutters variant="outlined" expanded={open} onChange={(_, v) => setOpen(v)} aria-label="File checks">
      <AccordionSummary expandIcon={<span aria-hidden="true">▾</span>}>
        <Stack direction="row" alignItems="center" gap={1}>
          <Chip size="small" color={status} label={status === 'success' ? 'OK' : status === 'error' ? 'Errors' : 'Warnings'} />
          <Typography variant="body2">
            File checks: {counts.ERROR || 0} error{counts.ERROR === 1 ? '' : 's'}, {counts.WARN || 0} warning
            {counts.WARN === 1 ? '' : 's'}, {counts.OK || 0} ok
          </Typography>
        </Stack>
      </AccordionSummary>
      <AccordionDetails sx={{ p: 0 }}>
        <Table size="small">
          <TableBody>
            {report.map((r, i) => (
              <TableRow key={`${r.field}-${i}`}>
                <TableCell sx={{ width: 90 }}><Chip size="small" variant="outlined" color={COLOR[r.level]} label={LABEL[r.level]} /></TableCell>
                <TableCell sx={{ fontFamily: 'ui-monospace, Menlo, monospace', fontSize: 12, wordBreak: 'break-word' }}>{r.field}</TableCell>
                <TableCell sx={{ wordBreak: 'break-word' }}>{r.message}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </AccordionDetails>
    </Accordion>
  );
}
