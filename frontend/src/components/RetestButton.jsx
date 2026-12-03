import { useState } from 'react';
import { retestKit } from '../api.js';

// Mounts the plain kit in a hidden Chrome and stamps today's date on it if it still loads plans.
export default function RetestButton({ kitId, verifiedOn }) {
  const [state, setState] = useState({ busy: false, out: null, error: null });

  async function run() {
    setState({ busy: true, out: null, error: null });
    try {
      setState({ busy: false, out: await retestKit(kitId), error: null });
    } catch (err) {
      setState({ busy: false, out: null, error: err.message });
    }
  }

  const { busy, out, error } = state;
  return (
    <p className="retest">
      <button type="button" className="btn" onClick={run} disabled={busy}>{busy ? 'Re-testing (about 20 s)…' : 'Re-test the base kit'}</button>
      {out && (
        <span className={`verdict ${out.status === 'ok' ? 'verdict-ok' : 'verdict-bad'}`}>
          {out.status === 'ok' ? `Still works. Verified ${out.verifiedOn}. ${out.result}` : `FAILED: ${out.result}. This kit may be stale.`}
        </span>
      )}
      {error && <span className="error-text">{error}</span>}
      {!out && !busy && verifiedOn && <span className="hint">Last verified {verifiedOn}</span>}
    </p>
  );
}
