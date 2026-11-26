import React, {useState} from 'react';
import {apiFetch} from '../api';

const fmt = (n, digits=2) => n == null ? '—' : Number(n).toFixed(digits);
export default function BacktestPanel({settings, asOf}) {
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [period, setPeriod] = useState('evaluation');
  async function run(e) {
    e.preventDefault();
    const params = new URLSearchParams(new FormData(e.currentTarget));
    for (const key of ['lookback','confirmation','minimum_gap','maximum_hold']) params.set(key,settings[key]);
    if (asOf !== null) params.set('as_of',asOf);
    setBusy(true); setError(''); setResult(null);
    try {
      const response = await apiFetch(`/api/backtest?${params}`);
      const data = await response.json();
      if (!response.ok) throw Error(typeof data.detail === 'string' ? data.detail : 'Check backtest settings.');
      setResult(data);
    } catch(e) { setError(e.message); }
    finally { setBusy(false); }
  }
  const selected = result?.[period];
  const points = selected?.equity_curve || [];
  const low = points.reduce((v,p)=>Math.min(v,p.equity),selected?.initial_equity || 0);
  const high = points.reduce((v,p)=>Math.max(v,p.equity),selected?.initial_equity || 0);
  const line = points.map((p,i)=>`${30+i*940/Math.max(1,points.length-1)},${175-150*(p.equity-low)/(high-low||1)}`).join(' ');
  function download() {
    const url = URL.createObjectURL(new Blob([JSON.stringify(result,null,2)],{type:'application/json'}));
    const link = document.createElement('a'); link.href=url; link.download='currency-meter-ohlc-v2-backtest.json'; link.click(); URL.revokeObjectURL(url);
  }
  return <section className="panel">
    <div className="panelhead"><div><h2>Account backtest</h2><p>OHLC pressure v2 · one position at a time · USD account · next-open execution · saved prices only</p></div></div>
    <p className="study-note">Uses OHLC pressure v2 and the applied smoothing and gate settings above. Entry follows one full confirmation-delay bar; exits fill at the next open. Position size is a percentage of equity, not stop-loss risk. Costs below apply only to this account simulation.</p>
    <form onSubmit={run} className="study-form">
      <label>Starting USD<input name="initial_equity" type="number" min="1" max="1000000000" defaultValue="10000" required/></label>
      <label>Equity allocated (%)<input name="allocation_pct" type="number" min="0.1" max="100" step="0.1" defaultValue="25" required/></label>
      <label>Round-trip spread (bps)<input name="spread_bps" type="number" min="0" max="100" step="0.1" defaultValue="2" required/></label>
      <label>Slippage per side (bps)<input name="slippage_bps" type="number" min="0" max="100" step="0.1" defaultValue="0.5" required/></label>
      <label>Commission per side (bps)<input name="commission_bps" type="number" min="0" max="100" step="0.1" defaultValue="0" required/></label>
      <label>Final evaluation portion (%)<input name="evaluation_pct" type="number" min="10" max="50" defaultValue="30" required/></label>
      <button disabled={busy}>{busy?'Running…':'Run account backtest'}</button>
    </form>
    {error&&<p className="study-warning" role="alert">{error}</p>}
    {result&&<>
      {result.warnings.map(w=><p className="study-warning" key={w}>{w}</p>)}
      <p className="study-note">{result.observations} observations across {result.quality.utc_dates} UTC dates; {result.quality.observation_gaps} gap(s), {result.quality.excluded_weekend_closes} weekend closes excluded. Evaluation starts {result.evaluation_start}. Each period starts flat with its own initial balance; no automatic parameter search.</p>
      <label>Results period <select value={period} onChange={e=>setPeriod(e.target.value)}><option value="evaluation">Final evaluation</option><option value="development">Earlier development</option><option value="full">Full history</option></select></label>
      <div className="summary study-summary">
        <div className="card"><div className="eyebrow">Ending liquidation equity</div><div className="big">${fmt(selected.final_equity)}</div><p>{fmt(selected.return_pct)}% net return</p></div>
        <div className="card"><div className="eyebrow">Maximum M15 drawdown</div><div className="big">{fmt(selected.max_drawdown_pct)}%</div><p>Includes unrealized P&amp;L and estimated exit costs</p></div>
        <div className="card"><div className="eyebrow">Closed trades</div><div className="big">{selected.closed_trades}</div><p>{fmt(selected.win_rate_pct)}% winners · profit factor {fmt(selected.profit_factor)}</p></div>
      </div>
      <p className="study-note">{selected.start} → {selected.end}. {selected.open_position?'One open position remains marked to market.':'No open position.'} {selected.halted?'Stopped: incomplete history or depleted equity.':''} Profit factor is undefined when there are no realized losses.</p>
      <svg viewBox="0 0 1000 210" role="img" aria-label={`${period} equity curve in USD`} style={{width:'100%',maxHeight:280}}><title>USD equity by completed M15 observation</title><text x="30" y="18" fill="currentColor">${fmt(high)}</text><polyline points={line} fill="none" stroke="#5ce0b1" strokeWidth="2"/><text x="30" y="205" fill="currentColor">${fmt(low)} · observation order (time gaps compressed)</text></svg>
      <div className="table-scroll"><table><thead><tr><th>Pair</th><th>Entry UTC</th><th>Exit UTC</th><th>Exit reason</th><th>Costs USD</th><th>Net P&amp;L USD</th></tr></thead><tbody>{selected.trades.slice(-100).reverse().map(t=><tr key={t.entry_time}><td>{t.symbol} {t.direction}</td><td>{t.entry_time}</td><td>{t.exit_time}</td><td>{t.exit_reason}</td><td>{fmt(t.costs)}</td><td>{fmt(t.net_pnl)}</td></tr>)}{!selected.trades.length&&<tr><td colSpan="6">No completed trades in this period.</td></tr>}</tbody></table></div>
      <button onClick={download}>Download full results (JSON)</button>
    </>}
  </section>;
}
