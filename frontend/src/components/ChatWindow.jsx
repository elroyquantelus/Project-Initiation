import MessageList from './MessageList.jsx';
import ChatInput from './ChatInput.jsx';

const SUGGESTIONS = [
  'Mobility activation in Ontario for a regular customer',
  'Streaming activation in BC, regular customer, dealer channel',
];

export default function ChatWindow({ messages, busy, onSend }) {
  return (
    <main className="chat">
      {messages.length === 0 ? (
        <section className="empty" aria-label="Suggestions">
          <p>Try one of these:</p>
          <div className="chips">
            {SUGGESTIONS.map((s) => (
              <button key={s} type="button" className="chip" onClick={() => onSend(s)} disabled={busy}>
                {s}
              </button>
            ))}
          </div>
        </section>
      ) : (
        <MessageList messages={messages} />
      )}
      <ChatInput disabled={busy} onSend={onSend} />
    </main>
  );
}
