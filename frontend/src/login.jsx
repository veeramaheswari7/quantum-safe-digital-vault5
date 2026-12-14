
import { useState } from 'react'

function Login({ onLogin, onShowRegister }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (event) => {
    event.preventDefault()
    setError('')
    setLoading(true)

    try {
      const response = await fetch('http://127.0.0.1:8000/api/auth/login', {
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
            Sign in to your secure digital space
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-5">
          <div>
            <label className="block text-sm mb-2">Email Address</label>
            <input
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              required
              className="w-full rounded-xl bg-slate-800 border border-slate-600 px-4 py-3 outline-none focus:border-cyan-400"
              placeholder="Enter your email"
            />
          </div>

          <div>
            <label className="block text-sm mb-2">Password</label>
            <input
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
              className="w-full rounded-xl bg-slate-800 border border-slate-600 px-4 py-3 outline-none focus:border-cyan-400"
              placeholder="Enter your password"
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
            {loading ? 'Signing in...' : 'Sign In'}
          </button>
        </form>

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
      </div>
    </div>
  )
}

export default Login
