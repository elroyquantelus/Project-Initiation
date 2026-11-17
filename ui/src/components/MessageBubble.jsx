import KitCard from './KitCard.jsx';
import NoMatchCard from './NoMatchCard.jsx';

// One chat message. User messages are plain text; assistant messages depend on `kind`.
export default function MessageBubble({ message }) {
  const { role, kind } = message;

  if (role === 'user') {
    return (
      <div className="row row-user">
        <div className="bubble bubble-user">{message.text}</div>
      </div>
    );
  }

  return (
    <div className="row row-assistant">
      <div className="bubble bubble-assistant">
        {kind === 'pending' && <span className="typing" aria-label="Thinking">Picking a kit…</span>}
        {kind === 'picked' && <KitCard result={message} />}
        {kind === 'no_match' && <NoMatchCard result={message} />}
        {kind === 'error' && <p className="error-text" role="alert">{message.message}</p>}
      </div>
    </div>
  );
}
