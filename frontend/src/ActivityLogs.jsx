
import { useCallback, useEffect, useState } from 'react'

const API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'
const LIMIT = 10

async function fetchActivityLogs(token, category, page) {
  if (!token) {
    throw new Error('Authentication token is missing. Please log in again.')
  }

  const params = new URLSearchParams({
    limit: String(LIMIT),
    skip: String(page * LIMIT),
  })

  if (category !== 'all') {
    params.set('category', category)
  }

  const response = await fetch(
    `${API_URL}/api/activity-logs/?${params.toString()}`,
    {
      method: 'GET',
      headers: {
        Authorization: `Bearer ${token}`,
        Accept: 'application/json',
      },
    }
  )

  const result = await response.json().catch(() => ({}))

  if (!response.ok) {
    throw new Error(result.detail || 'Unable to load activity logs.')
  }

  return result
}

function ActivityLogs({ token, darkMode }) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [category, setCategory] = useState('all')
  const [page, setPage] = useState(0)

  const panel = darkMode
    ? 'bg-[#151f32] border-slate-700 text-white'
    : 'bg-white border-slate-200 text-slate-900'

  const muted = darkMode ? 'text-slate-400' : 'text-slate-500'

  useEffect(() => {
    let active = true

    fetchActivityLogs(token, category, page)
      .then((result) => {
        if (active) {
          setData(result)
          setError('')
          setLoading(false)
        }
      })
      .catch((err) => {
        if (active) {
          setError(err.message || 'Something went wrong.')
          setLoading(false)
        }
      })

    return () => {
      active = false
    }
  }, [token, category, page])

  const loadLogs = useCallback(async () => {
    setLoading(true)
    setError('')

    try {
      const result = await fetchActivityLogs(token, category, page)
      setData(result)
    } catch (err) {
      setError(err.message || 'Something went wrong.')
    } finally {
      setLoading(false)
    }
  }, [token, category, page])

  const formatDate = (value) => {
    if (!value) return 'Unknown date'

    const date = new Date(value)
    return Number.isNaN(date.getTime())
      ? 'Unknown date'
      : date.toLocaleString()
  }

  const getEventColor = (event) => {
    if (event.includes('deleted')) return 'text-red-400'
    if (event.includes('uploaded')) return 'text-emerald-400'
    if (event.includes('downloaded')) return 'text-cyan-400'
    if (event.includes('login')) return 'text-blue-400'
    if (event.includes('restored')) return 'text-emerald-400'
    return 'text-amber-400'
  }

  const formatEvent = (event) =>
    (event || 'unknown_event')
      .replace(/\./g, ' ')
      .replace(/_/g, ' ')
      .replace(/\b\w/g, (letter) => letter.toUpperCase())

  const formatCategory = (value) =>
    (value || 'other')
      .replace(/_/g, ' ')
      .replace(/\b\w/g, (letter) => letter.toUpperCase())

  const logs = Array.isArray(data?.activities) ? data.activities : []
  const total = data?.pagination?.total ?? data?.total ?? logs.length
  const totalPages = Math.max(1, Math.ceil(total / LIMIT))

  return (
    <div className="space-y-6">
      <section className={`rounded-2xl border p-6 md:p-8 ${panel}`}>
        <div className="flex flex-wrap justify-between items-start gap-4">
          <div>
            <p className="text-cyan-400 text-sm font-semibold">
              SECURITY AUDIT TRAIL
            </p>
            <h3 className="text-2xl font-bold mt-2">Activity Logs</h3>
            <p className={`text-sm mt-3 ${muted}`}>
              Monitor important actions performed in your digital vault.
            </p>
          </div>

          <span className="rounded-xl bg-cyan-500/10 text-cyan-400 px-4 py-2 text-sm font-semibold">
            Audit History
          </span>
        </div>

        <button
          onClick={loadLogs}
          disabled={loading}
          className="mt-6 rounded-xl bg-cyan-500 hover:bg-cyan-600 disabled:opacity-50 px-5 py-3 text-white font-semibold"
        >
          {loading ? 'Refreshing...' : '↻ Refresh Logs'}
        </button>
      </section>

      <section className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className={`rounded-2xl border p-5 ${panel}`}>
          <p className={`text-sm ${muted}`}>Total Activities</p>
          <h3 className="text-3xl font-bold mt-3">{total}</h3>
        </div>

        <div className={`rounded-2xl border p-5 ${panel}`}>
          <p className={`text-sm ${muted}`}>Current Page</p>
          <h3 className="text-3xl font-bold mt-3">{page + 1}</h3>
        </div>

        <div className={`rounded-2xl border p-5 ${panel}`}>
          <p className={`text-sm ${muted}`}>Available Categories</p>
          <h3 className="text-3xl font-bold mt-3">
            {data?.categories?.length ?? 0}
          </h3>
        </div>
      </section>

      <section className={`rounded-2xl border p-6 ${panel}`}>
        <div className="flex flex-wrap justify-between items-center gap-4">
          <div>
            <h3 className="text-lg font-bold">Filter Activity</h3>
            <p className={`text-sm mt-1 ${muted}`}>
              Select a category to view specific events.
            </p>
          </div>

          <select
            value={category}
            onChange={(event) => {
              setCategory(event.target.value)
              setPage(0)
            }}
            className={`rounded-xl border px-4 py-3 text-sm ${
              darkMode
                ? 'bg-slate-800 border-slate-700 text-white'
                : 'bg-white border-slate-300 text-slate-900'
            }`}
          >
            <option value="all">All Categories</option>
            {(data?.categories || []).map((item) => (
              <option key={item} value={item}>
                {formatCategory(item)}
              </option>
            ))}
          </select>
        </div>
      </section>

      {error && (
        <section className="rounded-xl border border-red-500/30 bg-red-500/10 p-5">
          <p className="text-red-400 text-sm">{error}</p>
          <button
            onClick={loadLogs}
            className="mt-3 text-cyan-400 text-sm font-semibold"
          >
            Retry
          </button>
        </section>
      )}

      <section className={`rounded-2xl border p-6 ${panel}`}>
        <div className="mb-5">
          <h3 className="text-xl font-bold">Recent Activities</h3>
          <p className={`text-sm mt-1 ${muted}`}>
            Showing {logs.length} of {total} records.
          </p>
        </div>

        {loading ? (
          <p className={muted}>Loading activity records...</p>
        ) : logs.length === 0 ? (
          <div className="rounded-xl bg-slate-500/10 p-8 text-center">
            <p className="text-lg font-semibold">No activity found</p>
            <p className={`text-sm mt-2 ${muted}`}>
              Activity records will appear here when you use your vault.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className={muted}>
                <tr>
                  <th className="p-3">Event</th>
                  <th className="p-3">Category</th>
                  <th className="p-3">Details</th>
                  <th className="p-3">Date &amp; Time</th>
                </tr>
              </thead>

              <tbody>
                {logs.map((log, index) => (
                  <tr
                    key={log.id || `${log.event}-${index}`}
                    className="border-t border-slate-500/20"
                  >
                    <td className={`p-3 font-semibold ${getEventColor(log.event || '')}`}>
                      {formatEvent(log.event)}
                    </td>
                    <td className="p-3">
                      <span className="rounded-lg bg-slate-500/10 px-3 py-1 text-xs">
                        {formatCategory(log.category)}
                      </span>
                    </td>
                    <td className="p-3 min-w-52">
                      {(() => {
                        const details = log.details && typeof log.details === 'object'
                          ? log.details
                          : {}
                        const safeFields = ['filename', 'file_name', 'document_name', 'action', 'status', 'file_type']
                        const entries = safeFields
                          .filter((key) => details[key] !== undefined && details[key] !== null)
                          .map((key) => [key, details[key]])
                        return entries.length > 0 ? (
                          <div className="space-y-1">
                            {entries.map(([key, value]) => (
                              <p key={key} className={`text-xs ${muted}`}>
                                <span className="font-semibold">{formatCategory(key)}:</span>{' '}
                                {String(value)}
                              </p>
                            ))}
                          </div>
                        ) : (
                          <span className={muted}>No safe details available</span>
                        )
                      })()}
                    </td>
                    <td className={`p-3 whitespace-nowrap ${muted}`}>
                      {formatDate(log.created_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {!loading && total > LIMIT && (
          <div className="flex flex-wrap justify-between items-center gap-4 mt-6 border-t border-slate-500/20 pt-5">
            <p className={`text-sm ${muted}`}>
              Page {page + 1} of {totalPages}
            </p>

            <div className="flex gap-3">
              <button
                onClick={() => setPage((previous) => Math.max(0, previous - 1))}
                disabled={page === 0 || loading}
                className="rounded-xl border border-slate-500/30 px-4 py-2 disabled:opacity-40"
              >
                ← Previous
              </button>

              <button
                onClick={() => setPage((previous) => Math.min(totalPages - 1, previous + 1))}
                disabled={page >= totalPages - 1 || loading}
                className="rounded-xl border border-cyan-500 px-4 py-2 text-cyan-400 disabled:opacity-40"
              >
                Next →
              </button>
            </div>
          </div>
        )}
      </section>

    </div>
  )
}

export default ActivityLogs
