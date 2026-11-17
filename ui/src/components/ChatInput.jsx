import { useState } from 'react';

export default function ChatInput({ disabled, onSend }) {
  const [text, setText] = useState('');

  function submit(e) {
    e.preventDefault();
    if (!text.trim() || disabled) return;
    onSend(text);
    setText('');
  }

  return (
    <form className="input-bar" onSubmit={submit}>
      <label htmlFor="chat-text" className="sr-only">What test data do you need?</label>
      <input
        id="chat-text"
        type="text"
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder="e.g. Mobility activation in Ontario for a regular customer"
        autoComplete="off"
        disabled={disabled}
      />
      <button type="submit" className="btn btn-primary" disabled={disabled || !text.trim()}>
        Send
      </button>
    </form>
  );
}
