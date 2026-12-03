import { useState } from 'react';

const LABEL = { ERROR: 'Error', WARN: 'Warning', OK: 'OK', INFO: 'Note' };

// Summary line with an expandable list of every file check.
export default function ValidationReport({ report = [], counts = {} }) {
  const [open, setOpen] = useState(counts.ERROR > 0); // warnings stay collapsed so the Mount button stays in view
  const status = counts.ERROR ? 'error' : counts.WARN ? 'warn' : 'ok';

  return (
    <section className="report" aria-label="File checks">
      <button type="button" className="report-toggle" onClick={() => setOpen(!open)} aria-expanded={open}>
        <span className={`dot dot-${status}`} aria-hidden="true" />
        File checks: {counts.ERROR || 0} error{counts.ERROR === 1 ? '' : 's'}, {counts.WARN || 0} warning
        {counts.WARN === 1 ? '' : 's'}, {counts.OK || 0} ok
        <span className="chevron" aria-hidden="true">{open ? '▾' : '▸'}</span>
      </button>
      {open && (
        <ul className="report-list">
          {report.map((r, i) => (
            <li key={`${r.field}-${i}`} className={`issue issue-${r.level.toLowerCase()}`}>
              <span className="issue-level">{LABEL[r.level]}</span>
              <span className="issue-field">{r.field}</span>
              <span className="issue-msg">{r.message}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
