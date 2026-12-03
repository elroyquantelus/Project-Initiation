import { useState } from 'react';

// The button that opens the init params. Sits at the bottom right of the card.
export function ParamsToggle({ open, onClick }) {
  return (
    <button type="button" className="btn btn-params" onClick={onClick} aria-expanded={open}>
      {open ? 'Hide init params' : '{ } View / copy init params'}
    </button>
  );
}

// The init params (the shell's Initialize box) and all four shell boxes, with copy buttons.
export function ParamsView({ boxes }) {
  const [copied, setCopied] = useState('');
  if (!boxes) return null;

  let pretty = boxes.initialize;
  try { pretty = JSON.stringify(JSON.parse(boxes.initialize), null, 2); } catch { /* show as is */ }
  const allFour = `### bootstrap\n${boxes.bootstrap}\n\n### initialize\n${boxes.initialize}\n\n### display\n${boxes.display}\n\n### instance\n${boxes.instance}\n`;

  async function copy(label, text) {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(label);
    } catch {
      setCopied('Copy blocked by the browser. Select the text and copy it by hand.');
    }
    setTimeout(() => setCopied(''), 2500);
  }

  return (
    <div className="params">
      <div className="params-actions">
        <button type="button" className="btn" onClick={() => copy('Copied init params', pretty)}>Copy init params</button>
        <button type="button" className="btn" onClick={() => copy('Copied all four boxes', allFour)}>Copy all four boxes</button>
        {copied && <span className="hint" role="status">{copied}</span>}
      </div>
      <pre>{pretty}</pre>
    </div>
  );
}
