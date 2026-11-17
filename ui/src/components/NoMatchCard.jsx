// Shown when no verified kit fits. Lists what is available instead of guessing.
export default function NoMatchCard({ result }) {
  const { reason, available = [], unverifiedCount = 0 } = result;
  return (
    <article className="nomatch">
      <p><strong>No kit fits.</strong> {reason}</p>
      {available.length > 0 && (
        <>
          <p className="muted">Verified kits I can offer:</p>
          <ul>
            {available.map((k) => (
              <li key={k.id}>{k.name}</li>
            ))}
          </ul>
        </>
      )}
      {unverifiedCount > 0 && (
        <p className="muted">
          {unverifiedCount} more kit{unverifiedCount === 1 ? ' is' : 's are'} not verified yet, so I do not offer
          {unverifiedCount === 1 ? ' it' : ' them'}.
        </p>
      )}
    </article>
  );
}
