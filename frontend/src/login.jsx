
import { useState } from 'react'

const API_URL = 'http://127.0.0.1:8000'

function Login({ onLogin, onShowRegister }) {
  const [view, setView] = useState('login')

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')

  const [recoveryCode, setRecoveryCode] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')

  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [rotatedCode, setRotatedCode] = useState('')
  const [loading, setLoading] = useState(false)

  const resetMessages = () => {
    setError('')
    setMessage('')
  }

  const handleLogin = async (event) => {
    event.preventDefault()
    resetMessages()
    setLoading(true)

    try {
      const response = await fetch(`${API_URL}/api/auth/login`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ email, password }),
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Login failed')
      }

      if (!data.access_token) {
        throw new Error('Access token was not returned by the server')
      }

      onLogin(data.access_token)
    } catch (err) {
      setError(err.message || 'Unable to connect to the server')
    } finally {
      setLoading(false)
    }
  }

  const handleRecovery = async (event) => {
    event.preventDefault()
    resetMessages()

    if (newPassword !== confirmPassword) {
      setError('New password and confirm password do not match.')
      return
    }

    if (newPassword.length < 8) {
      setError('New password must contain at least 8 characters.')
      return
    }

    setLoading(true)

    try {
      const response = await fetch(`${API_URL}/api/auth/recover-login`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          email,
          recovery_code: recoveryCode.trim(),
          new_password: newPassword,
        }),
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Account recovery failed')
      }

      setRotatedCode(data.account_recovery_code || '')
      setMessage(data.message || 'Password reset successfully.')

      setPassword('')
      setRecoveryCode('')
      setNewPassword('')
      setConfirmPassword('')
    } catch (err) {
      setError(err.message || 'Unable to connect to the server')
    } finally {
      setLoading(false)
    }
  }

  const showLogin = () => {
    setView('login')
    resetMessages()
    setRotatedCode('')
    setRecoveryCode('')
    setNewPassword('')
    setConfirmPassword('')
  }

  return (
    <div className="min-h-screen bg-[#0b1120] text-white flex items-center justify-center p-5">
      <div className="w-full max-w-md bg-[#151f32] border border-slate-700 rounded-2xl p-8">

        <div className="text-center mb-8">
          <div className="w-14 h-14 mx-auto rounded-xl bg-cyan-500 flex items-center justify-center text-3xl">
            ◈
          </div>

          <h1 className="text-2xl font-bold mt-4">
            Quantum Vault
          </h1>

          <p className="text-slate-400 text-sm mt-2">
            {view === 'login'
              ? 'Sign in to your secure digital space'
              : 'Recover access to your account'}
          </p>
        </div>

        {view === 'login' ? (
          <form onSubmit={handleLogin} className="space-y-5">

            <div>
              <label className="block text-sm mb-2">
                Email Address
              </label>

              <input
                type="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                required
                autoComplete="email"
                className="w-full rounded-xl bg-slate-800 border border-slate-600 px-4 py-3 outline-none focus:border-cyan-400"
                placeholder="Enter your email"
              />
            </div>

            <div>
              <label className="block text-sm mb-2">
                Password
              </label>

              <input
                type="password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                required
                autoComplete="current-password"
                className="w-full rounded-xl bg-slate-800 border border-slate-600 px-4 py-3 outline-none focus:border-cyan-400"
                placeholder="Enter your password"
              />
            </div>

            {error && (
              <p className="text-sm text-red-400">{error}</p>
            )}

            <div className="text-right">
              <button
                type="button"
                onClick={() => {
                  setView('recovery')
                  resetMessages()
                }}
                className="text-sm text-cyan-400 hover:underline"
              >
                Forgot Password?
              </button>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-xl bg-cyan-500 hover:bg-cyan-600 disabled:opacity-50 py-3 font-semibold"
            >
              {loading ? 'Signing in...' : 'Sign In'}
            </button>
          </form>
        ) : (
          <div className="space-y-5">

            {!rotatedCode ? (
              <>
                <div className="rounded-xl bg-cyan-500/10 border border-cyan-500/30 p-4">
                  <p className="text-sm text-cyan-300">
                    Enter your registered email, account recovery code,
                    and a new password to restore access.
                  </p>
                </div>

                <form onSubmit={handleRecovery} className="space-y-4">

                  <div>
                    <label className="block text-sm mb-2">
                      Email Address
                    </label>

                    <input
                      type="email"
                      value={email}
                      onChange={(event) => setEmail(event.target.value)}
                      required
                      autoComplete="email"
                      className="w-full rounded-xl bg-slate-800 border border-slate-600 px-4 py-3 outline-none focus:border-cyan-400"
                      placeholder="Enter registered email"
                    />
                  </div>

                  <div>
                    <label className="block text-sm mb-2">
                      Account Recovery Code
                    </label>

                    <input
                      type="password"
                      value={recoveryCode}
                      onChange={(event) => setRecoveryCode(event.target.value)}
                      required
                      autoComplete="off"
                      className="w-full rounded-xl bg-slate-800 border border-slate-600 px-4 py-3 outline-none focus:border-cyan-400"
                      placeholder="Enter account recovery code"
                    />
                  </div>

                  <div>
                    <label className="block text-sm mb-2">
                      New Password
                    </label>

                    <input
                      type="password"
                      value={newPassword}
                      onChange={(event) => setNewPassword(event.target.value)}
                      required
                      minLength={8}
                      maxLength={256}
                      autoComplete="new-password"
                      className="w-full rounded-xl bg-slate-800 border border-slate-600 px-4 py-3 outline-none focus:border-cyan-400"
                      placeholder="Enter new password"
                    />
                  </div>

                  <div>
                    <label className="block text-sm mb-2">
                      Confirm New Password
                    </label>

                    <input
                      type="password"
                      value={confirmPassword}
                      onChange={(event) => setConfirmPassword(event.target.value)}
                      required
                      minLength={8}
                      maxLength={256}
                      autoComplete="new-password"
                      className="w-full rounded-xl bg-slate-800 border border-slate-600 px-4 py-3 outline-none focus:border-cyan-400"
                      placeholder="Confirm new password"
                    />
                  </div>

                  {error && (
                    <p className="text-sm text-red-400">{error}</p>
                  )}

                  <button
                    type="submit"
                    disabled={loading}
                    className="w-full rounded-xl bg-cyan-500 hover:bg-cyan-600 disabled:opacity-50 py-3 font-semibold"
                  >
                    {loading ? 'Recovering Account...' : 'Reset Password'}
                  </button>
                </form>
              </>
            ) : (
              <div className="space-y-5">

                <div className="rounded-xl bg-emerald-500/10 border border-emerald-500/30 p-4">
                  <p className="font-semibold text-emerald-400">
                    Password Reset Successful!
                  </p>

                  <p className="text-sm text-slate-300 mt-2">
                    {message}
                  </p>
                </div>

                <div className="rounded-xl border border-amber-500/40 bg-amber-500/10 p-4">
                  <p className="text-sm font-semibold text-amber-400 mb-2">
                    Your New Account Recovery Code
                  </p>

                  <p className="text-xs text-slate-300 mb-3">
                    Your previous account recovery code is no longer valid.
                    Save this new code securely.
                  </p>

                  <div className="break-all rounded-lg bg-slate-950 p-3 text-sm text-white select-all">
                    {rotatedCode}
                  </div>

                  <button
                    type="button"
                    onClick={() => {
                      navigator.clipboard.writeText(rotatedCode)
                      setMessage('Recovery code copied. Store it securely.')
                    }}
                    className="mt-3 text-sm text-cyan-400 hover:underline"
                  >
                    Copy Recovery Code
                  </button>
                </div>

                <button
                  type="button"
                  onClick={showLogin}
                  className="w-full rounded-xl bg-cyan-500 hover:bg-cyan-600 py-3 font-semibold"
                >
                  Return to Login
                </button>
              </div>
            )}
          </div>
        )}

        {error && view === 'recovery' && rotatedCode && (
          <p className="text-sm text-red-400 mt-3">{error}</p>
        )}

        {view === 'login' ? (
          <p className="text-center text-sm text-slate-400 mt-6">
            Don't have an account?{' '}
            <button
              type="button"
              onClick={onShowRegister}
              className="text-cyan-400 hover:underline"
            >
              Register
            </button>
          </p>
        ) : (
          !rotatedCode && (
            <button
              type="button"
              onClick={showLogin}
              className="block mx-auto mt-6 text-sm text-slate-400 hover:text-cyan-400"
            >
              ← Back to Login
            </button>
          )
        )}
      </div>
    </div>
  )
}

export default Login
