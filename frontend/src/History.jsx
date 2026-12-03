import { useEffect, useState } from 'react'

const ACTIONS = {
  create: 'Dodanie',
  update: 'Edycja (PUT)',
  patch: 'Zmiana (PATCH)',
  cancel: 'Anulowanie',
  restore: 'Przywrócenie',
  delete: 'Usunięcie',
}

const FIELDS = {
  name: 'nazwa',
  price: 'cena',
  currency: 'waluta',
  type: 'okres',
  renewal_date: 'odnowienie',
  user_id: 'właściciel (id)',
  status: 'status',
}

const STATUSES = { active: 'aktywna', cancelled: 'anulowana' }

function show(field, value, types) {
  if (value === null || value === undefined) return '—'
  if (field === 'status') return STATUSES[value] ?? value
  if (field === 'type') return types.find((t) => t.name === value)?.label ?? value
  if (field === 'price') return Number(value).toFixed(2)
  return String(value)
}

const SHOW_CHANGES = new Set(['update', 'patch'])

function History({ subId, version, types }) {
  const [items, setItems] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    setError('')
    fetch(`/api/subscriptions/${subId}/history`)
      .then((res) => (res.ok ? res.json() : Promise.reject(res)))
      .then((data) => setItems(data.items))
      .catch(() => setError('Nie udało się pobrać historii'))
  }, [subId, version])

  if (error) return <p className="error">{error}</p>
  if (items === null) return <p className="meta">Ładowanie historii…</p>
  if (items.length === 0) return <p className="meta">Brak wpisów w historii.</p>

  return (
    <ul className="history">
      {items.map((h) => {
        const changes = Object.entries(h.changes ?? {})
        return (
          <li key={h.id}>
            <strong>{ACTIONS[h.action] ?? h.action}</strong>{' '}
            <span className="meta">
              {new Date(h.changed_at).toLocaleString('pl-PL')} · {h.changed_by_name ?? (h.changed_by ? `użytkownik #${h.changed_by}` : 'system / API')}
            </span>
            {SHOW_CHANGES.has(h.action) && (
              changes.length === 0 ? (
                <div className="meta">bez zmian w danych</div>
              ) : (
                <ul className="changes">
                  {changes.map(([field, { old, new: value }]) => (
                    <li key={field}>
                      {FIELDS[field] ?? field}: {show(field, old, types)} → {show(field, value, types)}
                    </li>
                  ))}
                </ul>
              )
            )}
          </li>
        )
      })}
    </ul>
  )
}

export default History
