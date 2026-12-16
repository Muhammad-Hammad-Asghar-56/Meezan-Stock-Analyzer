import React,{useState} from 'react'

const price=r=>r.nav??r.bid
const shift=(date,n)=>new Date(Date.parse(date)+86400000*n).toISOString().slice(0,10)
const money=x=>x.toLocaleString('en-PK',{minimumFractionDigits:2,maximumFractionDigits:2})
const label=d=>new Date(d).toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'})

export function returns(series,result,n){
 const last=series.at(-1),prev=series.at(-2)
 const today=result?.asOf
 const old=series.find(r=>r.date===shift(last.date,-1))
 const past=n<0&&series.find(r=>r.date===shift(last.date,n))
 const future=days=>{
   if(!today)return null
   if(result.annual!=null)return Math.expm1(days*Math.log1p(result.annual/36500))
   const target=shift(today,days)
   const points=result.points.filter(p=>p.date<=target)
   if(points.at(-1)?.date!==target)return null
   return points.reduce((factor,p)=>factor*(1+p.change/100),1)-1
 }
 return {lastDay:old?price(last)/price(old)-1:null,
   previous:prev?price(last)/price(prev)-1:null,tomorrow:future(1),
   custom:n<0?(past?price(last)/price(past)-1:null):future(n)}
}

export default function Calculator({series,result,amount,invest,gain}){
 const [days,setDays]=useState('30')
 const n=Number(days),valid=Number.isInteger(n)&&n!==0&&Math.abs(n)<=3650
 const last=series.at(-1),prev=series.at(-2),today=result?.asOf
 const values=returns(series,result,valid?n:1)
 const initial=Math.max(0,Number(amount)||0)
 function card(title,rate,dates){
   const delta=rate*initial
   return <div><span>{title}</span><small>{dates}</small>
    {rate==null?<b>Insufficient data</b>:<><b className={delta>0?'up':delta<0?'down':''}>{delta>0?'+':''}{money(delta)}</b>
    <small>Balance {money(initial+delta)}</small></>}</div>
 }
 return <div className="earnings">
 <div className="calc">
 <label>Starting PKR<input type="number" min="0" step="0.01" value={amount} onChange={e=>invest(e.target.value)}/></label>
 <label>Custom days<input type="number" min="-3650" max="3650" step="1" value={days} onChange={e=>setDays(e.target.value)}/></label>
 <div>{[-7,-1,1,7,30,365].map(d=><button key={d} className={n===d?'active':''} onClick={()=>setDays(String(d))}>{d>0?'+':''}{d}d</button>)}</div>
 </div>
 <small>Negative days look back from the last report. Positive days project from today. All amounts in PKR.</small>
 <div className="metrics">
 {card('Last reported day',values.lastDay,label(last.date))}
 {values.lastDay==null&&prev&&card('Last reported interval',values.previous,label(prev.date)+' – '+label(last.date))}
 {card('Tomorrow · estimate',values.tomorrow,today?label(shift(today,1)):'No recent forecast')}
 {valid?card(n<0?'Past '+(-n)+' days':'Next '+n+' days · estimate',values.custom,n<0?label(shift(last.date,n))+' – '+label(last.date):today?'Through '+label(shift(today,n)):'No recent forecast'):<div role="alert">Use a nonzero whole number from −3650 to 3650.</div>}
 {card('Chart period',gain/100,'Historical price change')}
 </div>
 <p>{result?.annual!=null?'Daily compounding assumes the reported '+result.annual+'% annualized MTD rate stays constant, divided by 365, with gains reinvested every calendar day. Actual NAV updates may cover multiple days.':'Forecast changes compound over available business days only. Future dates outside the five forecast dates are unavailable.'}</p>
 <small>Each period starts independently with the same amount. Historical gains use actual price ratios. Excludes distributions, fees, spreads and taxes. Estimates can change.</small>
 </div>
}
