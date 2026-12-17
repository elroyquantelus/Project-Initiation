import { useState } from 'react';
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
  return (
    <p className="retest">
      <button type="button" className="btn" onClick={run} disabled={busy}>{busy ? 'Re-testing (about 20 s)…' : 'Re-test the base kit'}</button>
      {out && (
        <span className={`verdict ${out.status === 'ok' ? 'verdict-ok' : out.status === 'unreachable' ? 'verdict-warn' : 'verdict-bad'}`}>
          {out.status === 'ok' ? `Still works. Verified ${out.verifiedOn}. ${out.result}`
            : out.status === 'unreachable' ? `Not tested. ${out.result}`
            : `FAILED: ${out.result}. This kit may be stale.`}
        </span>
      )}
      {error && <span className="error-text">{error}</span>}
      {!out && !busy && verifiedOn && <span className="hint">Last verified {verifiedOn}</span>}
    </p>
  );
}
