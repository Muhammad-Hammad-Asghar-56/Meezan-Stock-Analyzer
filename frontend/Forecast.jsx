import React from 'react'

const money=x=>x.toFixed(4)
const signed=(x,d=3)=>(x>0?'+':'')+x.toFixed(d)
const day=s=>new Date(s).toLocaleDateString('en-GB',{day:'numeric',month:'short',timeZone:'UTC'})
export default function Forecast({result,last,amount}){
 const heading=<h3>Five-day forecast <small>Experimental</small></h3>
 if(!result?.points)return <section>{heading}<b>Insufficient data</b><p>{result?.reason||'Waiting for a forecast.'}</p></section>
 const p=result.points,end=p.at(-1),base=last.nav??last.bid
 const min=Math.min(base,...p.map(r=>r.low)),max=Math.max(base,...p.map(r=>r.high))
 const y=v=>155-125*(v-min)/(max-min||1)
 const path=k=>p.map((r,i)=>[140+i*140,y(r[k])].join(','))
 const first='26,'+y(base)
 return <section className="forecast">{heading}
 <small>{result.model} · From {day(last.date)} {last.date.slice(0,4)} · {last.nav==null?'Repurchase':'NAV'} · PKR</small>
 <div className="metrics">
 <div>Day 5 estimate<b>{money(end.price)}</b></div>
 <div>Gain per unit<b>{signed(end.gain,4)}</b></div>
 <div>Price change<b>{signed(end.percent)}%</b></div>
 <div>Gain on PKR {Math.max(0,+amount).toLocaleString()}<b>{signed(Math.max(0,+amount)*end.percent/100,2)}</b></div>
 </div>
 <svg viewBox="0 0 820 198" role="img" aria-label="Estimated price and historical error range over the next five business days">
 <polygon points={[first,...path('high'),...path('low').reverse()].join(' ')} fill="#dce8fa"/>
 <line x1="26" x2="700" y1={y(base)} y2={y(base)} stroke="#78909c" strokeDasharray="3 5"/>
 <polyline points={[first,...path('price')].join(' ')} stroke="#315eb9" strokeDasharray="6 4" strokeWidth="3" fill="none"/>
 {[{price:base},...p].map((r,i)=><g key={i}><circle cx={i?140*i:26} cy={y(r.price)} r="5" fill="#315eb9"/><text x={i?140*i:26} y="187" textAnchor="middle">{i?day(r.date):'Last'}</text></g>)}
 <text x="715" y="35">{money(max)}</text><text x="715" y="156">{money(min)}</text></svg>
 <div style={{overflowX:'auto'}}><table><thead><tr>{['Date','Price','Daily %','Gain / unit','Gain %','Error range'].map(k=><th key={k}>{k}</th>)}</tr></thead>
 <tbody>{p.map(r=><tr key={r.date}><td>{r.date}</td><td>{money(r.price)}</td><td className={r.change<0?'down':r.change>0?'up':''}>{signed(r.change)}%</td><td>{signed(r.gain,4)}</td><td>{signed(r.percent)}%</td><td>{money(r.low)} – {money(r.high)}</td></tr>)}</tbody></table></div>
 <p>Gain is relative to the last reported price. Daily change compares consecutive business days, including estimates for any gap before day one. Payouts and costs are excluded.</p>
 <small>Shading uses the 80th percentile of past absolute log errors. These ranges are illustrative and can be exceeded.</small>
 <details><summary>Model comparison · {result.n} historical windows</summary>
 {result.annual!=null?<p>The estimate compounds the annualized MTD rate of {result.annual}% daily from the last known price. The range uses historical errors from this same method.</p>:<p>Using {result.history} consecutive prices, the model with lower average absolute log error at {result.steps} business days was selected. Ridge scored {result.ridge.toFixed(3)}% and unchanged price scored {result.baseline.toFixed(3)}%. Windows overlap and the same tests were used to select the model. Future accuracy is unknown.</p>}
 <p>Dates exclude weekends and the December 25, 2026 PSX holiday. Other closures may change the schedule.</p></details>
 </section>
}
