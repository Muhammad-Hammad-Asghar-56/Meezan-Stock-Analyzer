import {transformSync} from 'esbuild'
import fs from 'node:fs'
import React from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import assert from 'node:assert/strict'
const src=fs.readFileSync('frontend/Calculator.jsx','utf8').trim().replace(/^import .*$/m,'').replace('export function','function').replace('export default ','')
const code=transformSync(src,{loader:'jsx'}).code
const {returns,Calculator}=new Function('React','useState',code+';return {returns,Calculator}')(React,React.useState)
const {funds,forecasts}=await (await fetch('http://127.0.0.1:8765/api/funds')).json()
for(const [id,series] of Object.entries(funds)){
 const result=forecasts[id]
 const html=renderToStaticMarkup(React.createElement(Calculator,{series,result,amount:600000,gain:0}))
 assert(!/NaN|Infinity/.test(html))
 if(result.annual!=null){
  const v=returns(series,result,30)
  assert(Math.abs(v.tomorrow-result.annual/36500)<1e-10)
  assert(Math.abs(v.custom-((1+result.annual/36500)**30-1))<1e-10)
  assert.equal(returns(series,result,-1).custom,v.lastDay)
  console.log(id,v.lastDay*600000,v.tomorrow*600000,v.custom*600000)
 }
}

