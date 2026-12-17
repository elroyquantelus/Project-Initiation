import { useEffect, useRef, useState } from 'react';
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
      const job = await getMount(jobId);
      // The shell stays open after it reports, so stop as soon as there is a verdict.
      const finished = job.done || job.lines.some((l) => l.startsWith('Browser left open'));
      setState({ phase: finished ? 'done' : 'running', lines: job.lines, result: job.result, error: null });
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
    <section className="mount" aria-label="Mount in test shell">
      <button type="button" className="btn btn-primary" onClick={mount} disabled={state.phase === 'running'}>
        {state.phase === 'running' ? 'Mounting…' : state.phase === 'done' ? 'Mount again' : 'Mount in test shell'}
      </button>
      {state.phase === 'running' && <span className="hint">Opening Chrome and pasting the params…</span>}
      {state.error && <p className="error-text" role="alert">{state.error}</p>}
      {state.result && (
        <p className={`verdict ${ok ? 'verdict-ok' : 'verdict-bad'}`} role="status">{state.result.replace('RESULT: ', '')}</p>
      )}
      {ok && hasSwaps && !saved?.kitId && (
        <p className="retest">
          <button type="button" className="btn" onClick={save}>Save as verified kit</button>
          <span className="hint">Adds this swapped version to the bank so the picker can offer it.</span>
        </p>
      )}
      {saved?.kitId && <p className="verdict verdict-ok" role="status">Saved as a verified kit: {saved.name}</p>}
      {saved?.status === 'error' && <p className="error-text" role="alert">{saved.message}</p>}
      {alerts.length > 0 && (
        <div className="mount-alerts" role="alert">
          {alerts.map((a) => <p key={a}><span className="badge badge-warn">Alert</span> {a}</p>)}
        </div>
      )}
      {state.phase === 'done' && (
        <>
          <p className="hint">Chrome stays open so you can use the shell. Close that window when you are done.</p>
          <details className="log">
            <summary>Shell output</summary>
            <pre>{state.lines.join('\n')}</pre>
          </details>
        </>
      )}
    </section>
  );
}
