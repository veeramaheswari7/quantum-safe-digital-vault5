
import { useCallback, useEffect, useState } from 'react'

const API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

async function fetchKeyManagement(token) {
  const response = await fetch(`${API_URL}/api/key-management/`, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
      Accept: 'application/json',
    },
  })

  const result = await response.json().catch(() => ({}))

  if (!response.ok) {
    throw new Error(result.detail || 'Unable to load Key Management.')
  }

  return result
}

function Status({ configured }) {
  return (
    <span
      className={`text-sm font-semibold ${
        configured ? 'text-emerald-400' : 'text-amber-400'
      }`}
    >
      {configured ? '✓ Configured' : '⚠ Not Configured'}
    </span>
  )
}

function KeyManagement({ token, darkMode }) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const panel = darkMode
    ? 'bg-[#151f32] border-slate-700 text-white'
    : 'bg-white border-slate-200 text-slate-900'

  const muted = darkMode ? 'text-slate-400' : 'text-slate-500'

  const loadKeyManagement = useCallback(async () => {
    if (!token) {
      setError('Authentication token is missing. Please log in again.')
      setLoading(false)
      return
    }

    setLoading(true)
    setError('')

    try {
      const result = await fetchKeyManagement(token)
      setData(result)
    } catch (err) {
      setError(err.message || 'Something went wrong.')
    } finally {
      setLoading(false)
    }
  }, [token])

  useEffect(() => {
    let active = true

    if (!token) {
      Promise.resolve().then(() => {
        if (active) {
          setError('Authentication token is missing. Please log in again.')
          setLoading(false)
        }
      })

      return () => {
        active = false
      }
    }

    fetchKeyManagement(token)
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
  }, [token])

  if (loading) {
    return (
      <section className={`rounded-2xl border p-8 ${panel}`}>
        <p className={muted}>Loading key inventory...</p>
      </section>
    )
  }

  if (error) {
    return (
      <section className={`rounded-2xl border p-6 ${panel}`}>
        <h3 className="text-xl font-bold mb-3">Key Management</h3>
        <p className="text-red-400">{error}</p>
        <button
          onClick={loadKeyManagement}
          className="mt-4 rounded-xl bg-cyan-500 px-5 py-2 text-white"
        >
          Retry
        </button>
      </section>
    )
  }

  if (!data) return null

  const account = data.account || {}
  const keys = data.key_inventory || []
  const vault = data.vault || {}
  const policy = data.management_policy || {}
  const timestamps = data.timestamps || {}
  const formatDate = (value) => value ? new Date(value).toLocaleString() : 'Not recorded'

  return (
    <div className="space-y-6">
      <section className={`rounded-2xl border p-6 md:p-8 ${panel}`}>
        <div className="flex flex-wrap justify-between items-start gap-4">
          <div>
            <p className="text-cyan-400 text-sm font-semibold">
              CRYPTOGRAPHIC KEY CONTROL
            </p>
            <h3 className="text-2xl font-bold mt-2">
              Key Management Center
            </h3>
            <p className={`text-sm mt-3 ${muted}`}>
              Monitor your post-quantum cryptographic keys, vault protection
              and key storage configuration.
            </p>
          </div>
          <span className="rounded-xl bg-emerald-500/10 text-emerald-400 px-4 py-2 text-sm font-semibold">
            Protected Key Inventory
          </span>
        </div>

        <button
          onClick={loadKeyManagement}
          className="mt-6 rounded-xl bg-cyan-500 hover:bg-cyan-600 px-5 py-3 text-white font-semibold"
        >
          ↻ Refresh Key Inventory
        </button>
      </section>

      <section className={`rounded-2xl border p-6 ${panel}`}>
        <h3 className="text-lg font-bold mb-4">Account Information</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="rounded-xl bg-slate-500/10 p-4">
            <p className={`text-xs ${muted}`}>Account Name</p>
            <p className="font-semibold mt-2">{account.name || 'N/A'}</p>
          </div>
          <div className="rounded-xl bg-slate-500/10 p-4">
            <p className={`text-xs ${muted}`}>Email Address</p>
            <p className="font-semibold mt-2 break-all">
              {account.email || 'N/A'}
            </p>
          </div>
        </div>
      </section>

      <section className={`rounded-2xl border p-6 ${panel}`}>
        <h3 className="text-xl font-bold mb-2">
          Cryptographic Key Inventory
        </h3>
        <p className={`text-sm mb-6 ${muted}`}>
          Your configured post-quantum keys and their protection status.
        </p>

        {keys.length === 0 ? (
          <p className={muted}>No key inventory information available.</p>
        ) : (
          <div className="space-y-5">
            {keys.map((key, index) => (
              <div
                key={`${key.algorithm}-${index}`}
                className="rounded-xl border border-slate-500/20 p-5"
              >
                <div className="flex flex-wrap justify-between gap-3">
                  <div>
                    <h4 className="font-bold text-lg">{key.name}</h4>
                    <p className="text-cyan-400 text-sm mt-1">
                      {key.algorithm}
                    </p>
                  </div>
                  <Status configured={key.status === 'configured'} />
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mt-6">
                  <div>
                    <p className={`text-xs ${muted}`}>Key Version</p>
                    <p className="font-semibold mt-1">
                      {key.version ?? 'N/A'}
                    </p>
                  </div>
                  <div>
                    <p className={`text-xs ${muted}`}>Public Key</p>
                    <p className={`font-semibold mt-1 ${
                      key.public_key_configured
                        ? 'text-emerald-400'
                        : 'text-amber-400'
                    }`}>
                      {key.public_key_configured ? 'Available' : 'Unavailable'}
                    </p>
                  </div>
                  <div>
                    <p className={`text-xs ${muted}`}>Private Key</p>
                    <p className={`font-semibold mt-1 ${
                      key.private_key_protected
                        ? 'text-emerald-400'
                        : 'text-amber-400'
                    }`}>
                      {key.private_key_protected ? 'Protected' : 'Not Protected'}
                    </p>
                  </div>
                  <div>
                    <p className={`text-xs ${muted}`}>Storage Protection</p>
                    <p className="font-semibold mt-1 text-sm">
                      {key.storage_protection || 'N/A'}
                    </p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className={`rounded-2xl border p-6 ${panel}`}>
        <h3 className="text-xl font-bold mb-5">Vault Configuration</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="rounded-xl bg-slate-500/10 p-5">
            <p className={`text-sm ${muted}`}>Vault Status</p>
            <p className="mt-2 font-semibold">
              <Status configured={vault.configured} />
            </p>
          </div>
          <div className="rounded-xl bg-slate-500/10 p-5">
            <p className={`text-sm ${muted}`}>Vault Version</p>
            <p className="mt-2 font-semibold">{vault.version ?? 'N/A'}</p>
          </div>
          <div className="rounded-xl bg-slate-500/10 p-5">
            <p className={`text-sm ${muted}`}>
              Private Key Password Protection
            </p>
            <p className="mt-2">
              <Status configured={vault.private_keys_password_protected} />
            </p>
          </div>
          <div className="rounded-xl bg-slate-500/10 p-5">
            <p className={`text-sm ${muted}`}>Vault Recovery</p>
            <p className="mt-2">
              <Status configured={vault.recovery_configured} />
            </p>
          </div>
        </div>
      </section>

      <section className={`rounded-2xl border p-6 ${panel}`}>
        <h3 className="text-xl font-bold mb-5">Key Lifecycle Timestamps</h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="rounded-xl bg-slate-500/10 p-4">
            <p className={`text-xs ${muted}`}>Account Created</p>
            <p className="font-semibold mt-2">{formatDate(timestamps.account_created_at)}</p>
          </div>
          <div className="rounded-xl bg-slate-500/10 p-4">
            <p className={`text-xs ${muted}`}>Vault Updated</p>
            <p className="font-semibold mt-2">{formatDate(timestamps.vault_updated_at)}</p>
          </div>
          <div className="rounded-xl bg-slate-500/10 p-4">
            <p className={`text-xs ${muted}`}>Recovery Rotated</p>
            <p className="font-semibold mt-2">{formatDate(timestamps.recovery_rotated_at)}</p>
          </div>
        </div>
      </section>

      <section className={`rounded-2xl border p-6 ${panel}`}>
        <h3 className="text-xl font-bold mb-5">Key Management Policy</h3>
        <div className="space-y-4">
          <div className="flex flex-wrap justify-between items-center gap-3 border-b border-slate-500/20 pb-4">
            <div>
              <p className="font-semibold">Private Key Exposure</p>
              <p className={`text-xs mt-1 ${muted}`}>
                Private key material is not returned by this API.
              </p>
            </div>
            <span className="text-emerald-400 font-semibold">
              {policy.private_keys_exposed === false
                ? '✓ Not Exposed'
                : 'Check Required'}
            </span>
          </div>
          <div className="flex flex-wrap justify-between items-center gap-3 border-b border-slate-500/20 pb-4">
            <div>
              <p className="font-semibold">Master Key Rotation</p>
              <p className={`text-xs mt-1 ${muted}`}>
                Key rotation management policy.
              </p>
            </div>
            <span className="text-cyan-400 font-semibold">
              {policy.master_key_rotation || 'N/A'}
            </span>
          </div>
          <div className="flex flex-wrap justify-between items-center gap-3">
            <div>
              <p className="font-semibold">Automatic Key Rotation</p>
              <p className={`text-xs mt-1 ${muted}`}>
                Automatic rotation configuration.
              </p>
            </div>
            <span className={`font-semibold ${
              policy.automatic_key_rotation
                ? 'text-emerald-400'
                : 'text-amber-400'
            }`}>
              {policy.automatic_key_rotation ? 'Enabled' : 'Disabled'}
            </span>
          </div>
        </div>
      </section>

    </div>
  )
}

export default KeyManagement
