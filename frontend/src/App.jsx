import {apiFetch} from './api';
import React, { useEffect, useState } from 'react';
import { renderSessions, setTimezone } from './sessions';
import StudyPanel from './components/StudyPanel';

const currencies = ['EUR', 'USD', 'GBP', 'JPY', 'CHF', 'CAD', 'AUD', 'NZD'];
const colors = ['#5ce0b1', '#6aa7ff', '#b49aff', '#ed7f91', '#eac56d', '#efaa78', '#64d2df', '#d393d5'];
const zones = ['Africa/Lagos', 'UTC', 'Europe/London', 'America/New_York', 'Asia/Tokyo', 'Australia/Sydney'];

async function readJson(url, options = {}) {
  const response = await apiFetch(url, options);
  const payload = await response.json();
  if (!response.ok) throw Error(typeof payload.detail === 'string' ? payload.detail : `API error ${response.status}`);
  return payload;
}

function Sessions({ zone }) {
  useEffect(() => {
    setTimezone(zone);
    renderSessions();
    const timer = setInterval(() => renderSessions(), 1000);
    return () => clearInterval(timer);
  }, [zone]);
  return <section className="panel sessions">
    <div className="panelhead"><div><h2>Forex trading sessions</h2><p>Current clock · independent of displayed candle history</p></div><span id="wallclock" /></div>
    <div className="sessiongrid" id="sessions" />
    <div className="sessionfooter"><span id="overlap" /><span>Indicative weekday windows · holidays and broker hours may differ</span></div>
  </section>;
}

export default function App() {
  const [zone, setZone] = useState(() => {
    try {
      const saved = localStorage.getItem('currency-pulse-timezone');
      return zones.includes(saved) ? saved : 'Africa/Lagos';
    } catch { return 'Africa/Lagos'; }
  });
  const [mode, setMode] = useState('live');
  const [view, setView] = useState('study');
  const [lookback, setLookback] = useState(4);
  const [baseline, setBaseline] = useState('basket');
  const [step, setStep] = useState(0);
  const [paused, setPaused] = useState(true);
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [status, setStatus] = useState(null);
  const [statusError, setStatusError] = useState('');
  const [refreshError, setRefreshError] = useState('');
  const [requesting, setRequesting] = useState(false);
  const [hidden, setHidden] = useState([]);
  const [clock, setClock] = useState(Date.now());

  useEffect(() => { try { localStorage.setItem('currency-pulse-timezone', zone); } catch {} }, [zone]);
  useEffect(() => {
    if (paused || mode !== 'demo') return;
    const timer = setInterval(() => setStep(s => (s + 1) % 10001), 5000);
    return () => clearInterval(timer);
  }, [paused, mode]);

  useEffect(() => {
    const controller = new AbortController();
    const poll = async () => {
      try {
        const result = await readJson('/api/market/status', { signal: controller.signal });
        setStatus(result);
        setStatusError('');
        setClock(Date.now());
      } catch (e) {
        if (e.name !== 'AbortError') setStatusError('Backend status unavailable. Check that FastAPI is running.');
      }
    };
    poll();
    const timer = setInterval(poll, 5000);
    return () => { controller.abort(); clearInterval(timer); };
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setData(null);
    setError('');
    const url = mode === 'live'
      ? `/api/market/strength?baseline=${baseline}&lookback=${lookback}`
      : `/api/strength?baseline=${baseline}&step=${step}`;
    readJson(url, { signal: controller.signal }).then(setData).catch(e => {
      if (e.name !== 'AbortError') { setError(e.message); setPaused(true); }
    });
    return () => controller.abort();
  }, [mode, baseline, lookback, step, status?.last_success]);

  async function refresh() {
    setRequesting(true);
    setRefreshError('');
    try { setStatus(await readJson('/api/market/refresh', { method: 'POST' })); }
    catch (e) { setRefreshError(e.message); }
    finally { setRequesting(false); }
  }

  const points = data?.points || [];
  const latest = points.at(-1)?.values;
  const ranked = latest ? currencies.map((c, i) => ({ c, i, value: latest[c] })).sort((a, b) => b.value - a.value) : [];
  const max = Math.max(.1, ...points.flatMap(p => Object.values(p.values).map(Math.abs))) * 1.1;
  const time = t => new Intl.DateTimeFormat('en-GB', { timeZone: zone, hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).format(new Date(t));
  const fullTime = t => new Date(t).toLocaleString('en-GB', { timeZone: zone });
  const cooldown = Math.max(0, Math.ceil(((status?.next_refresh_at || 0) * 1000 - clock) / 60000));
  const stale = mode === 'live' && points.length > 0 && clock - Date.parse(points.at(-1).timestamp) > 1800000;
  const label = mode === 'demo' ? 'SIMULATED PRICES' : !data ? 'LIVE DATA · NOT LOADED' : stale ? 'TWELVE DATA · STALE CACHE' : 'TWELVE DATA · COMPLETED M15';

  return <>
    <header><div className="brand"><span className="logo">≋</span>Currency Pulse<small>FOREX STRENGTH MONITOR</small></div><span className="badge">{label}</span></header>
    <main>
      <div className="heading"><div><h1>The market, in perspective.</h1><p>Eight currencies · 28 pairs · M15 analysis</p></div>
        <div className="toolbar">
          <label>Source <select aria-label="Source" value={mode} onChange={e => { setMode(e.target.value); setPaused(true); if(e.target.value==='demo')setView('monitor'); }}><option value="live">Twelve Data</option><option value="demo">Simulated demo</option></select></label>
          <label>Timezone <select value={zone} onChange={e => setZone(e.target.value)}>{zones.map(z => <option key={z}>{z}</option>)}</select></label>
          {mode === 'demo' && <><button onClick={() => setPaused(!paused)}>{paused ? '▶ Play demo' : 'Ⅱ Pause demo'}</button><button onClick={() => setStep(s => (s + 1) % 10001)}>Next candle</button></>}
        </div>
      </div>
      <nav className="view-tabs" aria-label="Workspace view"><button aria-pressed={view==='monitor'} onClick={()=>setView('monitor')}>Live monitor</button><button disabled={mode!=='live'} aria-pressed={view==='study'} onClick={()=>setView('study')}>Study & replay</button></nav>
      {mode === 'live' && <section className="panel" style={{ marginTop: 22 }}>
        <div className="panelhead"><div><h2>Market-data connection</h2><p>{status?.configured ? 'Backend key configured · shared with Telegram bot' : 'Waiting for backend key configuration'}</p></div>
          <button disabled={requesting || !status?.configured || status.running || cooldown > 0 || !!statusError} onClick={refresh}>{requesting ? 'Starting…' : status?.running ? `Fetching ${status.completed_pairs}/28` : 'Fetch live prices'}</button>
        </div>
        <div className="method" aria-live="polite">
          {status?.running ? `Collecting all 28 pairs gradually (about 7 minutes). Completed: ${status.completed_pairs}/28. The last complete basket stays visible during collection.` : cooldown ? `Next provider refresh available in about ${cooldown} minute(s).` : 'Fetch a complete basket on demand. Chart controls and page reloads use the cache, not provider credits.'}
          <br />{status && `Meter requests today: ${status.requests_today}/${status.daily_request_budget} local budget. Shared account limits may be reached sooner.`}
          {status?.last_success && <><br />Last complete fetch: {fullTime(status.last_success * 1000)} · {zone}</>}
          {(statusError || refreshError || status?.error) && <p role="alert" style={{ color: '#ed7f91' }}>{statusError || refreshError || status.error}</p>}
          {stale && <p role="status" style={{ color: '#eac56d' }}>The newest completed candle is over 30 minutes old. It may be a closed market or delayed data; these are cached historical readings.</p>}
        </div>
      </section>}
      {view==='study' && mode==='live' ? <StudyPanel zone={zone} refreshToken={status?.last_success}/> : <>
      <Sessions zone={zone} />
      <div className="summary">
        <div className="card"><div className="eyebrow">Strongest</div><div className="big">{ranked[0]?.c || '—'}</div></div>
        <div className="card"><div className="eyebrow">Weakest</div><div className="big">{ranked.at(-1)?.c || '—'}</div></div>
        <div className="card"><div className="eyebrow">Pair coverage</div><div className="big">{data ? '28 / 28' : '—'}</div></div>
        <div className="card"><div className="eyebrow">Timeframe</div><div className="big">15 minutes</div></div>
      </div>
      {error && <p role="alert" style={{ color: '#ed7f91', marginBottom: 16 }}>{error}</p>}
      <div className="layout"><section className="panel">
        <div className="panelhead"><div><h2>Currency strength over time</h2><p>OHLC pressure points · experimental v2 · {mode==='demo'?4:lookback} bar smoothing</p></div>
          <label>Baseline <select aria-label="Baseline" value={baseline} onChange={e => setBaseline(e.target.value)}><option value="basket">Basket</option>{currencies.map(c => <option key={c}>{c}</option>)}</select></label>
        </div>
        {mode === 'live' && <label style={{ display: 'block', padding: '0 23px 10px' }}>Smoothing window <select aria-label="Smoothing window" value={lookback} onChange={e => setLookback(Number(e.target.value))}><option value={1}>15 minutes</option><option value={4}>1 hour</option><option value={16}>4 hours</option></select></label>}
        {!data ? <p style={{ padding: 24 }}>{error ? 'No chart data available for this source.' : 'Loading calculations…'}</p> : <svg viewBox="0 0 900 380" role="img" aria-label="Currency strength chart">
          {[-1, -.5, 0, .5, 1].map(v => <g key={v}><line x1="60" x2="850" y1={170 - v * 140} y2={170 - v * 140} stroke="#304154" /><text x="8" y={174 - v * 140} fill="#8695a7" fontSize="11">{(v * max).toFixed(2)}</text></g>)}
          {currencies.map((c, k) => !hidden.includes(c) && <polyline key={c} points={points.map((p, i) => `${60 + i * 790 / Math.max(1, points.length - 1)},${170 - p.values[c] / max * 140}`).join(' ')} fill="none" stroke={colors[k]} strokeWidth="2.4"><title>{c}: {latest?.[c].toFixed(4)}</title></polyline>)}
          {points.map((p, i) => i % 4 === 0 && <text key={p.timestamp} x={60 + i * 790 / Math.max(1, points.length - 1)} y="340" textAnchor="middle" fill="#8695a7" fontSize="11">{time(p.timestamp)}</text>)}
        </svg>}
        <div className="legend">{currencies.map((c, i) => <button key={c} aria-pressed={!hidden.includes(c)} style={{ opacity: hidden.includes(c) ? .4 : 1 }} onClick={() => setHidden(h => h.includes(c) ? h.filter(x => x !== c) : [...h, c])}><span className="dot" style={{ background: colors[i] }} />{c}</button>)}</div>
        <div className="chartfoot"><span>{zone}</span><span>{points.length ? `${mode === 'demo' ? 'Demo' : 'Candle'} close: ${fullTime(points.at(-1).timestamp)}` : 'No data'}</span></div>
        {data?.gaps_in_window > 0 && <p className="method">{data.gaps_in_window} time gap(s) in this window. Points are spaced by observation; the chart is not a continuous time axis.</p>}
        {data?.excluded_unaligned_timestamps > 0 && <p className="method">{data.excluded_unaligned_timestamps} unmatched timestamp(s) excluded to keep all 28 pairs synchronized.</p>}
      </section>
      <section className="panel"><div className="panelhead"><div><h2>Relative strength ranking</h2><p>Signed values · selected baseline</p></div></div><div className="meters">{ranked.map(r => <div className="meter" key={r.c}><div className="meterlabel"><strong>{r.c}</strong><span>{r.value >= 0 ? '+' : ''}{r.value.toFixed(3)}</span></div><div className="track"><div className="fill" style={{ background: colors[r.i], width: `${Math.abs(r.value) / max * 50}%`, marginLeft: `${r.value < 0 ? 50 - Math.abs(r.value) / max * 50 : 50}%` }} /></div></div>)}</div></section></div>
      <section className="panel" style={{ marginTop: 20 }}><div className="panelhead"><h2>Calculation model</h2></div><div className="method">OHLC pressure v2 combines 40% normalized candle body, 40% normalized close-to-close movement and 20% wick imbalance in log-price space. Signed pair scores are aggregated across seven counterparts ÷ 8 and averaged over the selected smoothing window. The selected baseline is subtracted from every currency. A currency-level EMA oscillator and recent-turn AND gates drive the study entries. This is an experimental model inspired by the research, not a verified T-WIN formula.<br />{mode === 'live' ? 'Only synchronized completed M15 candles from Twelve Data are used. Missing pairs block snapshot replacement. Fetching is manual and paced; no order execution is connected.' : 'Demo prices are synthetic and anchored to 2 November 2026. Each demo step advances 15 minutes. Demo values are never used as a fallback for provider failures.'}</div></section>
      </>}
    </main>
  </>;
}
