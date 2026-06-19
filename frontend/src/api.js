const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8001';

export async function fetchAlgorithms() {
  const res = await fetch(`${API_BASE}/algorithms`);
  return res.json();
}

export async function fetchAlgorithmMetadata() {
  const res = await fetch(`${API_BASE}/algorithms/metadata`);
  return res.json();
}

export async function runBenchmark(algorithms, sizes, customAlgorithms = [], distribution = 'random') {
  const res = await fetch(`${API_BASE}/run-benchmark`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ algorithms, sizes, custom_algorithms: customAlgorithms, distribution }),
  });
  if (!res.ok) {
    let errMessage = 'Failed to start benchmark';
    try { const data = await res.json(); errMessage = data.detail || errMessage; } catch(e) { errMessage = `Server error (${res.status}): ${res.statusText}`; }
    throw new Error(errMessage);
  }
  return res.json();
}

export async function runTournament() {
  const res = await fetch(`${API_BASE}/tournament`, { method: 'POST' });
  if (!res.ok) {
    let errMessage = 'Failed to start tournament';
    try { const data = await res.json(); errMessage = data.detail || errMessage; } catch(e) { errMessage = `Server error (${res.status}): ${res.statusText}`; }
    throw new Error(errMessage);
  }
  return res.json();
}

export async function fetchResults(runId = null) {
  const url = runId ? `${API_BASE}/results/${runId}` : `${API_BASE}/results`;
  const res = await fetch(url);
  return res.json();
}

export async function fetchSuggestions() {
  const res = await fetch(`${API_BASE}/suggestions`);
  return res.json();
}

export async function fetchHistory() {
  const res = await fetch(`${API_BASE}/history`);
  return res.json();
}

export function getWebSocketUrl(runId) {
  const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const host = API_BASE.replace(/^https?:\/\//, '');
  return `${wsProtocol}//${host}/ws/benchmark/${runId}`;
}
