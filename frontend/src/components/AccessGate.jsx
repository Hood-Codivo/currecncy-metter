import React, {useEffect, useState} from 'react';
import {apiFetch, setAccessToken} from '../api';

export default function AccessGate({children}) {
  const [state,setState]=useState('checking');
  const [error,setError]=useState('');
  const [code,setCode]=useState('');
  async function check(){
    setState('checking');setError('');
    try {
      const response=await apiFetch('/api/access');
      if(response.status===401){setState('locked');return;}
      if(!response.ok)throw Error('Backend is unavailable. Check the Render service and frontend API URL.');
      const result=await response.json();
      if(!result.authorized)throw Error('Unexpected response. Check VITE_API_BASE_URL.');
      setCode('');setState('open');
    }catch{setError('Cannot reach the backend. Check its URL, CORS configuration and deployment status.');setState('error');}
  }
  useEffect(()=>{
    const lock=()=>{setAccessToken('');setState('locked');};
    window.addEventListener('currency-meter-unauthorized',lock);check();
    return ()=>window.removeEventListener('currency-meter-unauthorized',lock);
  },[]);
  if(state==='open')return <><div style={{textAlign:'right',padding:'8px 36px'}}><button onClick={()=>{setAccessToken('');setState('locked');}}>Lock dashboard</button></div>{children}</>;
  return <main style={{maxWidth:540,paddingTop:80}}><section className="panel" style={{padding:28}}><h1>Currency Pulse</h1><p>{state==='checking'?'Connecting to your backend…':'Enter your dashboard access code.'}</p><p className="small" style={{margin:'12px 0'}}>Use DASHBOARD_ACCESS_TOKEN from your Render service’s environment settings. This is not your Twelve Data API key.</p><form onSubmit={e=>{e.preventDefault();setAccessToken(code);check();}}><label>Access code<input aria-label="Dashboard access code" type="password" autoComplete="current-password" value={code} onChange={e=>setCode(e.target.value)} required style={{display:'block',width:'100%',padding:12,margin:'12px 0'}}/></label><button disabled={state==='checking'}>Open dashboard</button></form>{error&&<p role="alert" style={{color:'#ed7f91',marginTop:12}}>{error}</p>}{state==='error'&&<button onClick={check}>Retry connection</button>}</section></main>;
}
