import Calculator from './Calculator.jsx'
import Forecast from './Forecast.jsx'
import Portfolio from './Portfolio.jsx'
import AuthPage from './AuthPage.jsx'
import React,{useState,useEffect} from 'react'
import {createRoot} from 'react-dom/client'
import './style.css'

const fmt=(v,n=4)=>v==null?'—':v.toLocaleString('en-US',{minimumFractionDigits:n,maximumFractionDigits:n})
const signed=(v,n=2)=> (v>0?'+':'')+fmt(v,n)
const day=d=>new Date(d).toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'})
const val=r=>r.nav??r.bid
const tone=x=>x>0?'up':x<0?'down':''
const pct=a=>100*(val(a.at(-1))/val(a[0])-1)
function Graph({rows:history,mode,forecast}){
 const future=forecast?.points||[]
 const all=history.concat(future.map(p=>({date:p.date,nav:p.price})))
 const blue='#315eb9'
 const [hover,set]=useState(null)
 const [window,setWindow]=useState(null)
 const size=Math.min(window?.size??all.length,all.length)
 const start=Math.min(window?.start??0,all.length-size)
 const rows=all.slice(start,start+size)
 const boundary=history.length-1-start
 const split=Math.max(0,Math.min(size-1,boundary))
 const bars=mode==='Changes'
 const y=rows.map((r,i)=>{
   const j=start+i
   if(mode==='Price')return val(r)
   if(!bars)return 100*(val(r)/val(all[0])-1)
   return j?100*(val(r)/val(all[j-1])-1):0
 })
 const dates=rows.map(r=>Date.parse(r.date))
 const x=i=>rows.length===1?430:10+845*(dates[i]-dates[0])/(dates.at(-1)-dates[0])
 const low=Math.min(...y,bars?0:Infinity),high=Math.max(...y,bars?0:-Infinity),pad=(high-low||0.01)*.12
 const top=high+pad,bottom=low-pad
 const py=v=>18+230*(top-v)/(top-bottom)
 const coords=y.map((v,i)=>x(i)+','+py(v))
 const line=coords.slice(0,split+1).join(' ')
 const projected=coords.slice(split).join(' ')
 const idx=hover!=null&&hover<rows.length?hover:rows.length-1
 const color=y[split]>=y[0]?'#00886e':'#cf5260'
 const unit=mode==='Price'?' PKR':'%'
 const label=v=>fmt(v,mode==='Price'?4:3)+unit
 const estimate=future[idx-boundary-1]
 const nearest=e=>{
   const box=e.currentTarget.getBoundingClientRect()
   const pos=(e.clientX-box.left)*980/box.width
   return y.reduce((best,_,i)=>Math.abs(x(i)-pos)<Math.abs(x(best)-pos)?i:best,0)
 }
 function zoom(factor,anchor=size-1){
   const next=Math.min(all.length,Math.max(2,Math.round(size*factor)))
   const offset=Math.round(anchor*(next-1)/Math.max(1,size-1))
   setWindow({size:next,start:Math.max(0,Math.min(all.length-next,start+anchor-offset))})
   set(null)
 }
 const svg=React.useRef(null)
 React.useEffect(()=>{
   const node=svg.current
   function wheel(e){
     if(e.ctrlKey||e.metaKey||!e.deltaY)return
     if((e.deltaY>0&&size===all.length)||(e.deltaY<0&&size<=2))return
     e.preventDefault()
     zoom(e.deltaY<0?.7:1.5,nearest(e))
   }
   node.addEventListener('wheel',wheel,{passive:false})
   return ()=>node.removeEventListener('wheel',wheel)
 })
 const value=bars&&start+idx===0?'Baseline':label(y[idx])
 return <><div className="projection">
 {future.length?<span style={{color:blue}}><b>5-day forecast {signed(future.at(-1).percent,3)}%</b> ? {signed(future.at(-1).gain,4)} PKR/unit ? {forecast.model}</span>:<span>Forecast ? Insufficient data</span>}
 <span>{estimate?'Forecast':'Actual'} ? {day(rows[idx].date)} <b>{bars&&start+idx===0?'Baseline':label(y[idx])}</b>{estimate&&<> ? {signed(estimate.percent,3)}% from last price</>}</span></div>
 <div className="plot">
 <svg ref={svg} viewBox="0 0 980 286" role="img" aria-label={mode+' by validity date'}
 onPointerLeave={e=>{if(e.pointerType!=='touch')set(null)}}
 onPointerDown={e=>set(nearest(e))} onPointerMove={e=>set(nearest(e))}
>
 {boundary<size-1&&<g><rect x={x(split)} y="18" width={865-x(split)} height="230" fill="#eef3ff"/>
 <line x1={x(split)} x2={x(split)} y1="18" y2="248" stroke={blue} strokeDasharray="3 4"/>
 <text x="859" y="13" textAnchor="end" fill={blue}>Forecast</text></g>}
 <defs><linearGradient id="fade" x2="0" y2="1"><stop stopColor={color} stopOpacity=".2"/><stop offset="1" stopColor={color} stopOpacity=".01"/></linearGradient></defs>
 {[0,1,2,3,4].map(i=><g key={i}><line x1="10" x2="865" y1={18+57.5*i} y2={18+57.5*i} stroke="#dee7e9" strokeDasharray="4 4"/><text x="877" y={23+57.5*i}>{fmt(top-i*(top-bottom)/4,4)}</text></g>)}
 {bars?<><line x1="10" x2="860" y1={py(0)} y2={py(0)} stroke="#9aadb2"/>{y.map((v,i)=><line key={i} x1={x(i)} x2={x(i)} y1={py(0)} y2={py(v)} strokeWidth="6" stroke={i>boundary?blue:v>=0?'#00886e':'#cf5260'}/>)}</>:<>
 {boundary>=0&&<><polygon points={x(0)+',248 '+line+' '+x(split)+',248'} fill="url(#fade)"/>
 <polyline points={line} stroke={color} strokeWidth="3" strokeLinejoin="round" fill="none"/></>}
 {boundary<size-1&&<polyline points={projected} stroke={blue} strokeWidth="3" strokeDasharray="6 4" fill="none"/>}
 {y.map((v,i)=><circle key={i} cx={x(i)} cy={py(v)} r={i>boundary?3.5:2.7} fill={i>boundary?blue:color}/>)}</>}
 <line x1={x(idx)} x2={x(idx)} y1="14" y2="248" stroke="#799297" strokeDasharray="4 4"/>
 <circle cx={x(idx)} cy={py(y[idx])} r="6" fill={estimate?blue:"#143846"} stroke="white" strokeWidth="2"/>
 {(size<5?(size===1?[.5]:[0,1]):[0,.25,.5,.75,1]).map(t=>rows.length===1&&t!==.5?null:<text key={t} x={10+845*t} y="278" textAnchor={t===0?'start':t===1?'end':'middle'}>{day(dates[0]+t*(dates.at(-1)-dates[0])).slice(0,-5)}</text>)}
 </svg>
 {hover!=null&&<div role="tooltip" className="point-tip" style={{left:x(idx)/9.8+'%',top:py(y[idx])/2.86+'%',transform:'translate('+(x(idx)>490?'calc(-100% - 10px)':'10px')+', -50%)'}}>
 {estimate?'Forecast':'Actual'} ? {day(rows[idx].date)}
 <strong>{mode} {value}</strong>
 {mode!=='Price'&&<div>PKR {fmt(val(rows[idx]))}</div>}
 {estimate&&<div>{signed(estimate.percent,3)}% from last price</div>}
 </div>}
 </div></>
}
function App({initialFund}){
 const [data,update]=useState(),[connected,status]=useState(false),[id,select]=useState(initialFund||'meezangoldfund'),[search,find]=useState(''),[cat,filter]=useState(''),[range,period]=useState(0),[mode,change]=useState('Price'),[amount,invest]=useState('100000')
 const [failed,setFailed]=useState(false)
 useEffect(()=>{
 if(import.meta.env.MODE==='snapshot'){
   fetch('/funds.json').then(r=>r.json()).then(d=>{
     const today=new Date().toLocaleDateString('sv-SE',{timeZone:'Asia/Karachi'})
     if(d.snapshot!==today){
       for(const id in d.forecasts)d.forecasts[id]={reason:'Forecast expired. A fresh data snapshot is needed.'}
     }
     update(d)
   }).catch(()=>setFailed(true))
   return
 }
 const es=new EventSource('/api/events')
 es.onmessage=e=>{update(JSON.parse(e.data));status(true)}
 es.onerror=()=>status(false)
 return ()=>es.close()},[])
 const all=Object.values(data?.funds||{}).sort((a,b)=>a.at(-1).name.localeCompare(b.at(-1).name))
 if(failed)return <main>Could not load fund prices. Refresh to retry.</main>
 if(!all.length)return <main>
 {data?'No fund reports available.':'Connecting to the server…'}
 {data&&import.meta.env.MODE!=='snapshot'&&<Portfolio funds={data.funds}/>}
 </main>
 const series=Object.hasOwn(data.funds,id)?data.funds[id]:all[0],last=series.at(-1)
 const rows=series.filter(r=>!range||Date.parse(last.date)-Date.parse(r.date)<=range*86400000)
 const prices=rows.map(val),delta=prices.at(-1)-prices[0],gain=pct(rows)
 const moves=prices.slice(1).map((v,i)=>v-prices[i])
 const count=test=>moves.filter(test).length
 const visible=all.filter(a=>(!cat||a.at(-1).category===cat)&&a.at(-1).name.toLowerCase().includes(search.toLowerCase()))
 const latest=all.map(a=>a.at(-1).report).sort().at(-1)
 const annual=['Fixed Income Funds','Money Market Fund'].includes(last.category)
 return <><header><strong><i>↗</i> Fundscope</strong><span>Al Meezan Investments</span><small>{data.snapshot?'Snapshot - '+day(data.snapshot):connected?'● Data connected':'○ Reconnecting'}</small></header>
 <main><div className="heading"><h1>Fund explorer</h1>{import.meta.env.MODE!=='snapshot'&&<a href="#investments">My investments</a>}{import.meta.env.MODE==='snapshot'&&<a href="/reports/">Report archive</a>}<span>{data.reports} reports · Latest report {day(latest)}</span></div>
 {!!data.errors.length&&<p>{data.errors.length} reports could not be read.</p>}
 <div className="grid"><aside><h3>Compare price gains across {visible.length} funds & plans</h3>
 <input placeholder="Search funds…" aria-label="Search funds" value={search} onChange={e=>find(e.target.value)}/>
 <select aria-label="Category" value={cat} onChange={e=>filter(e.target.value)}><option value="">All categories</option>{[...new Set(all.map(a=>a.at(-1).category))].sort().map(c=><option key={c}>{c}</option>)}</select>
 <p className="hint">Full price history ? Dates vary by fund</p>
 <div className="list compare">
 {!visible.length&&<p>No matching funds</p>}
 {visible.slice().sort((a,b)=>pct(b)-pct(a)).map(a=>{
 const r=a.at(-1),g=pct(a)
 return <button key={r.id} className={last.id===r.id?'chosen':''} aria-pressed={last.id===r.id} onClick={()=>select(r.id)}>
 <span>{r.name}<small>{day(a[0].date)} – {day(r.date)} · {r.nav==null?'Repurchase':'NAV'}</small></span>
 <b className={tone(g)}>{signed(g)}%</b></button>
 })}</div></aside><article>
 <section><div className="caption">{last.category} · {last.report!==latest?'Archived · ':''}Report {day(last.report)}</div>
 <h2>{last.name}</h2><div className="row"><div><strong>{fmt(val(last))}</strong> PKR <small>{last.nav!=null?'NAV':'Repurchase'} · {day(last.date)}</small></div>
 <div>{[7,30,90,0].map(n=><button className={range===n?'active':''} key={n} onClick={()=>period(n)}>{n?n+'D':'All'}</button>)}</div></div>
 <div className="metrics">{[['Price gain',signed(gain)+'%',gain],['PKR per unit',signed(delta,4),delta],['Period low',fmt(Math.min(...prices))],['Period high',fmt(Math.max(...prices))]].map(([k,v,t])=><div key={k}>{k}<b className={tone(t)}>{v}</b></div>)}</div>
 <div className="row"><div>{['Price','Gain %','Changes'].map(m=><button key={m} className={mode===m?'active':''} onClick={()=>change(m)}>{m}</button>)}</div><span><b className="up">↑ {count(v=>v>0)} up</b> · <b className="down">↓ {count(v=>v<0)} down</b> · {count(v=>!v)} flat</span></div>
 <Graph key={last.id+range} rows={rows} mode={mode} forecast={data.forecasts?.[last.id]}/>
 <small>{rows.length} observations · {day(rows[0].date)} – {day(last.date)} · Changes compare consecutive available prices. Gaps may span multiple days.</small>
 <Calculator series={series} result={data.forecasts?.[last.id]} amount={amount} invest={invest} gain={gain}/></section>
 {import.meta.env.MODE!=='snapshot'&&<Portfolio series={series} funds={data.funds}/>}
 <Forecast result={data.forecasts?.[last.id]} last={last} amount={amount}/>
 <section><h3>Published returns</h3><small>{annual?'Annualized':'Absolute'} · As reported on {day(last.report)} · Launched {last.launched}</small>
 <div className="metrics">{Object.entries({MTD:last.mtd,FYTD:last.fytd,CYTD:last.cytd,FY26:last.prior,FY25:last.older,Inception:last.inception}).map(([k,v])=><div key={k}>{k}<b className={tone(parseFloat(v))}>{v||'—'}</b></div>)}</div>
 <details><summary>Price history · {rows.length} observations</summary><table><thead><tr>{['Validity','NAV','Repurchase','Offer','Change %','Report'].map(s=><th key={s}>{s}</th>)}</tr></thead><tbody>{rows.map((r,i)=><tr key={r.date}><td>{r.date}</td><td>{fmt(r.nav)}</td><td>{fmt(r.bid)}</td><td>{fmt(r.offer)}</td><td>{i?signed(pct([rows[i-1],r]),3):'—'}</td><td>{r.report}</td></tr>).reverse()}</tbody></table></details></section>
 </article></div></main></>
}
const params = new URLSearchParams(window.location.search)
const path = window.location.pathname.replace(/\/$/, '')
const fund = params.get('fund')
const root = createRoot(document.getElementById('root'))
if (import.meta.env.MODE !== 'snapshot' && (path === '/signin' || path === '/signup')) {
 const signup = path === '/signup'
 document.title = (signup ? 'Create account' : 'Sign in') + ' · Fundscope'
 root.render(<AuthPage signup={signup} fund={fund} investments={params.get('view') === 'investments'}/>)
} else {
 root.render(<App initialFund={fund}/>)
}

