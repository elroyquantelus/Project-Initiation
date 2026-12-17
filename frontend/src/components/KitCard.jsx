import ValidationReport from './ValidationReport.jsx';
import MountPanel from './MountPanel.jsx';
import RetestButton from './RetestButton.jsx';
import { useState } from 'react';
import { ParamsToggle, ParamsView } from './ParamsPanel.jsx';

const BADGE_LABEL = { fresh: 'Fresh', old: 'Old', failed: 'Failed', untested: 'Untested' };
const BADGE_CLASS = { fresh: 'badge-ok', old: 'badge-warn', failed: 'badge-bad', untested: 'badge-warn' };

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
    <article className="kit-card">
      <header>
        <h2>{applied.length ? 'Base kit: ' : ''}{kit.name}</h2>
        <div className="tags">
          {Object.entries(kit.tags || {}).map(([k, v]) => (
            <span key={k} className="tag" title={k}>{v}</span>
          ))}
        </div>
      </header>

      {applied.length > 0 && (
        <div className="tags" title="What you are getting after the swaps">
          <span className="badge badge-ok">With swaps</span>
          {applied.map((a) => <span key={a.field} className="tag">{a.option}</span>)}
        </div>
      )}

      <p className="why">{reason}</p>
      <p className="verified">
        {fresh && <span className={`badge ${BADGE_CLASS[fresh.state]}`} title={fresh.text}>{BADGE_LABEL[fresh.state]}</span>}{' '}
        {fresh?.text?.replace(/\.$/, '')}. Verified {kit.verifiedOn} on {kit.environment}
        {kit.result ? ` · ${kit.result}` : ''}
      </p>

      {applied.map((a) => (
        <p key={a.field} className="verified"><span className="badge badge-ok">Swapped</span> {a.label} → {a.option} (tested: {a.tested})</p>
      ))}
      {unmet.map((u) => (
        <p key={u} className="verified"><span className="badge badge-warn">Not what you asked</span> {u}</p>
      ))}
      {refused.map((r) => (
        <p key={r.field} className="verified"><span className="badge badge-warn">Not swapped</span> {r.field}: {r.reason}</p>
      ))}

      {changes.length > 0 && (
        <details className="changes">
          <summary>What changed: {changes.length} value{changes.length === 1 ? '' : 's'} differ from the verified kit</summary>
          <table>
            <thead><tr><th>Field</th><th>Kit</th><th>Now</th></tr></thead>
            <tbody>
              {changes.map((c) => (
                <tr key={c.field}>
                  <td>{c.field}</td>
                  <td className="was">{String(c.before ?? '(none)')}</td>
                  <td className="now">{String(c.after ?? '(removed)')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      )}

      <ValidationReport report={report} counts={counts} />
      <div className="card-actions">
        <div className="card-actions-main">
          <MountPanel kitId={kit.id} swaps={swaps} repo={result.repo} />
          <RetestButton kitId={kit.id} verifiedOn={kit.verifiedOn} repo={result.repo} onResult={onRetest} />
        </div>
        {boxes && <ParamsToggle open={showParams} onClick={() => setShowParams((v) => !v)} />}
      </div>
      {showParams && <ParamsView boxes={boxes} />}
    </article>
  );
}
