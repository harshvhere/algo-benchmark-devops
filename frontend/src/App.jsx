import { useState, useEffect, useCallback, useRef } from 'react';
import {
  XAxis, YAxis, CartesianGrid, Tooltip,
  Legend, ResponsiveContainer, AreaChart, Area, BarChart, Bar,
} from 'recharts';
import { Play, Settings2, Download, Moon, Sun, History, RefreshCcw, 
  TerminalSquare, BookOpen, AlertCircle, ChevronRight, Check, X,
  TrendingUp, Activity, Box, Zap, BarChart3, Database } from 'lucide-react';
import { fetchAlgorithms, fetchAlgorithmMetadata, runBenchmark, runTournament, 
  fetchResults, fetchHistory, getWebSocketUrl } from './api';
import './App.css';

/* ── Colour Palette & Utilities ──────────────────────────────── */
const PALETTE = [
  '#06b6d4', '#f97316', '#8b5cf6', '#10b981',
  '#ec4899', '#eab308', '#3b82f6', '#ef4444',
  '#14b8a6', '#f43f5e', '#84cc16', '#6366f1'
];
const colorFor = (i) => PALETTE[i % PALETTE.length];

const DEFAULT_CODE = `def my_sort(arr):
    # Custom sorting function
    n = len(arr)
    for i in range(n):
        for j in range(0, n - i - 1):
            if arr[j] > arr[j + 1]:
                arr[j], arr[j + 1] = arr[j + 1], arr[j]
    return arr`;

/* ── Components ─────────────────────────────────────────────── */

function StatCard({ icon: Icon, title, value, sub, accent }) {
  return (
    <div className="stat-card" style={{ '--stat-accent': accent }}>
      <div className="stat-icon"><Icon size={24} /></div>
      <div className="stat-body">
        <span className="stat-title">{title}</span>
        <span className="stat-value">{value}</span>
        {sub && <span className="stat-sub">{sub}</span>}
      </div>
    </div>
  );
}

function CheatSheet({ metadata, onClose }) {
  return (
    <div className="drawer-overlay" onClick={onClose}>
      <div className="drawer cheat-sheet-drawer" onClick={e => e.stopPropagation()}>
        <div className="drawer-header">
          <h3><BookOpen size={20}/> Complexity Cheat Sheet</h3>
          <button className="icon-btn" onClick={onClose}><X size={20}/></button>
        </div>
        <div className="drawer-body">
          <table className="data-table">
            <thead>
              <tr><th>Algorithm</th><th>Best</th><th>Average</th><th>Worst</th><th>Space</th><th>Stable</th></tr>
            </thead>
            <tbody>
              {Object.entries(metadata).map(([key, meta]) => (
                <tr key={key}>
                  <td className="font-medium">{meta.name}</td>
                  <td className="mono">{meta.best}</td>
                  <td className="mono">{meta.avg}</td>
                  <td className="mono">{meta.worst}</td>
                  <td className="mono">{meta.space}</td>
                  <td>{meta.stable ? <span className="badge ok">Yes</span> : <span className="badge">No</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

function HistorySidebar({ runs, onSelect, onClose }) {
  return (
    <div className="drawer-overlay" onClick={onClose}>
      <div className="drawer history-drawer" onClick={e => e.stopPropagation()}>
        <div className="drawer-header">
          <h3><History size={20}/> Run History</h3>
          <button className="icon-btn" onClick={onClose}><X size={20}/></button>
        </div>
        <div className="drawer-body p-0">
          {runs.length === 0 ? (
            <div className="empty-sub">No history available</div>
          ) : (
            <div className="history-list">
              {runs.map(run => (
                <div key={run.run_id} className="history-item" onClick={() => { onSelect(run.run_id); onClose(); }}>
                  <div className="history-item-id">#{run.run_id}</div>
                  <div className="history-item-meta">
                    {new Date(run.timestamp).toLocaleString()} • {run.distribution} data
                  </div>
                  <div className="history-item-points">{run.points} data points</div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

/* ━━━ Main Application ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */
function App() {
  const [theme, setTheme] = useState(() => localStorage.getItem('theme') || 'dark');
  const [algorithms, setAlgorithms] = useState([]);
  const [metadata, setMetadata] = useState({});
  const [selectedAlgos, setSelectedAlgos] = useState([]);
  const [sizes, setSizes] = useState('100, 500, 1000, 2000, 5000');
  const [distribution, setDistribution] = useState('random');
  const [results, setResults] = useState(null);
  const [suggestions, setSuggestions] = useState([]);
  const [loading, setLoading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [runId, setRunId] = useState(null);
  const [error, setError] = useState(null);
  const [activeTab, setActiveTab] = useState('chart');
  const [useLogScale, setUseLogScale] = useState(false);
  
  // Custom algorithms
  const [showEditor, setShowEditor] = useState(false);
  const [customName, setCustomName] = useState('my_sort');
  const [customCode, setCustomCode] = useState(DEFAULT_CODE);
  const [customAlgos, setCustomAlgos] = useState(() => {
    const saved = localStorage.getItem('customAlgos');
    return saved ? JSON.parse(saved) : [];
  });

  // UI State
  const [showCheatSheet, setShowCheatSheet] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const [historyRuns, setHistoryRuns] = useState([]);
  const wsRef = useRef(null);

  /* ── Mount / Initialization ───────────────────────────────── */
  useEffect(() => {
    document.body.className = theme;
    localStorage.setItem('theme', theme);
  }, [theme]);

  useEffect(() => {
    localStorage.setItem('customAlgos', JSON.stringify(customAlgos));
  }, [customAlgos]);

  useEffect(() => {
    Promise.all([fetchAlgorithms(), fetchAlgorithmMetadata(), fetchHistory()])
      .then(([algos, meta, hist]) => {
        setAlgorithms(algos);
        setMetadata(meta);
        setSelectedAlgos(['bubble', 'quick', 'merge']); // default selection
        if(hist && hist.runs) setHistoryRuns(hist.runs);
      })
      .catch(() => setError('Failed to connect to backend'));
  }, []);

  /* ── WebSocket Handler ────────────────────────────────────── */
  const connectWebSocket = (id) => {
    if (wsRef.current) wsRef.current.close();
    
    const ws = new WebSocket(getWebSocketUrl(id));
    wsRef.current = ws;
    
    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      if (data.type === 'progress') {
        setProgress(data.progress);
      } else if (data.type === 'completed') {
        setResults(data.data.results);
        setSuggestions(data.data.suggestions || []);
        setLoading(false);
        setProgress(100);
        // Refresh history
        fetchHistory().then(h => h && setHistoryRuns(h.runs)).catch(e => console.error(e));
      }
    };
    ws.onerror = () => {
      setError('WebSocket connection error.');
      setLoading(false);
    };
  };

  /* ── Actions ──────────────────────────────────────────────── */
  const toggleAlgo = (algo) => setSelectedAlgos(p => p.includes(algo) ? p.filter(a => a !== algo) : [...p, algo]);

  const addCustom = () => {
    if (!customName.trim() || !customCode.trim()) return;
    const slug = customName.trim().toLowerCase().replace(/\s+/g, '_');
    if (customAlgos.find(c => c.name === slug) || algorithms.includes(slug)) {
      setError(`Algorithm "${slug}" already exists`);
      return;
    }
    setCustomAlgos(p => [...p, { name: slug, code: customCode }]);
    setShowEditor(false);
    setError(null);
  };

  const removeCustom = (name) => setCustomAlgos(p => p.filter(c => c.name !== name));

  const handleRun = async () => {
    if (selectedAlgos.length === 0 && customAlgos.length === 0) {
      setError('Select at least one algorithm');
      return;
    }
    const parsedSizes = sizes.split(',').map(s => parseInt(s.trim())).filter(n => !isNaN(n) && n > 0);
    if (parsedSizes.length === 0) { setError('Enter valid sizes'); return; }
    
    setError(null);
    setLoading(true);
    setProgress(0);
    setResults(null);
    
    try {
      const { run_id } = await runBenchmark(selectedAlgos, parsedSizes, customAlgos, distribution);
      setRunId(run_id);
      connectWebSocket(run_id);
    } catch (e) {
      setError(e.message);
      setLoading(false);
    }
  };

  const handleTournament = async () => {
    setError(null);
    setLoading(true);
    setProgress(0);
    setResults(null);
    try {
      const { run_id } = await runTournament();
      setRunId(run_id);
      connectWebSocket(run_id);
    } catch (e) {
      setError(e.message);
      setLoading(false);
    }
  };

  const loadPastRun = async (id) => {
    try {
      const data = await fetchResults(id);
      setResults(data.results);
      setRunId(data.run_id);
      // We don't save suggestions historically yet, so we'll just clear them or refetch
      setSuggestions([]); 
    } catch(e) {
      setError('Failed to load past run');
    }
  };

  const exportData = () => {
    if (!results) return;
    const csvContent = "data:text/csv;charset=utf-8," 
      + "Algorithm,Input Size,Execution Time (s),Peak Memory (KB),Status\n"
      + results.map(e => `${e.algorithm},${e.input_size},${e.execution_time},${(e.peak_memory/1024).toFixed(2)},${e.status}`).join("\n");
    const encodedUri = encodeURI(csvContent);
    const link = document.createElement("a");
    link.setAttribute("href", encodedUri);
    link.setAttribute("download", `algobench_run_${runId}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  /* ── Derived Data ─────────────────────────────────────────── */
  const label = (name) => metadata[name] ? metadata[name].name : name;

  const chartData = results ? (() => {
    const pivot = {};
    results.filter(r => r.status === 'success').forEach((r) => {
      if (!pivot[r.input_size]) pivot[r.input_size] = { input_size: r.input_size };
      // Prevent 0s from breaking log scale, use small epsilon
      let val = r.execution_time;
      if(useLogScale && val <= 0) val = 0.000001; 
      pivot[r.input_size][r.algorithm] = val;
      pivot[r.input_size][`${r.algorithm}_mem`] = r.peak_memory;
    });
    return Object.values(pivot).sort((a, b) => a.input_size - b.input_size);
  })() : [];

  const algosInResults = results ? [...new Set(results.filter(r=>r.status==='success').map(r => r.algorithm))] : [];
  const algoColorMap = {};
  algosInResults.forEach((a, i) => { algoColorMap[a] = colorFor(i); });

  const totalRuns = results ? results.length : 0;
  const successes = results ? results.filter(r => r.status === 'success') : [];
  const fastest = successes.length > 0
    ? successes.reduce((a, b) => a.execution_time < b.execution_time ? a : b)
    : null;
  const regressions = results ? results.filter(r => r.regression).length : 0;

  /* ━━━ RENDER ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */
  return (
    <div className="app">
      <div className="bg-grid" />
      <div className="bg-glow bg-glow-1" />
      <div className="bg-glow bg-glow-2" />
      <div className="bg-glow bg-glow-3" />

      {/* ── Header ─────────────────────────────────────────────── */}
      <header className="header">
        <div className="header-content">
          <div className="logo-group">
            <div className="logo-icon"><Activity size={22} color="white" /></div>
            <div>
              <h1 className="header-title">AlgoBench PRO</h1>
              <p className="header-subtitle">Advanced Performance Analysis</p>
            </div>
          </div>
          <div className="header-right">
            <button className="icon-btn" onClick={() => setShowCheatSheet(true)} title="Cheat Sheet"><BookOpen size={18}/></button>
            <button className="icon-btn" onClick={() => setShowHistory(true)} title="Run History"><History size={18}/></button>
            <button className="icon-btn" onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')} title="Toggle Theme">
              {theme === 'dark' ? <Sun size={18}/> : <Moon size={18}/>}
            </button>
            <div className="v-divider" />
            <a href="http://localhost:8001/docs" target="_blank" rel="noreferrer" className="header-link"><TerminalSquare size={14}/> API</a>
            <a href="http://localhost:3000" target="_blank" rel="noreferrer" className="header-link"><BarChart3 size={14}/> Grafana</a>
          </div>
        </div>
      </header>

      {/* ── Drawers ────────────────────────────────────────────── */}
      {showCheatSheet && <CheatSheet metadata={metadata} onClose={() => setShowCheatSheet(false)} />}
      {showHistory && <HistorySidebar runs={historyRuns} onSelect={loadPastRun} onClose={() => setShowHistory(false)} />}

      <main className="main">
        {/* ── Config Panel ─────────────────────────────────────── */}
        <section className="panel control-panel">
          <div className="panel-header flex-between">
            <h2 className="panel-title"><Settings2 size={18} className="text-accent" /> Configuration</h2>
            <button className="btn btn-ghost btn-sm" onClick={handleTournament}>
              <Zap size={14} className="text-warning"/> Tournament Mode
            </button>
          </div>

          <div className="control-body">
            <div className="control-row">
              <div className="control-group" style={{ flex: 2 }}>
                <label className="control-label">Built-in Algorithms</label>
                <div className="algo-chips">
                  {algorithms.map((algo, i) => (
                    <button key={algo}
                      className={`algo-chip ${selectedAlgos.includes(algo) ? 'active' : ''}`}
                      onClick={() => toggleAlgo(algo)}
                      style={{ '--chip-color': colorFor(i) }}
                      title={label(algo)}>
                      <span className="chip-dot" />
                      {label(algo)}
                    </button>
                  ))}
                  {customAlgos.map((c, i) => (
                    <span key={c.name} className="algo-chip active custom-chip" style={{ '--chip-color': colorFor(algorithms.length + i) }}>
                      <span className="chip-dot" />
                      {c.name}
                      <button className="chip-remove" onClick={() => removeCustom(c.name)}><X size={12}/></button>
                    </span>
                  ))}
                  <button className="algo-chip add-chip" onClick={() => setShowEditor(!showEditor)}>
                    + Custom
                  </button>
                </div>
              </div>

              <div className="control-group" style={{ flex: 1, minWidth: '150px' }}>
                <label className="control-label">Data Distribution</label>
                <select className="control-input" value={distribution} onChange={e => setDistribution(e.target.value)}>
                  <option value="random">Random</option>
                  <option value="sorted">Sorted</option>
                  <option value="reverse">Reverse Sorted</option>
                  <option value="nearly_sorted">Nearly Sorted</option>
                </select>
              </div>

              <div className="control-group" style={{ flex: 1.5 }}>
                <label className="control-label">Input Sizes (max 50k)</label>
                <input className="control-input" type="text" value={sizes} onChange={(e) => setSizes(e.target.value)} placeholder="e.g. 100, 500, 1000" />
              </div>

              <div className="control-group control-actions">
                <button className="btn btn-primary btn-lg w-full" onClick={handleRun} disabled={loading}>
                  {loading ? (
                    <div className="flex-center w-full gap-2">
                      <RefreshCcw size={18} className="spin" /> {progress}%
                    </div>
                  ) : (
                    <div className="flex-center w-full gap-2">
                      <Play size={18} fill="currentColor"/> Run
                    </div>
                  )}
                </button>
              </div>
            </div>

            {loading && (
              <div className="progress-bar-container mt-4">
                <div className="progress-bar-fill" style={{ width: `${progress}%` }}></div>
              </div>
            )}

            {/* Editor */}
            <div className={`editor-section ${showEditor ? 'open' : ''}`}>
              <div className="editor-header">
                <h3><TerminalSquare size={16}/> Custom Algorithm Code</h3>
                <p className="editor-hint">Write a Python function. Do not import restricted modules.</p>
              </div>
              <div className="editor-fields">
                <div className="flex gap-4">
                  <div className="flex-1">
                    <label className="control-label">Function Name</label>
                    <input className="control-input" value={customName} onChange={(e) => setCustomName(e.target.value)} />
                  </div>
                </div>
                <div>
                  <textarea className="code-editor" value={customCode} onChange={(e) => setCustomCode(e.target.value)} spellCheck={false} rows={8} />
                </div>
              </div>
              <div className="editor-actions">
                <button className="btn btn-accent" onClick={addCustom}><Check size={16}/> Save</button>
                <button className="btn btn-ghost" onClick={() => setShowEditor(false)}>Cancel</button>
              </div>
            </div>
          </div>

          {error && <div className="error-toast"><AlertCircle size={16}/> {error}</div>}
        </section>

        {/* ── Stats Row ────────────────────────────────────────── */}
        {results && results.length > 0 && (
          <div className="stats-row">
            <StatCard icon={Database} title="Tests Completed" value={`${successes.length}/${totalRuns}`} accent="#06b6d4" />
            <StatCard icon={Zap} title="Fastest Overall" value={fastest ? `${fastest.execution_time.toFixed(4)}s` : '—'} sub={fastest ? label(fastest.algorithm) : ''} accent="#10b981" />
            <StatCard icon={Box} title="Algorithms" value={algosInResults.length} accent="#8b5cf6" />
            <StatCard icon={Activity} title="Regressions" value={regressions} accent={regressions > 0 ? '#ef4444' : '#10b981'} />
          </div>
        )}

        {/* ── Results Panel ────────────────────────────────────── */}
        {results && results.length > 0 && (
          <div className="results-container slide-up">
            <div className="results-header-actions">
              <div className="tab-bar">
                {[ { key: 'chart', label: 'Time Chart', icon: TrendingUp },
                   { key: 'memory', label: 'Memory Chart', icon: Database },
                   { key: 'table', label: 'Data Table',  icon: BarChart3 },
                ].map((tab) => {
                  const Icon = tab.icon;
                  return (
                    <button key={tab.key} className={`tab ${activeTab === tab.key ? 'active' : ''}`}
                      onClick={() => setActiveTab(tab.key)}>
                      <Icon size={16} /> {tab.label}
                    </button>
                  )
                })}
              </div>
              
              <div className="flex gap-3 items-center">
                {(activeTab === 'chart' || activeTab === 'memory') && (
                  <label className="toggle-label" title="Use Logarithmic Scale">
                    <input type="checkbox" checked={useLogScale} onChange={e => setUseLogScale(e.target.checked)} />
                    <span className="toggle-switch"></span>
                    Log Scale
                  </label>
                )}
                <button className="btn btn-ghost btn-sm" onClick={exportData} title="Export CSV">
                  <Download size={16}/> Export
                </button>
              </div>
            </div>

            {/* ── Time Chart ──────────────────────────────────── */}
            {activeTab === 'chart' && (
              <section className="panel chart-panel fade-in">
                <div className="chart-container">
                  <ResponsiveContainer width="100%" height={450}>
                    <AreaChart data={chartData} margin={{ top: 20, right: 30, left: 20, bottom: 20 }}>
                      <defs>
                        {algosInResults.map((algo) => (
                          <linearGradient key={algo} id={`grad-${algo}`} x1="0" y1="0" x2="0" y2="1">
                            <stop offset="5%" stopColor={algoColorMap[algo]} stopOpacity={0.35} />
                            <stop offset="95%" stopColor={algoColorMap[algo]} stopOpacity={0} />
                          </linearGradient>
                        ))}
                      </defs>
                      <CartesianGrid strokeDasharray="3 3" stroke="var(--grid-line)" vertical={false} />
                      <XAxis dataKey="input_size" stroke="var(--text-muted)" tick={{ fill: 'var(--text-secondary)', fontSize: 12 }} />
                      <YAxis scale={useLogScale ? 'log' : 'auto'} domain={useLogScale ? ['auto', 'auto'] : [0, 'auto']} 
                        stroke="var(--text-muted)" tick={{ fill: 'var(--text-secondary)', fontSize: 12 }}
                        tickFormatter={(v) => v.toFixed(useLogScale ? 6 : 4)} />
                      <Tooltip contentStyle={{ background: 'var(--bg-tooltip)', border: '1px solid var(--border)', borderRadius: '14px', color: 'var(--text-primary)', boxShadow: '0 12px 40px rgba(0,0,0,0.5)', backdropFilter: 'blur(16px)' }}
                        formatter={(value) => [`${Number(value).toFixed(6)}s`, '']} labelFormatter={(l) => `Input Size: ${l}`} />
                      <Legend wrapperStyle={{ paddingTop: '20px' }} formatter={(v) => <span style={{color: 'var(--text-secondary)'}}>{label(v)}</span>} />
                      {algosInResults.map((algo) => (
                        <Area key={algo} type="monotone" dataKey={algo} stroke={algoColorMap[algo]} strokeWidth={3}
                          fill={`url(#grad-${algo})`} dot={{ r: 4, strokeWidth: 2, fill: 'var(--bg-base)' }}
                          activeDot={{ r: 7, strokeWidth: 2 }} name={algo} animationDuration={800} />
                      ))}
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </section>
            )}

            {/* ── Memory Chart ──────────────────────────────────── */}
            {activeTab === 'memory' && (
              <section className="panel chart-panel fade-in">
                <div className="chart-container">
                  <ResponsiveContainer width="100%" height={450}>
                    <BarChart data={chartData} margin={{ top: 20, right: 30, left: 20, bottom: 20 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="var(--grid-line)" vertical={false} />
                      <XAxis dataKey="input_size" stroke="var(--text-muted)" tick={{ fill: 'var(--text-secondary)', fontSize: 12 }} />
                      <YAxis scale={useLogScale ? 'log' : 'auto'} domain={useLogScale ? ['auto', 'auto'] : [0, 'auto']} 
                         stroke="var(--text-muted)" tick={{ fill: 'var(--text-secondary)', fontSize: 12 }} 
                         tickFormatter={(v) => (v/1024).toFixed(1)} label={{ value: 'Peak Memory (KB)', angle: -90, position: 'insideLeft', fill: 'var(--text-muted)' }}/>
                      <Tooltip contentStyle={{ background: 'var(--bg-tooltip)', border: '1px solid var(--border)', borderRadius: '14px', color: 'var(--text-primary)' }}
                        formatter={(value) => [`${(Number(value)/1024).toFixed(2)} KB`, '']} labelFormatter={(l) => `Input Size: ${l}`} />
                      <Legend wrapperStyle={{ paddingTop: '20px' }} formatter={(v) => <span style={{color: 'var(--text-secondary)'}}>{label(v.replace('_mem', ''))}</span>} />
                      {algosInResults.map((algo) => (
                        <Bar key={algo} dataKey={`${algo}_mem`} fill={algoColorMap[algo]} radius={[6, 6, 0, 0]} name={`${algo}_mem`} animationDuration={800} />
                      ))}
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </section>
            )}

            {/* ── Table ───────────────────────────────────────── */}
            {activeTab === 'table' && (
              <section className="panel table-panel fade-in">
                <div className="table-wrapper">
                  <table className="data-table">
                    <thead>
                      <tr><th>Algorithm</th><th>Input Size</th><th>Time (s)</th><th>Peak Memory</th><th>Status</th></tr>
                    </thead>
                    <tbody>
                      {results.map((r, i) => (
                        <tr key={i} className={r.regression ? 'regression-row' : ''}>
                          <td>
                            <span className="algo-badge" style={{ '--badge-color': algoColorMap[r.algorithm] || 'var(--text-muted)' }}>
                              {label(r.algorithm)}
                            </span>
                          </td>
                          <td className="mono">{r.input_size.toLocaleString()}</td>
                          <td className="mono">{r.status === 'success' ? r.execution_time.toFixed(6) : '—'}</td>
                          <td className="mono">{r.status === 'success' ? (r.peak_memory/1024).toFixed(2) + ' KB' : '—'}</td>
                          <td>
                            {r.status !== 'success' ? <span className="badge error">Failed: {r.error || r.status}</span> :
                             r.regression ? <span className="badge warning">🔴 +{r.regression_pct}%</span> :
                             <span className="badge ok">✅ Normal</span>}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            )}

            {/* ── Suggestions ─────────────────────────────────── */}
            {suggestions.length > 0 && (
              <section className="panel suggestions-panel mt-6 fade-in" style={{ animationDelay: '0.1s' }}>
                <div className="panel-header">
                  <h2 className="panel-title"><Zap size={18} className="text-warning"/> AI Insights</h2>
                </div>
                <div className="suggestions-grid">
                  {suggestions.map((s, i) => (
                    <div key={i} className={`suggestion-card severity-${s.severity}`}>
                      <div className="suggestion-header">
                        <span className="suggestion-icon">{s.icon}</span>
                        <span className="suggestion-type">{s.type}</span>
                      </div>
                      <h3 className="suggestion-title">{s.title}</h3>
                      <p className="suggestion-message">{s.message}</p>
                    </div>
                  ))}
                </div>
              </section>
            )}
          </div>
        )}

        {/* ── Empty State ──────────────────────────────────────── */}
        {!results && !loading && (
          <section className="empty-state fade-in">
            <div className="empty-visual">
              <div className="empty-ring ring-1" />
              <div className="empty-ring ring-2" />
              <div className="empty-ring ring-3" />
              <div className="empty-icon-inner">
                <Activity size={32} />
              </div>
            </div>
            <h2>Ready for Analysis</h2>
            <p>Select algorithms or define your own, configure input sizes, and let the benchmarking engine crunch the data.</p>
          </section>
        )}
      </main>

      <footer className="footer">
        <p>AlgoBench PRO &bull; High Performance Computing &bull; Full-Stack Platform</p>
      </footer>
    </div>
  );
}

export default App;
