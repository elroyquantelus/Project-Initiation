// Thin wrappers around server.py. Each returns parsed JSON or throws a readable Error.
async function request(path, options) {
  let res;
  try {
    res = await fetch(path, options);
  } catch {
    throw new Error('Cannot reach the API. Is server.py running on port 8000?');
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.message || `Request failed (${res.status})`);
  return data;
}

const post = (path, body) =>
  request(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

export const askAssistant = (message) => post('/api/chat', { message });
export const startMount = (kitId, swaps = {}) => post('/api/mount', { kitId, swaps });
export const getMount = (jobId) => request(`/api/mount/${jobId}`);
export const retestKit = (kitId) => post('/api/retest', { kitId });
