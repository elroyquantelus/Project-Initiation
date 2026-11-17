import ValidationReport from './ValidationReport.jsx';
import MountPanel from './MountPanel.jsx';

// The assistant's answer when it picked a kit: what it is, why, the file checks, and the mount button.
export default function KitCard({ result }) {
  const { kit, reason, report, counts } = result;
  return (
    <article className="kit-card">
      <header>
        <h2>{kit.name}</h2>
        <div className="tags">
          {Object.entries(kit.tags || {}).map(([k, v]) => (
            <span key={k} className="tag" title={k}>{v}</span>
          ))}
        </div>
      </header>

      <p className="why">{reason}</p>
      <p className="verified">
        <span className="badge badge-ok">Verified</span> {kit.verifiedOn} on {kit.environment}
        {kit.result ? ` · ${kit.result}` : ''}
      </p>

      <ValidationReport report={report} counts={counts} />
      <MountPanel kitId={kit.id} />
    </article>
  );
}
