import React, {useEffect, useState} from 'react'
import {accountHref, api} from './account.js'

const money = new Intl.NumberFormat('en-PK', {
  style: 'currency', currency: 'PKR', minimumFractionDigits: 2,
})

function InvestmentForm({series, busy, save}) {
  const dates = series.filter(row => (row.nav || row.bid) > 0).map(row => row.date).reverse()
  const [purchaseDate, setPurchaseDate] = useState('')
  const date = dates.includes(purchaseDate) ? purchaseDate : dates[0]

  async function submit(event) {
    event.preventDefault()
    const form = event.currentTarget
    const amount = Number(new FormData(form).get('amount'))
    if (await save({fund_id: series.at(-1).id, date, amount_minor: Math.round(amount * 100)})) {
      form.reset()
      setPurchaseDate('')
    }
  }

  return <form className="portfolio-form" onSubmit={submit}>
    <label>Amount (PKR)<input name="amount" type="number" min="0.01" max="1000000000" step="0.01" required /></label>
    <label>Investment date<select value={date || ''} onChange={event => setPurchaseDate(event.target.value)} required>
      {!dates.length && <option value="">No price dates</option>}
      {dates.map(day => <option key={day}>{day}</option>)}
    </select></label>
    <button className="active" disabled={busy || !date}>Save investment</button>
  </form>
}

function Investment({item, busy, remove}) {
  const latest = item.history.at(-1)
  return <div className="investment">
    <div className="row">
      <div><h4>{item.fund_name}</h4><small>{money.format(item.amount_minor / 100)} invested on {item.date}</small></div>
      <button type="button" disabled={busy} onClick={() => {
        if (window.confirm('Remove this investment?')) remove(item.id)
      }}>Remove</button>
    </div>
    {latest ? <>
      <p>Value on {latest.date} <b>{money.format(latest.value)}</b> · Gain <b>{money.format(latest.gain)}</b></p>
      <details>
        <summary>Daily investment history</summary>
        <table><thead><tr><th>Date</th><th>Value</th><th>Change since prior quote</th><th>Total gain</th></tr></thead>
          <tbody>{item.history.slice().reverse().map(row => <tr key={row.date}>
            <td>{row.date}</td><td>{money.format(row.value)}</td>
            <td>{row.change === null ? '—' : money.format(row.change)}</td><td>{money.format(row.gain)}</td>
          </tr>)}</tbody></table>
      </details>
      <details>
        <summary>Compare alternative funds</summary>
        {item.alternatives.length ? <table>
          <caption>Same starting amount from {item.date} through {latest.date}</caption>
          <thead><tr><th>Fund</th><th>Value</th><th>Gain</th><th>Difference vs. your fund</th></tr></thead>
          <tbody>{item.alternatives.map(option => <tr key={option.fund_id}>
            <th scope="row">{option.fund_name}</th><td>{money.format(option.value)}</td>
            <td>{money.format(option.gain)}</td><td>{money.format(option.difference)}</td>
          </tr>)}</tbody>
        </table> : <p>No alternative funds have prices for both dates of a completed holding period.</p>}
      </details>
    </> : <p>Historical prices for this investment are currently unavailable.</p>}
  </div>
}

export default function Portfolio({series, funds}) {
  const [username, setUsername] = useState(undefined)
  const [items, setItems] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [revision, setRevision] = useState(0)
  const fund = series?.at(-1)?.id

  useEffect(() => {
    if (window.location.hash === '#investments') {
      document.getElementById('investments')?.scrollIntoView()
    }
  }, [])

  useEffect(() => {
    if (username === null) return
    const controller = new AbortController()
    const {signal} = controller
    const request = username === undefined ? 'account' : 'investments'
    api(request, 'GET', undefined, signal).then(data => {
      if (signal.aborted) return
      if (request === 'account') setUsername(data.username)
      else setItems(data)
    }).catch(failure => {
      if (signal.aborted) return
      if (failure.status === 401) {
        setUsername(null)
        setItems(null)
      }
      setError(failure.message)
    })
    return () => controller.abort()
  }, [username, revision, funds])

  async function act(action) {
    setBusy(true)
    setError('')
    try {
      await action()
      return true
    } catch (failure) {
      if (failure.status === 401 && username) {
        setUsername(null)
        setItems(null)
      }
      setError(failure.message)
      return false
    } finally {
      setBusy(false)
    }
  }

  return <section className="portfolio" id="investments">
    <div className="row"><h3>My investments</h3>
      {username && <button type="button" disabled={busy} onClick={() => act(async () => {
        await api('account/logout', 'POST')
        setUsername(null)
        setItems(null)
      })}>Log out ({username})</button>}
    </div>
    {error && <p role="alert">{error} <button type="button" onClick={() => {
      setError('')
      setRevision(value => value + 1)
    }}>Dismiss</button></p>}
    {username === undefined && (error ?
      <button type="button" onClick={() => { setError(''); setRevision(value => value + 1) }}>Retry account check</button> :
      <p role="status">Checking account…</p>)}
    {username === null && <div className="portfolio-entry">
      <p>Sign in to save investments and track their performance.</p>
      <a className="primary-link" href={accountHref('/signin', fund, true)}>Sign in</a>
      <a href={accountHref('/signup', fund, true)}>Create an account</a>
    </div>}
    {username && <>
      {series?.length ? <>
        <p>Save an investment in <b>{series.at(-1).name}</b>.</p>
        <InvestmentForm key={series.at(-1).id} series={series} busy={busy} save={fields => act(async () => {
          await api('investments', 'POST', fields)
          setRevision(value => value + 1)
        })} />
      </> : <p>Fund prices are needed to save an investment.</p>}
      <p className="hint">Values use reported NAV or repurchase prices. Estimates exclude distributions, transaction costs and taxes. History updates on reported price dates.</p>
      {items === null && !error && <p role="status">Loading investments…</p>}
      {items?.length === 0 && <p>No investments saved yet.</p>}
      {items?.map(item => <Investment key={item.id} item={item} busy={busy} remove={id => act(async () => {
        await api('investments/' + id, 'DELETE')
        setRevision(value => value + 1)
      })} />)}
    </>}
  </section>
}
