import {transformSync} from 'esbuild'
import fs from 'node:fs'
import React from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import assert from 'node:assert/strict'
const source=fs.readFileSync('frontend/main.jsx','utf8')
const code=transformSync(source.slice(source.indexOf('const fmt'),source.indexOf('function App')), {loader:'jsx'}).code
const Graph=new Function('React','useState',code+';return Graph')(React,React.useState)
const {funds,forecasts}=await (await fetch('http://127.0.0.1:8765/api/funds')).json()
for(const rows of Object.values(funds)){
 for(const mode of ['Price','Gain %','Changes']){
  for(const data of [rows,rows.slice(-1)]){
   const forecast=forecasts[rows.at(-1).id]
   const html=renderToStaticMarkup(React.createElement(Graph,{rows:data,mode,forecast}))
   assert(html.includes(forecast.points?'5-day forecast':'Insufficient data'))
   assert(html.includes('<svg')&&!/NaN|Infinity/.test(html))
  }
 }
}
console.log('Chart checks passed for',Object.keys(funds).length,'series')

// Exercise the chart's event handlers with a fixed SVG viewport.
let state=[],cursor=0,wheel
const node={addEventListener:(name,fn)=>{wheel=fn}}
const interactive=new Function('React','useState',code+';return Graph')(
 {...React,useRef:()=>({current:node}),useEffect:fn=>fn()},
 initial=>{const i=cursor++;return [state[i]??initial,v=>{state[i]=v}]})
// The live API hides expired forecasts. Use matching archived rows for interaction checks.
const fixture=JSON.parse(fs.readFileSync('published/funds.json','utf8'))
const id=Object.keys(fixture.forecasts).find(k=>fixture.forecasts[k].points?.length)
assert(id, 'The chart fixture needs one forecast with points')
const rows=fixture.funds[id],forecast=fixture.forecasts[id]
function render(mode='Price'){
 cursor=0
 const tree=interactive({rows,mode,forecast})
 const elements=[]
 function visit(v){React.Children.forEach(v,c=>{if(React.isValidElement(c)){elements.push(c);visit(c.props.children)}})}
 visit(tree)
 assert(!/NaN|Infinity/.test(renderToStaticMarkup(tree)))
 return {find:t=>elements.find(c=>c.type===t)?.props,html:renderToStaticMarkup(tree)}
}
const event={clientX:855,currentTarget:{getBoundingClientRect:()=>({width:980,left:0})},preventDefault(){}}
render().find('svg').onPointerMove(event)
assert(render().find('div'))
assert(render().html.includes('role="tooltip"'))
assert(render().html.includes(forecast.points.at(-1).price.toLocaleString('en-US',{minimumFractionDigits:4,maximumFractionDigits:4})))
wheel({...event,deltaY:-10})
assert(state[1].start>0)
for(let i=0;i<16;i++){
 const chart=render('Changes')
 assert(!chart.find('input')&&!chart.find('button')&&!chart.find('svg').onDoubleClick)
 wheel({...event,deltaY:-10})
}
assert.equal(state[1].size,2)
for(let i=0;i<16;i++){render('Gain %');wheel({...event,deltaY:10})}
assert.equal(state[1].size,rows.length+forecast.points.length)
console.log('Hover and scroll-only zoom passed')
