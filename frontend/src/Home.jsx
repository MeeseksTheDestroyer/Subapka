import { Fragment, useEffect, useState } from 'react'
import History from './History.jsx'

const PER_MONTH = { weekly: 52 / 12, monthly: 1, yearly: 1 / 12 }

const emptyForm = { name: '', price: '', currency: 'PLN', type: 'monthly', renewal_date: '' }

function Home({ user, onLogout }) {
  const [subs, setSubs] = useState([])
  const [types, setTypes] = useState([])
  const [form, setForm] = useState(emptyForm)
  const [error, setError] = useState('')
  const [openIds, setOpenIds] = useState(new Set())
  const [historyVersion, setHistoryVersion] = useState(0)

  function send(url, method, body) {
    return fetch(url, {
      method,
      headers: { 'Content-Type': 'application/json', 'X-User-Id': String(user.id) },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  }

  function afterChange() {
    loadSubs()
    setHistoryVersion((v) => v + 1)
  }

  function toggle(id) {
    setOpenIds((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  function loadSubs() {
    fetch(`/api/subscriptions?user_id=${user.id}`)
      .then((res) => res.json())
      .then((data) => setSubs(data.items))
  }

  useEffect(() => {
    loadSubs()
    fetch('/api/types')
      .then((res) => res.json())
      .then((data) => setTypes(data.items))
  }, [user.id])

  const totals = {}
  for (const s of subs) {
    if (s.status !== 'active') continue
    const monthly = Number(s.price) * (PER_MONTH[s.type] ?? 1)
    totals[s.currency] = (totals[s.currency] || 0) + monthly
  }

  function update(field) {
    return (e) => setForm({ ...form, [field]: e.target.value })
  }

  async function handleAdd(e) {
    e.preventDefault()
    setError('')
    const res = await send('/api/subscriptions', 'POST', { ...form, user_id: user.id })
    if (!res.ok) {
      const data = await res.json()
      setError(Array.isArray(data.detail)
        ? data.detail.map((d) => d.msg).join(', ')
        : data.detail || 'Nie udało się dodać')
      return
    }
    setForm(emptyForm)
    loadSubs()
  }

  async function setStatus(id, status) {
    await send(`/api/subscriptions/${id}`, 'PATCH', { status })
    afterChange()
  }

  async function handleDelete(id) {
    if (!window.confirm('Usunąć tę subskrypcję?')) return
    await send(`/api/subscriptions/${id}`, 'DELETE')
    setOpenIds((prev) => {
      const next = new Set(prev)
      next.delete(id)
      return next
    })
    afterChange()
  }

  return (
    <div className="page">
      <header>
        <span>Cześć, {user.name}</span>
        <button className="link" onClick={onLogout}>Wyloguj</button>
      </header>

      <h1>Twoje subskrypcje</h1>

      {subs.length === 0 ? (
        <p>Nie masz jeszcze żadnych subskrypcji.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>Nazwa</th>
              <th>Cena</th>
              <th>Okres</th>
              <th>Odnowienie</th>
              <th>Status</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {subs.map((s) => (
              <Fragment key={s.id}>
              <tr
                className={`clickable${openIds.has(s.id) ? ' open' : ''}`}
                onClick={() => toggle(s.id)}
                title="Kliknij, aby zobaczyć historię zmian"
              >
                <td>{openIds.has(s.id) ? '▾' : '▸'} {s.name}</td>
                <td>{Number(s.price).toFixed(2)} {s.currency}</td>
                <td>{types.find((t) => t.name === s.type)?.label ?? s.type}</td>
                <td>{s.renewal_date}</td>
                <td>{s.status === 'active' ? 'aktywna' : 'anulowana'}</td>
                <td className="actions" onClick={(e) => e.stopPropagation()}>
                  {s.status === 'active' ? (
                    <button className="link" onClick={() => setStatus(s.id, 'cancelled')}>Anuluj</button>
                  ) : (
                    <button className="link" onClick={() => setStatus(s.id, 'active')}>Przywróć</button>
                  )}
                  <button className="link" onClick={() => handleDelete(s.id)}>Usuń</button>
                </td>
              </tr>
              {openIds.has(s.id) && (
                <tr className="history-row">
                  <td colSpan={6}>
                    <History subId={s.id} version={historyVersion} types={types} />
                  </td>
                </tr>
              )}
              </Fragment>
            ))}
          </tbody>
        </table>
      )}

      {Object.keys(totals).length > 0 && (
        <p className="total">
          Miesięcznie:{' '}
          {Object.entries(totals)
            .map(([cur, sum]) => `${sum.toFixed(2)} ${cur}`)
            .join(' + ')}
        </p>
      )}

      <h2>Dodaj subskrypcję</h2>
      <form className="row" onSubmit={handleAdd}>
        <input placeholder="Nazwa" value={form.name} onChange={update('name')} required />
        <input type="number" step="0.01" min="0.01" placeholder="Cena" value={form.price} onChange={update('price')} required />
        <input placeholder="Waluta" minLength="3" maxLength="3" value={form.currency} onChange={update('currency')} required />
        <select value={form.type} onChange={update('type')}>
          {types.map((t) => (
            <option key={t.name} value={t.name}>{t.label}</option>
          ))}
        </select>
        <input type="date" value={form.renewal_date} onChange={update('renewal_date')} required />
        <button type="submit">Dodaj</button>
      </form>
      {error && <p className="error">{error}</p>}
    </div>
  )
}

export default Home
