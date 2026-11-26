import {apiFetch} from '../api';
import BacktestPanel from './BacktestPanel';
import React, {useEffect, useState} from 'react';

const colors = {EUR:'#5ce0b1',USD:'#6aa7ff',GBP:'#b49aff',JPY:'#ed7f91',CHF:'#eac56d',CAD:'#efaa78',AUD:'#64d2df',NZD:'#d393d5'};
const number = (v, digits=3) => v == null ? '—' : Number(v).toFixed(digits);
const signed = (v, digits=3) => v == null ? '—' : `${v>0?'+':''}${number(v,digits)}`;
const Chip = ({currency}) => <span className="currency-chip" style={{color:colors[currency]||'#8695a7'}}>{currency || 'Tied'}</span>;

export default function StudyPanel({zone, refreshToken}) {
  const [settings,setSettings]=useState({lookback:4,confirmation:2,minimum_gap:10,maximum_hold:8,cost_bps:0});
  const [asOf,setAsOf]=useState(null);
  const [data,setData]=useState(null);
  const [error,setError]=useState('');
  const [loading,setLoading]=useState(false);
  const [currency,setCurrency]=useState('all');
  const [changesOnly,setChangesOnly]=useState(true);
  const [showAll,setShowAll]=useState(false);

  useEffect(()=>{
    const controller=new AbortController();
    const params=new URLSearchParams(settings);
    if(asOf!==null) params.set('as_of',asOf);
    setLoading(true);setError('');
    apiFetch(`/api/study?${params}`,{signal:controller.signal}).then(async response=>{
      const payload=await response.json();
      if(!response.ok) throw Error(typeof payload.detail==='string'?payload.detail:'Invalid study settings.');
      return payload;
    }).then(setData).catch(e=>{if(e.name!=='AbortError'){setError(e.message);setData(null);}}).finally(()=>{if(!controller.signal.aborted)setLoading(false);});
    return ()=>controller.abort();
  },[settings,asOf,refreshToken]);

  const stamp=t=>new Date(t).toLocaleString('en-GB',{timeZone:zone,day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit'});
  function apply(event){
    event.preventDefault();
    const form=new FormData(event.currentTarget);
    setSettings(Object.fromEntries([...form].map(([k,v])=>[k,Number(v)])));
    setAsOf(null);
  }
  const rows=data?.rows || [];
  const current=data?.current;
  const timeline=[...rows].reverse().filter(row=>!changesOnly||row.leader_changed||row.weakest_changed||row.zero_crossings.length||row.segment_start).filter(row=>currency==='all'||row.strongest===currency||row.weakest===currency||row.zero_crossings.some(e=>e.currency===currency));
  const rankRows=current?Object.keys(current.values).sort((a,b)=>current.ranks[a]-current.ranks[b]):[];
  const currentRun=data?.current_leader_run;
  const index=data?data.available_timestamps.indexOf(data.current.timestamp):-1;
  const maxIndex=(data?.available_timestamps.length || 1)-1;
  const move=next=>{if(!data)return;setAsOf(Math.floor(Date.parse(data.available_timestamps[Math.max(0,Math.min(maxIndex,next))])/1000));};
  const trades=data?[...data.events].reverse():[];
  const smallSample=data&&(data.summary.session_dates<20||data.summary.completed_paper_events<30);
  const freshAtRender=data&&Date.now()-Date.parse(data.summary.latest_stored_close)<=1800000;

  return <div className="study-desk" aria-busy={loading}>
    <section className="study-intro"><div><div className="eyebrow">RESEARCH WORKSPACE</div><h1>Study the strength cycle.</h1><p>See when leadership changes, how long it persists, and what happens next.</p></div><span className="badge">OHLC PRESSURE V2 · EXPERIMENTAL</span></section>
    <section className="panel study-settings">
      <div className="panelhead"><div><h2>Define the experiment</h2><p>M15 observations; smoothing window is independent of the main chart’s baseline.</p></div><span className="small">Changes use saved data · zero provider credits</span></div>
      <form onSubmit={apply} className="study-form">
        <label>OHLC smoothing window<select name="lookback" defaultValue={4}><option value={1}>15 minutes</option><option value={4}>1 hour</option><option value={16}>4 hours</option></select></label>
        <label>Confirmation closes<input name="confirmation" type="number" min="1" max="8" step="1" defaultValue="2" required/></label>
        <label>Minimum strength gap<input name="minimum_gap" type="number" min="0" max="175" step="1" defaultValue="10" required/></label>
        <label>Maximum paper hold<select name="maximum_hold" defaultValue={8}><option value={2}>30 minutes</option><option value={4}>60 minutes</option><option value={8}>120 minutes</option><option value={16}>240 minutes</option><option value={32}>480 minutes</option></select></label>
        <label>Round-trip costs (bps)<input name="cost_bps" type="number" min="0" max="100" step="0.1" defaultValue="0" required/></label>
        <button disabled={loading} type="submit">{loading?'Calculating…':'Apply study settings'}</button>
      </form>
      <p className="study-note">The minimum candidate gap is in OHLC pressure points. V2 replaces the old return formula; its 0.03 threshold no longer applies. These are adjustable research assumptions, not formulas or thresholds verified from T-WIN. Zero costs means gross returns.</p>
    </section>
    {error&&<p role="alert" className="study-warning">{error}</p>}
    {!data&&!error&&<p className="study-note">Reading stored M15 history…</p>}
    {data&&<>
      <div className="study-notices" aria-live="polite">
        <p>{data.summary.observations} aligned observations · {stamp(data.summary.start)} → {stamp(data.summary.end)} ({zone}) · {data.summary.session_dates} UTC dates · {data.summary.data_breaks} gap(s).</p>
        {data.summary.excluded_weekend_closes>0&&<p className="study-warning">{data.summary.excluded_weekend_closes} stored candle(s) outside the approximate forex trading week were excluded. The source supplied weekend timestamps; verify provider/broker history before relying on results.</p>}
        {smallSample&&<p className="study-warning">Limited sample: use this to inspect behaviour, not establish a reliable entry rule or holding time. Gather more sessions and test untouched data before drawing conclusions.</p>}
        {!freshAtRender&&<p className="study-warning">Stored data is over 30 minutes old. This is historical study, not a current entry or exit alert.</p>}
      </div>
      <section className="panel replay-controls">
        <div><h2>{asOf===null?'Latest stored observation':'Historical replay'}</h2><p>{stamp(current.timestamp)} · all metrics and outcomes stop here</p></div>
        <div className="replay-buttons"><button disabled={loading||index<=0} onClick={()=>move(index-1)}>← Previous M15</button><button disabled={loading||index>=maxIndex} onClick={()=>move(index+1)}>Next M15 →</button><button disabled={loading||asOf===null} onClick={()=>setAsOf(null)}>Latest saved</button></div>
        <label className="replay-slider">Replay position<input aria-label="Replay observation" type="range" min="0" max={maxIndex} value={Math.max(0,index)} disabled={loading} onChange={e=>move(Number(e.target.value))}/></label>
      </section>
      <div className="summary study-summary">
        <div className="card"><div className="eyebrow">Strongest at selected close</div><div className="big"><Chip currency={current.strongest}/></div><p>First seen {stamp(currentRun.start)}<br/>{currentRun.closes} consecutive close(s) · observed ≥{currentRun.elapsed_minutes} min{!currentRun.start_observed?' · start outside sample':''}</p></div>
        <div className="card"><div className="eyebrow">Weakest at selected close</div><div className="big"><Chip currency={current.weakest}/></div><p>{data.current_weakest_run.closes} consecutive close(s)<br/>Observed ≥{data.current_weakest_run.elapsed_minutes} minutes</p></div>
        <div className="card"><div className="eyebrow">Strength separation</div><div className="big">{number(current.gap)}</div><p>{current.gap_change===null?'No preceding contiguous observation':current.gap_change>0?'Widening':current.gap_change<0?'Narrowing':'Unchanged'} · Δ {signed(current.gap_change)}<br/>Smoothing: {data.lookback_bars*15} minutes</p></div>
        <div className="card"><div className="eyebrow">Experimental setup state</div><div className="big" style={{fontSize:21}}>{current.rule_state}</div><p>{current.confirmation_closes}/{data.confirmation} confirming closes<br/>{current.sessions.join(' + ')||'Outside major sessions'}</p></div>
      </div>
      <section className="panel"><div className="panelhead"><div><h2>Currency oscillator and entry gates</h2><p>Pressure minus EMA(8) · {current.model_ready?'Model warmed up':'Warming up: eight pressure observations required'} · direction flips drive exits</p></div></div>
        <p className="study-note">Candidate: {current.candidate_strong&&current.candidate_weak?`${current.candidate_strong} long / ${current.candidate_weak} short · gap ${number(current.candidate_gap,2)} / minimum ${data.minimum_gap} · ${current.candidate_gap>=data.minimum_gap?'gap passes':'gap too small'}`:'No unique pair passes all gates'}. Rankings below remain descriptive; the highest/lowest currencies are not automatically traded.</p>
        <div className="table-scroll"><table><thead><tr><th>Currency</th><th>Pressure</th><th>Oscillator</th><th>Direction</th><th>Long gate</th><th>Short gate</th><th>Current turn</th></tr></thead><tbody>{rankRows.map(c=><tr key={c}><td><Chip currency={c}/></td><td>{signed(current.values[c],2)}</td><td>{signed(current.oscillator[c],2)}</td><td>{current.direction_state[c]>0?'Positive':current.direction_state[c]<0?'Negative':'Neutral'}</td>{['long','short'].map(side=><td key={side}>{current.gates[c][side].pass?'PASS':Object.entries(current.gates[c][side]).filter(([k,v])=>k!=='pass'&&!v).map(([k])=>k.replaceAll('_',' ')).join(', ')}</td>)}<td>{current.turns[c].divergence===1?'Bullish divergence':current.turns[c].divergence===-1?'Bearish divergence':current.turns[c].crossing===1?'Crossed up':current.turns[c].crossing===-1?'Crossed down':'—'}</td></tr>)}</tbody></table></div>
        <p className="study-note">All gates must agree: eight-observation warm-up, oscillator ≥1 for long or ≤−1 for short, slope ≥0.5 in the chosen direction, |pressure| ≤60, and a matching crossover or four-bar endpoint divergence within the last four observations. These fixed assumptions are not optimized or verified T-WIN rules.</p>
      </section>
      <div className="study-two">
        <section className="panel"><div className="panelhead"><div><h2>What changed at this close?</h2><p>Positive rank change means the currency moved up.</p></div></div><div className="table-scroll"><table><thead><tr><th>Currency</th><th>Rank</th><th>Rank Δ</th><th>Strength</th><th>Strength Δ</th><th>Positive crosses</th></tr></thead><tbody>{rankRows.map(c=><tr key={c}><td><Chip currency={c}/></td><td>{current.ranks[c]}</td><td>{signed(current.rank_change[c],0)}</td><td>{signed(current.values[c])}</td><td>{signed(current.strength_change[c])}</td><td>{current.breadth[c]} / 7</td></tr>)}</tbody></table></div><p className="study-note">Zero crossings: {current.zero_crossings.length?current.zero_crossings.map(e=>`${e.currency} → ${e.direction}`).join(', '):'none on this close'}. Breadth counts positive returns against the seven counterparts.</p></section>
        <section className="panel"><div className="panelhead"><div><h2>How long did leadership last?</h2><p>Measured runs that began and ended within the sample.</p></div></div><div className="table-scroll"><table><thead><tr><th>Currency</th><th>Leader share</th><th>Finished runs</th><th>Median</th><th>Longest</th></tr></thead><tbody>{data.currency_durations.map(r=><tr key={r.currency}><td><Chip currency={r.currency}/></td><td>{number(r.share_pct,0)}%</td><td>{r.completed_runs}</td><td>{r.median_minutes==null?'—':`${r.median_minutes}m`}</td><td>{r.longest_minutes==null?'—':`${r.longest_minutes}m`}</td></tr>)}</tbody></table></div><p className="study-note">Ongoing runs, runs already in progress at the sample start, and data-gap endings are excluded from duration statistics. A median is historical, not a countdown to exit.</p></section>
      </div>
      <section className="panel"><div className="panelhead"><div><h2>Session patterns</h2><p>Observed behaviour by session, not evidence that a session caused it.</p></div></div><div className="table-scroll"><table><thead><tr><th>Session</th><th>M15 observations</th><th>Most frequent leader(s)</th><th>Mean gap</th><th>Leader changes</th></tr></thead><tbody>{data.sessions.map(r=><tr key={r.session}><td>{r.session}</td><td>{r.observations}</td><td>{r.most_frequent_leaders.length?r.most_frequent_leaders.map(c=><Chip key={c} currency={c}/>):'No observations'}</td><td>{number(r.mean_gap)}</td><td>{r.leader_changes}</td></tr>)}</tbody></table></div><p className="study-note">Sessions use local city hours with daylight-saving adjustments. Each candle is assigned by its midpoint. Overlap candles appear in both sessions; rows are not independent. No economic-calendar/news filter is connected.</p></section>
      <section className="panel"><div className="panelhead"><div><h2>Entry, holding time and exit lab</h2><p>Investigate a repeatable rule instead of assuming the strongest currency is an entry.</p></div><span className="badge">{data.cost_bps===0?'GROSS · NO COSTS':`${data.cost_bps} BPS ASSUMED COST`}</span></div>
        <ol className="study-rules"><li><strong>Candidate:</strong> the same gated long/short currency pair persists for {data.confirmation} closes, with a pressure gap of at least {data.minimum_gap}. Each currency must pass oscillator, slope, non-extension and recent-turn checks after warm-up.</li><li><strong>Paper entry:</strong> wait one full M15 bar, then use the following bar’s open. Cancel if the setup has failed at the end of that delay.</li><li><strong>Paper exit:</strong> next available open after either stored currency direction flips against the position or {data.maximum_hold_bars*15} minutes have elapsed. No intrabar stop is simulated.</li></ol>
        <div className="table-scroll"><table><thead><tr><th>Holding horizon</th><th>Mature samples</th><th>Mean return</th><th>Median return</th><th>Positive outcomes</th></tr></thead><tbody>{data.horizons.map(h=><tr key={h.minutes}><td>{h.minutes} minutes</td><td>{h.samples}</td><td>{h.samples?`${signed(h.mean_return_pct)}%`:'Not enough history'}</td><td>{h.samples?`${signed(h.median_return_pct)}%`:'—'}</td><td>{h.samples?`${number(h.positive_pct,0)}%`:'—'}</td></tr>)}</tbody></table></div>
        <p className="study-note">These fixed-horizon outcomes ignore the exit rule to compare holding periods. Sample counts differ because later horizons need more future data. Events can overlap and are not independent trades or an equity curve. Returns use provider OHLC, exclude slippage and financing, and subtract only the entered round-trip cost. No leverage is assumed.</p>
        <p className="study-note">{data.summary.signals} candidate event(s), {data.summary.completed_paper_events} completed paper event(s). Observed median paper hold: {data.summary.median_paper_hold_minutes==null?'not available':`${data.summary.median_paper_hold_minutes} minutes`}. This is not a recommended holding time.</p>
        <div className="table-scroll"><table><thead><tr><th>Signal time</th><th>Pair / direction</th><th>Entry → exit</th><th>State / exit reason</th><th>Held</th><th>Return</th></tr></thead><tbody>{trades.slice(0,60).map(e=><tr key={`${e.signal_time}-${e.symbol}`}><td>{stamp(e.signal_time)}</td><td>{e.symbol}<br/><span className="small">{e.direction} · {e.strong} stronger than {e.weak}</span></td><td>{e.entry_time?stamp(e.entry_time):'No entry'}<br/>{e.exit_time?stamp(e.exit_time):'—'}</td><td>{e.status}<br/><span className="small">{e.exit_reason}</span></td><td>{e.holding_minutes==null?'—':`${e.holding_minutes}m`}</td><td>{e.return_pct==null?'—':`${signed(e.return_pct)}%`}</td></tr>)}{!trades.length&&<tr><td colSpan="6">No setup met these rules in the selected history. Lowering thresholds changes the experiment; it does not establish an edge.</td></tr>}</tbody></table></div>
      </section>
      <BacktestPanel key={`${JSON.stringify(settings)}-${asOf}-${refreshToken}`} settings={settings} asOf={asOf}/>
      <section className="panel"><div className="panelhead"><div><h2>Strength change journal</h2><p>Newest first · {timeline.length} matching observations · {zone}</p></div><div className="journal-controls"><label>Currency <select value={currency} onChange={e=>setCurrency(e.target.value)}><option value="all">All currencies</option>{Object.keys(colors).map(c=><option key={c}>{c}</option>)}</select></label><label><input type="checkbox" checked={changesOnly} onChange={e=>setChangesOnly(e.target.checked)}/> Changes only</label></div></div>
        <div className="table-scroll"><table><thead><tr><th>Close</th><th>Strongest</th><th>Weakest</th><th>Gap</th><th>Change</th><th>Session(s)</th><th>Study state</th></tr></thead><tbody>{(showAll?timeline:timeline.slice(0,20)).map(r=><tr key={r.timestamp}><td><button className="time-link" onClick={()=>setAsOf(r.t)}>{stamp(r.timestamp)}</button></td><td><Chip currency={r.strongest}/></td><td><Chip currency={r.weakest}/></td><td>{number(r.gap)}</td><td>{[r.segment_start?'History starts / resumes':null,r.leader_changed?'New strongest':null,r.weakest_changed?'New weakest':null,...r.zero_crossings.map(e=>`${e.currency} crossed ${e.direction}`)].filter(Boolean).join(' · ')||'Ranks stable'}</td><td>{r.sessions.join(' + ')||'Outside sessions'}</td><td>{r.rule_state}</td></tr>)}</tbody></table></div>
        {timeline.length>20&&<button className="journal-more" onClick={()=>setShowAll(!showAll)}>{showAll?'Show latest 20':'Show all matching observations'}</button>}
      </section>
      <details className="panel study-explainer"><summary>How to use this study without confusing a measurement with a signal</summary><p>Start with the journal and replay through each change. Check whether separation widened, whether strength was broad across counterparties, and whether leadership lasted beyond one candle. Compare the same rule over different sessions and holding horizons, including failed examples. Change one assumption at a time.</p><p>V2 uses log-space OHLC body, momentum and wick measurements, currency-level oscillators, causal endpoint divergence and explicit AND gates. The proprietary T-WIN equations remain unverified. Prior v1 results apply to a different formula and strategy. Session statistics are descriptive, and a small or tuned sample cannot establish expected future performance.</p><p>Study updates when a new complete basket is fetched. The provider connection remains manual and rate-limited. Until a fresh candle arrives, the desk cannot detect a new strength change.</p><p>References: <a href="https://www.tradingwithrayner.com/currency-strength-meter/" target="_blank" rel="noopener noreferrer">Currency-strength interpretation</a> · <a href="https://forexvitals.com/articles/currency-strength-methodology" target="_blank" rel="noopener noreferrer">Example of a distinct documented scoring model</a></p></details>
    </>}
  </div>;
}
