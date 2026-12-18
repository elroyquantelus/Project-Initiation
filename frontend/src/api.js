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

export const getRepos = () => request('/api/repos');
export const askAssistant = (message, repo = 'rate-plan') => post('/api/chat', { message, repo });
export const startMount = (kitId, swaps = {}, repo = 'rate-plan') => post('/api/mount', { kitId, swaps, repo });
export const getMount = (jobId) => request(`/api/mount/${jobId}`);
export const retestKit = (kitId, repo = 'rate-plan') => post('/api/retest', { kitId, repo });
export const saveKit = (jobId) => post('/api/save', { jobId });
export const getHealth = () => request('/api/health');
export const retestStale = (repo) => post('/api/retest-stale', { repo });
export const getRetestStale = (jobId) => request(`/api/retest-stale/${jobId}`);
