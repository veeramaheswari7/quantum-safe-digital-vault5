
import { useState } from 'react'

const API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'
const REGISTER_ENDPOINT = `${API_URL}/api/auth/register`

function Register({ onRegistered, onBackToLogin }) {
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [loginPassword, setLoginPassword] = useState('')
  const [confirmLoginPassword, setConfirmLoginPassword] = useState('')
  const [vaultPassword, setVaultPassword] = useState('')
  const [confirmVaultPassword, setConfirmVaultPassword] = useState('')

  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [registrationResult, setRegistrationResult] = useState(null)
  const [codeCopied, setCodeCopied] = useState(false)

  const handleRegister = async (event) => {
    event.preventDefault()
    setError('')

    if (
      !name.trim() ||
      !email.trim() ||
      !loginPassword ||
      !confirmLoginPassword ||
      !vaultPassword ||
      !confirmVaultPassword
    ) {
      setError('Please fill in all fields.')
      return
    }

    if (loginPassword.length < 8 || vaultPassword.length < 8) {
      setError('Both passwords must contain at least 8 characters.')
      return
    }

    if (loginPassword !== confirmLoginPassword) {
      setError('Login passwords do not match.')
      return
    }

    if (vaultPassword !== confirmVaultPassword) {
      setError('Vault passwords do not match.')
      return
    }

    if (loginPassword === vaultPassword) {
      setError('Your login password and vault password must be different.')
      return
    }

    setLoading(true)

    try {
      const response = await fetch(REGISTER_ENDPOINT, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'application/json',
        },
        body: JSON.stringify({
          name: name.trim(),
          email: email.trim(),
          login_password: loginPassword,
          vault_password: vaultPassword,
        }),
      })

      const result = await response.json().catch(() => ({}))

      if (!response.ok) {
        throw new Error(
          result.detail || result.message || 'Registration failed.'
        )
      }

      if (!result.recovery_code) {
        throw new Error(
          'Your account may have been created, but the server did not return the vault recovery code. Contact the administrator before trying to register again.'
        )
      }

      setRegistrationResult({
        message: result.message || 'Account created successfully.',
        recoveryCode: result.recovery_code,
        warning: result.recovery_warning ||
          'Save your vault recovery code securely. It will not be shown again.',
      })

      setLoginPassword('')
      setConfirmLoginPassword('')
      setVaultPassword('')
      setConfirmVaultPassword('')
    } catch (err) {
      setError(err.message || 'Unable to connect to the server.')
    } finally {
      setLoading(false)
    }
  }

  const copyRecoveryCode = async () => {
    if (!registrationResult?.recoveryCode) return

    try {
      await navigator.clipboard.writeText(registrationResult.recoveryCode)
      setCodeCopied(true)
    } catch {
      setCodeCopied(false)
      setError('Copy failed. Please select and copy the recovery code manually.')
    }
  }

  const finishRegistration = () => {
    if (onRegistered) {
      onRegistered(email.trim())
    } else if (onBackToLogin) {
      onBackToLogin()
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#0b1220] px-4 py-8">
      <div className="w-full max-w-lg rounded-2xl border border-slate-700 bg-[#151f32] p-8 shadow-xl">

        <div className="mb-8 text-center">
          <div className="mb-3 text-4xl">⚛️</div>

          <h1 className="text-2xl font-bold text-white">
            Create Your DHARVIKAJ Account
          </h1>

          <p className="mt-2 text-sm text-slate-400">
            Quantum-Safe Digital Vault
          </p>
        </div>

        {registrationResult ? (
          <div className="space-y-5">
            <div className="rounded-xl border border-green-500/30 bg-green-500/10 p-4">
              <div className="mb-2 text-2xl">✅</div>
              <h2 className="font-semibold text-green-400">
                Registration Successful!
              </h2>
              <p className="mt-2 text-sm text-slate-300">
                {registrationResult.message}
              </p>
              <p className="mt-2 text-sm text-slate-300">
                Your post-quantum keys and secure vault have been initialized.
              </p>
            </div>

            <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-4">
              <h2 className="mb-2 font-semibold text-amber-400">
                Your Vault Recovery Code
              </h2>

              <p className="mb-3 text-xs text-slate-300">
                Save this code somewhere secure. It is required to recover
                access to your vault if you forget your vault password.
              </p>

              <div className="break-all rounded-lg bg-[#0b1220] p-3 font-mono text-sm text-white select-all">
                {registrationResult.recoveryCode}
              </div>

              <button
                type="button"
                onClick={copyRecoveryCode}
                className="mt-3 w-full rounded-lg border border-amber-500/40 px-4 py-2 text-sm font-semibold text-amber-300 hover:bg-amber-500/10"
              >
                {codeCopied ? '✓ Copied' : 'Copy Vault Recovery Code'}
              </button>

              <p className="mt-3 text-xs text-amber-300">
                {registrationResult.warning}
              </p>
            </div>

            <div className="rounded-xl border border-cyan-500/20 bg-cyan-500/5 p-3">
              <p className="text-xs text-cyan-200">
                Important: This is your VAULT recovery code. It is different
                from your ACCOUNT recovery code.
              </p>
            </div>

            <button
              type="button"
              onClick={finishRegistration}
              className="w-full rounded-xl bg-cyan-500 px-5 py-3 font-semibold text-white transition hover:bg-cyan-600"
            >
              Continue to Login
            </button>
          </div>
        ) : (
          <form onSubmit={handleRegister} className="space-y-4">
            <div>
              <label className="mb-2 block text-sm font-medium text-slate-300">
                Full Name
              </label>
              <input
                type="text"
                value={name}
                onChange={(event) => setName(event.target.value)}
                placeholder="Enter your full name"
                autoComplete="name"
                maxLength={100}
                required
                className="w-full rounded-xl border border-slate-600 bg-[#0b1220] px-4 py-3 text-white outline-none focus:border-cyan-400"
              />
            </div>

            <div>
              <label className="mb-2 block text-sm font-medium text-slate-300">
                Email Address
              </label>
              <input
                type="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                placeholder="Enter your email"
                autoComplete="email"
                required
                className="w-full rounded-xl border border-slate-600 bg-[#0b1220] px-4 py-3 text-white outline-none focus:border-cyan-400"
              />
            </div>

            <div>
              <label className="mb-2 block text-sm font-medium text-slate-300">
                Login Password
              </label>
              <input
                type="password"
                value={loginPassword}
                onChange={(event) => setLoginPassword(event.target.value)}
                placeholder="Create login password (minimum 8 characters)"
                autoComplete="new-password"
                minLength={8}
                maxLength={256}
                required
                className="w-full rounded-xl border border-slate-600 bg-[#0b1220] px-4 py-3 text-white outline-none focus:border-cyan-400"
              />
            </div>

            <div>
              <label className="mb-2 block text-sm font-medium text-slate-300">
                Confirm Login Password
              </label>
              <input
                type="password"
                value={confirmLoginPassword}
                onChange={(event) => setConfirmLoginPassword(event.target.value)}
                placeholder="Confirm login password"
                autoComplete="new-password"
                minLength={8}
                required
                className="w-full rounded-xl border border-slate-600 bg-[#0b1220] px-4 py-3 text-white outline-none focus:border-cyan-400"
              />
            </div>

            <div>
              <label className="mb-2 block text-sm font-medium text-slate-300">
                Vault Password
              </label>
              <input
                type="password"
                value={vaultPassword}
                onChange={(event) => setVaultPassword(event.target.value)}
                placeholder="Create a separate vault password"
                autoComplete="new-password"
                minLength={8}
                maxLength={256}
                required
                className="w-full rounded-xl border border-slate-600 bg-[#0b1220] px-4 py-3 text-white outline-none focus:border-cyan-400"
              />
            </div>

            <div>
              <label className="mb-2 block text-sm font-medium text-slate-300">
                Confirm Vault Password
              </label>
              <input
                type="password"
                value={confirmVaultPassword}
                onChange={(event) => setConfirmVaultPassword(event.target.value)}
                placeholder="Confirm vault password"
                autoComplete="new-password"
                minLength={8}
                required
                className="w-full rounded-xl border border-slate-600 bg-[#0b1220] px-4 py-3 text-white outline-none focus:border-cyan-400"
              />
            </div>

            <div className="rounded-xl border border-cyan-500/20 bg-cyan-500/5 p-3">
              <p className="text-xs text-cyan-200">
                Your login password and vault password must be different.
                The login password authenticates your account; the vault
                password protects your post-quantum private keys.
              </p>
            </div>

            {error && (
              <div
                role="alert"
                className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-400"
              >
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-xl bg-cyan-500 px-5 py-3 font-semibold text-white transition hover:bg-cyan-600 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {loading ? 'Creating Secure Account...' : 'Create Account'}
            </button>

            <button
              type="button"
              onClick={onBackToLogin}
              disabled={loading}
              className="w-full rounded-xl border border-slate-600 px-5 py-3 font-semibold text-slate-300 hover:bg-slate-700/40 disabled:opacity-50"
            >
              Back to Login
            </button>
          </form>
        )}

        <p className="mt-8 text-center text-xs text-slate-500">
          Protected by post-quantum cryptographic technology
        </p>
      </div>
    </div>
  )
}

export default Register
