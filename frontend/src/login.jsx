import { useState } from 'react'

const API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'
const LOGIN_ENDPOINT = `${API_URL}/api/auth/login`
const RECOVERY_ENDPOINT = `${API_URL}/api/auth/recover-login`

function Login({ onLogin, onShowRegister }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const [showForgotPassword, setShowForgotPassword] = useState(false)
  const [recoveryCode, setRecoveryCode] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [recoveryLoading, setRecoveryLoading] = useState(false)
  const [recoveryError, setRecoveryError] = useState('')
  const [recoverySuccess, setRecoverySuccess] = useState(null)
  const [codeCopied, setCodeCopied] = useState(false)

  const handleLogin = async (event) => {
    event.preventDefault()
    setError('')

    if (!email.trim() || !password) {
      setError('Please enter your email and password.')
      return
    }

    setLoading(true)

    try {
      const response = await fetch(LOGIN_ENDPOINT, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'application/json',
        },
        body: JSON.stringify({
          email: email.trim(),
          password,
        }),
      })

      const result = await response.json().catch(() => ({}))

      if (!response.ok) {
        throw new Error(
          result.detail || result.message ||
          'Login failed. Please check your credentials.'
        )
      }

      const accessToken =
        result.access_token ||
        result.token ||
        result.data?.access_token ||
        result.data?.token

      if (!accessToken || typeof accessToken !== 'string') {
        throw new Error(
          'Login succeeded, but the server did not return an access token.'
        )
      }

      onLogin(accessToken)
    } catch (err) {
      setError(err.message || 'Unable to connect to the server.')
    } finally {
      setLoading(false)
    }
  }

  const handleForgotPassword = async (event) => {
    event.preventDefault()
    setRecoveryError('')
    setRecoverySuccess(null)
    setCodeCopied(false)

    if (!email.trim() || !recoveryCode.trim() || !newPassword) {
      setRecoveryError('Please fill in all recovery fields.')
      return
    }

    if (newPassword.length < 8) {
      setRecoveryError('New password must contain at least 8 characters.')
      return
    }

    setRecoveryLoading(true)

    try {
      const response = await fetch(RECOVERY_ENDPOINT, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'application/json',
        },
        body: JSON.stringify({
          email: email.trim(),
          recovery_code: recoveryCode.trim(),
          new_password: newPassword,
        }),
      })

      const result = await response.json().catch(() => ({}))

      if (!response.ok) {
        throw new Error(
          result.detail || result.message || 'Password recovery failed.'
        )
      }

      if (!result.account_recovery_code) {
        throw new Error(
          'Password was reset, but the server did not return a new recovery code. Contact the administrator before leaving this screen.'
        )
      }

      setRecoverySuccess({
        message: result.message || 'Login password reset successfully.',
        recoveryCode: result.account_recovery_code,
        warning: result.warning || 'Save your new account recovery code securely.',
      })

      setPassword('')
      setRecoveryCode('')
      setNewPassword('')
    } catch (err) {
      setRecoveryError(
        err.message || 'Unable to connect to the recovery service.'
      )
    } finally {
      setRecoveryLoading(false)
    }
  }

  const copyRecoveryCode = async () => {
    if (!recoverySuccess?.recoveryCode) return

    try {
      await navigator.clipboard.writeText(recoverySuccess.recoveryCode)
      setCodeCopied(true)
    } catch {
      setCodeCopied(false)
      setRecoveryError(
        'Unable to copy automatically. Please select and copy the recovery code manually.'
      )
    }
  }

  const returnToLogin = () => {
    setShowForgotPassword(false)
    setRecoverySuccess(null)
    setRecoveryCode('')
    setNewPassword('')
    setRecoveryError('')
    setCodeCopied(false)
    setError('')
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#0b1220] px-4 py-8">
      <div className="w-full max-w-md rounded-2xl border border-slate-700 bg-[#151f32] p-8 shadow-xl">

        <div className="text-center mb-8">
          <div className="text-4xl mb-3">⚛️</div>

          <h1 className="text-2xl font-bold text-white">
            Quantum-Safe Digital Vault
          </h1>

          <p className="text-slate-400 text-sm mt-2">
            Secure access to your digital documents
          </p>
        </div>

        {/* LOGIN SCREEN */}
        {!showForgotPassword && (
          <>
            <form onSubmit={handleLogin} className="space-y-5">
              <div>
                <label className="block text-sm font-medium text-slate-300 mb-2">
                  Email Address
                </label>

                <input
                  type="email"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  placeholder="Enter your email"
                  autoComplete="username"
                  required
                  className="w-full rounded-xl border border-slate-600 bg-[#0b1220] px-4 py-3 text-white outline-none focus:border-cyan-400"
                />
              </div>

              <div>
                <div className="flex justify-between items-center mb-2">
                  <label className="block text-sm font-medium text-slate-300">
                    Password
                  </label>

                  <button
                    type="button"
                    onClick={() => {
                      setShowForgotPassword(true)
                      setError('')
                    }}
                    className="text-sm font-semibold text-cyan-400 hover:text-cyan-300"
                  >
                    Forgot Password?
                  </button>
                </div>

                <input
                  type="password"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  placeholder="Enter your password"
                  autoComplete="current-password"
                  required
                  className="w-full rounded-xl border border-slate-600 bg-[#0b1220] px-4 py-3 text-white outline-none focus:border-cyan-400"
                />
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
                {loading ? 'Signing in...' : 'Login'}
              </button>
            </form>

            <div className="mt-6 text-center">
              <p className="text-sm text-slate-400">
                Don't have an account?
              </p>

              <button
                type="button"
                onClick={onShowRegister}
                className="mt-2 font-semibold text-cyan-400 hover:text-cyan-300"
              >
                Create an account
              </button>
            </div>
          </>
        )}

        {/* FORGOT PASSWORD SCREEN */}
        {showForgotPassword && (
          <div>
            <h2 className="text-xl font-bold text-white mb-2">
              Recover Your Account
            </h2>

            <p className="text-sm text-slate-400 mb-6">
              Enter your registered email, account recovery code, and a new login password.
            </p>

            {/* SUCCESS SCREEN */}
            {recoverySuccess ? (
              <div className="space-y-5">
                <div className="rounded-xl border border-green-500/30 bg-green-500/10 p-4">
                  <div className="text-2xl mb-2">✅</div>

                  <h3 className="font-semibold text-green-400">
                    Password Reset Successful!
                  </h3>

                  <p className="text-sm text-slate-300 mt-2">
                    {recoverySuccess.message}
                  </p>
                </div>

                <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-4">
                  <h3 className="font-semibold text-amber-400 mb-2">
                    Your New Account Recovery Code
                  </h3>

                  <p className="text-xs text-slate-300 mb-3">
                    Save this code securely. Your previous account recovery code is no longer valid.
                  </p>

                  <div className="break-all rounded-lg bg-[#0b1220] p-3 text-sm text-white font-mono select-all">
                    {recoverySuccess.recoveryCode}
                  </div>

                  <button
                    type="button"
                    onClick={copyRecoveryCode}
                    className="mt-3 w-full rounded-lg border border-amber-500/40 px-4 py-2 text-sm font-semibold text-amber-300 hover:bg-amber-500/10"
                  >
                    {codeCopied ? '✓ Copied' : 'Copy Recovery Code'}
                  </button>

                  <p className="text-xs text-amber-300 mt-3">
                    {recoverySuccess.warning}
                  </p>
                </div>

                <button
                  type="button"
                  onClick={returnToLogin}
                  className="w-full rounded-xl bg-cyan-500 px-5 py-3 font-semibold text-white hover:bg-cyan-600"
                >
                  Return to Login
                </button>
              </div>
            ) : (
              <form onSubmit={handleForgotPassword} className="space-y-5">
                <div>
                  <label className="block text-sm font-medium text-slate-300 mb-2">
                    Registered Email Address
                  </label>

                  <input
                    type="email"
                    value={email}
                    onChange={(event) => setEmail(event.target.value)}
                    placeholder="Enter your registered email"
                    autoComplete="email"
                    required
                    className="w-full rounded-xl border border-slate-600 bg-[#0b1220] px-4 py-3 text-white outline-none focus:border-cyan-400"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-slate-300 mb-2">
                    Account Recovery Code
                  </label>

                  <textarea
                    value={recoveryCode}
                    onChange={(event) => setRecoveryCode(event.target.value)}
                    placeholder="Enter your account recovery code"
                    rows={3}
                    required
                    className="w-full rounded-xl border border-slate-600 bg-[#0b1220] px-4 py-3 text-white outline-none focus:border-cyan-400 resize-none"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-slate-300 mb-2">
                    New Login Password
                  </label>

                  <input
                    type="password"
                    value={newPassword}
                    onChange={(event) => setNewPassword(event.target.value)}
                    placeholder="Enter new password (minimum 8 characters)"
                    autoComplete="new-password"
                    minLength={8}
                    required
                    className="w-full rounded-xl border border-slate-600 bg-[#0b1220] px-4 py-3 text-white outline-none focus:border-cyan-400"
                  />
                </div>

                <div className="rounded-xl border border-cyan-500/20 bg-cyan-500/5 p-3">
                  <p className="text-xs text-cyan-200">
                    Important: Use your ACCOUNT recovery code, not your VAULT recovery code. Your account recovery code was provided when you configured account recovery in Security Center.
                  </p>
                </div>

                {recoveryError && (
                  <div
                    role="alert"
                    className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-400"
                  >
                    {recoveryError}
                  </div>
                )}

                <button
                  type="submit"
                  disabled={recoveryLoading}
                  className="w-full rounded-xl bg-cyan-500 px-5 py-3 font-semibold text-white transition hover:bg-cyan-600 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {recoveryLoading ? 'Recovering Account...' : 'Reset Password'}
                </button>

                <button
                  type="button"
                  onClick={returnToLogin}
                  disabled={recoveryLoading}
                  className="w-full rounded-xl border border-slate-600 px-5 py-3 font-semibold text-slate-300 hover:bg-slate-700/40"
                >
                  Back to Login
                </button>
              </form>
            )}
          </div>
        )}

        <p className="mt-8 text-center text-xs text-slate-500">
          Protected by post-quantum cryptographic technology
        </p>
      </div>
    </div>
  )
}

export default Login
