
import { useCallback, useEffect, useState } from 'react'

const API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

async function fetchSecurity(token, signal) {
  const response = await fetch(`${API_URL}/api/security-center/`, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
      Accept: 'application/json',
    },
    signal,
  })

  const result = await response.json().catch(() => ({}))

  if (!response.ok) {
    throw new Error(result.detail || 'Unable to load Security Center.')
  }

  return result
}

function Status({ status }) {
  const normalizedStatus = String(status || '').toLowerCase()

  const passed = [
    'passed',
    'pass',
    'success',
    'secure',
    'configured',
  ].includes(normalizedStatus)

  return (
    <span
      className={`text-sm font-semibold ${
        passed ? 'text-emerald-400' : 'text-amber-400'
      }`}
    >
      {passed ? '✓ Passed' : '⚠ Attention Required'}
    </span>
  )
}

function StatCard({ label, value, description, panel, muted }) {
  return (
    <div className={`rounded-2xl border p-5 ${panel}`}>
      <p className={`text-sm ${muted}`}>{label}</p>
      <h3 className="text-3xl font-bold mt-3">{value}</h3>
      <p className={`text-xs mt-2 ${muted}`}>{description}</p>
    </div>
  )
}

function SecurityCheck({ check, panel, muted }) {
  return (
    <div className={`rounded-xl border border-slate-500/20 p-4 ${panel}`}>
      <div className="flex flex-wrap justify-between items-center gap-3">
        <h4 className="font-semibold">{check.name}</h4>
        <Status status={check.status} />
      </div>

      <p className={`text-sm mt-2 ${muted}`}>
        {check.description || 'Security configuration checked.'}
      </p>
    </div>
  )
}

function SecurityCenter({ token, darkMode }) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(Boolean(token))
  const [error, setError] = useState('')

  const [recoveryCode, setRecoveryCode] = useState('')
  const [newVaultPassword, setNewVaultPassword] = useState('')
  const [confirmVaultPassword, setConfirmVaultPassword] = useState('')
  const [recoveryBusy, setRecoveryBusy] = useState(false)
  const [recoveryError, setRecoveryError] = useState('')
  const [recoverySuccess, setRecoverySuccess] = useState('')
  const [newRecoveryCode, setNewRecoveryCode] = useState('')

  const panel = darkMode
    ? 'bg-[#151f32] border-slate-700 text-white'
    : 'bg-white border-slate-200 text-slate-900'

  const muted = darkMode
    ? 'text-slate-400'
    : 'text-slate-500'

  // FETCH SECURITY DATA

  const loadSecurity = useCallback(async (signal) => {
    if (!token) return

    setLoading(true)
    setError('')

    try {
      const result = await fetchSecurity(token, signal)

      if (!signal?.aborted) {
        setData(result)
      }
    } catch (err) {
      if (err.name !== 'AbortError' && !signal?.aborted) {
        setError(err.message || 'Something went wrong.')
      }
    } finally {
      if (!signal?.aborted) {
        setLoading(false)
      }
    }
  }, [token])

  // INITIAL SECURITY DATA LOADING
  // The request is deferred to avoid the React set-state-in-effect lint error.

  useEffect(() => {
    if (!token) return undefined

    const controller = new AbortController()

    const timeoutId = window.setTimeout(() => {
      loadSecurity(controller.signal)
    }, 0)

    return () => {
      window.clearTimeout(timeoutId)
      controller.abort()
    }
  }, [token, loadSecurity])

  async function handleVaultRecovery(event) {
    event.preventDefault()
    setRecoveryError('')
    setRecoverySuccess('')
    setNewRecoveryCode('')

    if (!recoveryCode.trim()) {
      setRecoveryError('Enter your existing vault recovery code.')
      return
    }

    if (newVaultPassword.length < 8) {
      setRecoveryError('New vault password must contain at least 8 characters.')
      return
    }

    if (newVaultPassword !== confirmVaultPassword) {
      setRecoveryError('The new vault passwords do not match.')
      return
    }

    setRecoveryBusy(true)

    try {
      const response = await fetch(`${API_URL}/api/auth/recover-vault`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${token}`,
          'Content-Type': 'application/json',
          Accept: 'application/json',
        },
        body: JSON.stringify({
          recovery_code: recoveryCode.trim(),
          new_vault_password: newVaultPassword,
        }),
      })

      const result = await response.json().catch(() => ({}))

      if (!response.ok) {
        throw new Error(
          result.detail || 'Vault recovery failed. Check your recovery code.'
        )
      }

      setNewRecoveryCode(result.recovery_code || '')
      setRecoverySuccess(
        result.message || 'Vault password successfully updated.'
      )

      setRecoveryCode('')
      setNewVaultPassword('')
      setConfirmVaultPassword('')

      await loadSecurity()
    } catch (err) {
      setRecoveryError(err.message || 'Unable to recover vault.')
    } finally {
      setRecoveryBusy(false)
    }
  }

  if (!token) {
    return (
      <section className={`rounded-2xl border p-6 ${panel}`}>
        <h3 className="text-xl font-bold mb-3">
          Security Center
        </h3>

        <p className="text-red-400">
          Authentication token is missing. Please log in again.
        </p>
      </section>
    )
  }

  if (loading && !data) {
    return (
      <section className={`rounded-2xl border p-8 ${panel}`}>
        <p className={muted}>Loading Security Center...</p>
      </section>
    )
  }

  if (error && !data) {
    return (
      <section className={`rounded-2xl border p-6 ${panel}`}>
        <h3 className="text-xl font-bold mb-3">
          Security Center
        </h3>

        <p className="text-red-400">{error}</p>

        <button
          type="button"
          onClick={() => loadSecurity()}
          className="mt-4 rounded-xl bg-cyan-500 hover:bg-cyan-600 px-5 py-2 text-white"
        >
          Retry
        </button>
      </section>
    )
  }

  if (!data) return null

  // BACKEND DATA

  const documents = data.documents || {}
  const keys = data.keys || {}
  const recovery = data.recovery || {}
  const vault = data.vault || {}

  const mlKemConfigured = Boolean(keys.ml_kem_configured)
  const mlDsaConfigured = Boolean(keys.ml_dsa_configured)

  const vaultRecoveryConfigured = Boolean(
    recovery.vault_recovery_configured
  )

  const accountRecoveryConfigured = Boolean(
    recovery.account_recovery_configured
  )

  const vaultPasswordConfigured = Boolean(vault.configured)

  // SECURITY CHECKS

  const securityChecks = data.security_checks?.length
    ? data.security_checks
    : [
        {
          name: 'ML-KEM-768 key configuration',
          status: mlKemConfigured ? 'passed' : 'failed',
          description: 'Post-quantum key exchange is configured.',
        },
        {
          name: 'ML-DSA-65 signing configuration',
          status: mlDsaConfigured ? 'passed' : 'failed',
          description: 'Post-quantum digital signing is configured.',
        },
        {
          name: 'Vault password protection',
          status: vaultPasswordConfigured ? 'passed' : 'failed',
          description: 'Encrypted private-key storage is configured.',
        },
        {
          name: 'Vault recovery',
          status: vaultRecoveryConfigured ? 'passed' : 'failed',
          description: 'Vault recovery keys are configured.',
        },
        {
          name: 'Account recovery',
          status: accountRecoveryConfigured ? 'passed' : 'failed',
          description: 'Account recovery is configured.',
        },
        {
          name: 'Document digital signatures',
          status:
            Number(documents.signed ?? 0) === Number(documents.total ?? 0)
              ? 'passed'
              : 'failed',
          description: `${documents.signed ?? 0} of ${documents.total ?? 0} documents have a recorded digital signature.`,
        },
      ]

  const isSecure =
    String(data.overall_status || '').toLowerCase() === 'secure'

  return (
    <div className="space-y-6">

      {/* SECURITY OVERVIEW */}

      <section className={`rounded-2xl border p-6 md:p-8 ${panel}`}>
        <div className="flex flex-wrap justify-between items-start gap-4">
          <div>
            <p className="text-cyan-400 text-sm font-semibold">
              QUANTUM-SAFE PROTECTION
            </p>

            <h3 className="text-2xl font-bold mt-2">
              Security Overview
            </h3>

            <p className={`text-sm mt-3 ${muted}`}>
              Monitor your cryptographic configuration, document protection,
              digital signatures and recovery settings.
            </p>
          </div>

          <span
            className={`rounded-xl px-4 py-2 text-sm font-semibold ${
              isSecure
                ? 'bg-emerald-500/10 text-emerald-400'
                : 'bg-amber-500/10 text-amber-400'
            }`}
          >
            {isSecure ? '✓ Secure' : '⚠ Attention Required'}
          </span>
        </div>

        <button
          type="button"
          onClick={() => loadSecurity()}
          disabled={loading}
          className="mt-6 rounded-xl bg-cyan-500 hover:bg-cyan-600 disabled:opacity-50 px-5 py-3 text-white font-semibold"
        >
          {loading ? 'Refreshing...' : '↻ Refresh Security Status'}
        </button>

        {error && (
          <p className="text-amber-400 text-sm mt-3">
            Refresh failed: {error}
          </p>
        )}
      </section>

      {/* DOCUMENT STATISTICS */}

      <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <StatCard
          label="Total Documents"
          value={documents.total ?? 0}
          description="Documents in your vault"
          panel={panel}
          muted={muted}
        />

        <StatCard
          label="Signed Documents"
          value={documents.signed ?? 0}
          description="Digitally signed documents"
          panel={panel}
          muted={muted}
        />

        <StatCard
          label="Active Documents"
          value={documents.active ?? 0}
          description="Currently available documents"
          panel={panel}
          muted={muted}
        />

        <StatCard
          label="Deleted Documents"
          value={documents.deleted ?? 0}
          description="Documents in Recycle Bin"
          panel={panel}
          muted={muted}
        />
      </section>

      {/* SECURITY CHECKS */}

      <section className={`rounded-2xl border p-6 ${panel}`}>
        <h3 className="text-xl font-bold mb-2">
          Security Checks
        </h3>

        <p className={`text-sm mb-6 ${muted}`}>
          Live security configuration checks from your backend.
        </p>

        <div className="space-y-4">
          {securityChecks.map((check, index) => (
            <SecurityCheck
              key={`${check.name}-${index}`}
              check={check}
              panel={panel}
              muted={muted}
            />
          ))}
        </div>
      </section>

      {/* POST-QUANTUM CRYPTOGRAPHY */}

      <section className={`rounded-2xl border p-6 ${panel}`}>
        <h3 className="text-xl font-bold mb-2">
          Post-Quantum Cryptography
        </h3>

        <p className={`text-sm mb-6 ${muted}`}>
          Your vault uses post-quantum cryptographic algorithms.
        </p>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">

          {/* ML-KEM-768 */}

          <div className="rounded-xl border border-slate-500/20 p-5">
            <div className="flex justify-between items-center gap-2">
              <h4 className="font-bold text-lg">ML-KEM-768</h4>

              <span
                className={`text-xs font-semibold ${
                  mlKemConfigured
                    ? 'text-emerald-400'
                    : 'text-amber-400'
                }`}
              >
                {mlKemConfigured ? 'Configured' : 'Not Configured'}
              </span>
            </div>

            <p className={`text-sm mt-3 ${muted}`}>
              Module-Lattice-Based Key Encapsulation Mechanism.
              Used to establish shared encryption secrets.
            </p>

            <div className="mt-5 border-t border-slate-500/20 pt-4">
              <p className={`text-xs ${muted}`}>Key Version</p>

              <p className="font-semibold mt-1">
                {keys.ml_kem_version ?? 'N/A'}
              </p>
            </div>
          </div>

          {/* ML-DSA-65 */}

          <div className="rounded-xl border border-slate-500/20 p-5">
            <div className="flex justify-between items-center gap-2">
              <h4 className="font-bold text-lg">ML-DSA-65</h4>

              <span
                className={`text-xs font-semibold ${
                  mlDsaConfigured
                    ? 'text-emerald-400'
                    : 'text-amber-400'
                }`}
              >
                {mlDsaConfigured ? 'Configured' : 'Not Configured'}
              </span>
            </div>

            <p className={`text-sm mt-3 ${muted}`}>
              Module-Lattice-Based Digital Signature Algorithm.
              Used to sign and verify documents.
            </p>

            <div className="mt-5 border-t border-slate-500/20 pt-4">
              <p className={`text-xs ${muted}`}>Key Version</p>

              <p className="font-semibold mt-1">
                {keys.ml_dsa_version ?? 'N/A'}
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* RECOVERY CONFIGURATION */}

      <section className={`rounded-2xl border p-6 ${panel}`}>
        <h3 className="text-xl font-bold mb-2">
          Recovery Configuration
        </h3>

        <p className={`text-sm mb-6 ${muted}`}>
          Check the recovery options configured for your account and vault.
        </p>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">

          <div className="rounded-xl bg-slate-500/10 p-5">
            <p className="font-semibold">Vault Recovery</p>

            <p
              className={`text-sm mt-3 ${
                vaultRecoveryConfigured
                  ? 'text-emerald-400'
                  : 'text-amber-400'
              }`}
            >
              {vaultRecoveryConfigured
                ? '✓ Configured'
                : '⚠ Not Configured'}
            </p>
          </div>

          <div className="rounded-xl bg-slate-500/10 p-5">
            <p className="font-semibold">Account Recovery</p>

            <p
              className={`text-sm mt-3 ${
                accountRecoveryConfigured
                  ? 'text-emerald-400'
                  : 'text-amber-400'
              }`}
            >
              {accountRecoveryConfigured
                ? '✓ Configured'
                : '⚠ Not Configured'}
            </p>
          </div>
        </div>
      </section>

      {/* VAULT RECOVERY FORM */}

      <section className={`rounded-2xl border p-6 ${panel}`}>
        <h3 className="text-xl font-bold mb-2">
          Recover Vault Password
        </h3>

        <p className={`text-sm mb-5 ${muted}`}>
          Use your vault recovery code to replace your existing vault password.
          This does not change your account login password.
        </p>

        <form onSubmit={handleVaultRecovery} className="space-y-4">
          <div>
            <label htmlFor="vault-recovery-code" className="block text-sm font-medium mb-2">
              Existing Vault Recovery Code
            </label>
            <input
              id="vault-recovery-code"
              type="password"
              autoComplete="off"
              value={recoveryCode}
              onChange={(event) => setRecoveryCode(event.target.value)}
              required
              maxLength={256}
              className="w-full rounded-xl border border-slate-500/30 bg-slate-500/10 px-4 py-3 outline-none focus:border-cyan-500"
              placeholder="Enter your vault recovery code"
            />
          </div>

          <div>
            <label htmlFor="new-vault-password" className="block text-sm font-medium mb-2">
              New Vault Password
            </label>
            <input
              id="new-vault-password"
              type="password"
              autoComplete="new-password"
              value={newVaultPassword}
              onChange={(event) => setNewVaultPassword(event.target.value)}
              required
              minLength={8}
              maxLength={256}
              className="w-full rounded-xl border border-slate-500/30 bg-slate-500/10 px-4 py-3 outline-none focus:border-cyan-500"
              placeholder="Enter new vault password"
            />
          </div>

          <div>
            <label htmlFor="confirm-vault-password" className="block text-sm font-medium mb-2">
              Confirm New Vault Password
            </label>
            <input
              id="confirm-vault-password"
              type="password"
              autoComplete="new-password"
              value={confirmVaultPassword}
              onChange={(event) => setConfirmVaultPassword(event.target.value)}
              required
              minLength={8}
              maxLength={256}
              className="w-full rounded-xl border border-slate-500/30 bg-slate-500/10 px-4 py-3 outline-none focus:border-cyan-500"
              placeholder="Confirm new vault password"
            />
          </div>

          {recoveryError && (
            <p role="alert" className="text-sm text-red-400">
              {recoveryError}
            </p>
          )}

          {recoverySuccess && (
            <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-4">
              <p className="font-semibold text-emerald-400">
                {recoverySuccess}
              </p>

              {newRecoveryCode ? (
                <>
                  <p className="text-sm mt-3">
                    Your new vault recovery code:
                  </p>

                  <code className="block break-all rounded-lg bg-black/20 p-3 mt-2 text-sm select-all">
                    {newRecoveryCode}
                  </code>

                  <button
                    type="button"
                    onClick={() => {
                      navigator.clipboard.writeText(newRecoveryCode)
                    }}
                    className="mt-3 rounded-lg bg-emerald-600 hover:bg-emerald-700 px-4 py-2 text-white text-sm"
                  >
                    Copy New Recovery Code
                  </button>
                </>
              ) : (
                <p className="text-sm mt-2 text-amber-400">
                  The server did not return a new recovery code. Contact support
                  before relying on this vault recovery.
                </p>
              )}

              <p className="text-sm mt-3 text-amber-400">
                Your previous recovery code is no longer valid. Save the new
                code securely. It will not be displayed again.
              </p>
            </div>
          )}

          <button
            type="submit"
            disabled={recoveryBusy}
            className="rounded-xl bg-cyan-500 hover:bg-cyan-600 disabled:opacity-50 px-6 py-3 text-white font-semibold"
          >
            {recoveryBusy ? 'Recovering Vault...' : 'Recover Vault'}
          </button>
        </form>
      </section>

      {/* CRYPTOGRAPHIC PROTECTION */}

      <section className={`rounded-2xl border p-6 ${panel}`}>
        <h3 className="text-lg font-bold mb-3">
          Cryptographic Protection
        </h3>

        <ul className={`text-sm space-y-3 ${muted}`}>
          <li>✓ ML-KEM-768 for post-quantum key encapsulation.</li>
          <li>✓ HKDF-SHA256 for cryptographic key derivation.</li>
          <li>✓ AES-256-GCM for authenticated document encryption.</li>
          <li>✓ ML-DSA-65 for post-quantum digital signatures.</li>
          <li>✓ Password-protected private-key storage.</li>
        </ul>
      </section>

    </div>
  )
}

export default SecurityCenter
