import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Camera, Eye, EyeOff } from 'lucide-react'
import toast from 'react-hot-toast'
import { useAuth } from '../AuthContext'
import api from '../api/client'
import { useT } from '../i18n'

export default function Login() {
  const { login, studentLogin } = useAuth()
  const navigate = useNavigate()
  const t = useT()

  const [identifier, setIdentifier] = useState('')
  const [secret, setSecret] = useState('')
  const [showSecret, setShowSecret] = useState(false)
  const [loading, setLoading] = useState(false)

  // After a successful staff login, go to the live feed of any running session,
  // falling back to the role's default dashboard if nothing is active.
  const navigateStaff = async (role) => {
    try {
      const { data } = await api.get('/dashboard/sessions?status=active')
      const active = Array.isArray(data) ? data[0] : null
      if (active) {
        navigate(`/lecturer?session=${active.id}`)
        return
      }
    } catch { /* ignore — fall through to default */ }
    navigate(role === 'admin' ? '/admin' : '/lecturer')
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setLoading(true)
    try {
      // Try staff login first (admin / lecturer)
      const user = await login(identifier.trim(), secret)
      toast.success(`Welcome, ${user.full_name || user.username}`)
      await navigateStaff(user.role?.toLowerCase())
    } catch (staffErr) {
      // Staff login rejected — try student login (matricule + full name)
      if (staffErr.response?.status === 401 || staffErr.response?.status === 422) {
        try {
          const user = await studentLogin(identifier.trim(), secret.trim())
          toast.success(`Welcome, ${user.full_name}`)
          navigate('/student')
        } catch {
          toast.error(t('login.loginFailed'))
        }
      } else {
        toast.error(staffErr.response?.data?.detail || t('login.loginFailed'))
      }
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-sidebar via-primary to-accent p-4">
      <div className="w-full max-w-md rounded-card border border-white/20 bg-white p-8 shadow-card">
        {/* Logo */}
        <div className="mb-8 flex flex-col items-center text-center">
          <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-card bg-primary text-white shadow-card">
            <Camera className="h-9 w-9" />
          </div>
          <h1 className="text-3xl font-bold tracking-tight text-text-primary">AFRAS</h1>
          <p className="mt-2 text-sm font-medium text-text-secondary">{t('login.tagline')}</p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <label className="block">
            <span className="mb-1.5 block text-sm font-semibold text-text-primary">
              {t('login.usernameOrMatricule')}
            </span>
            <input
              type="text"
              value={identifier}
              onChange={(e) => setIdentifier(e.target.value)}
              required
              autoComplete="username"
              className="input w-full"
              placeholder={t('login.usernameOrMatriculePlaceholder')}
            />
          </label>

          <label className="block">
            <span className="mb-1.5 block text-sm font-semibold text-text-primary">
              {t('login.passwordOrName')}
            </span>
            <div className="relative">
              <input
                type={showSecret ? 'text' : 'password'}
                value={secret}
                onChange={(e) => setSecret(e.target.value)}
                required
                autoComplete="current-password"
                className="input w-full pr-11"
                placeholder={t('login.passwordOrNamePlaceholder')}
              />
              <button
                type="button"
                onClick={() => setShowSecret((v) => !v)}
                className="absolute right-3 top-1/2 -translate-y-1/2 rounded p-1 text-text-secondary hover:bg-slate-100 hover:text-text-primary"
                aria-label={showSecret ? t('login.hidePassword') : t('login.showPassword')}
              >
                {showSecret ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </label>

          <button type="submit" disabled={loading} className="btn-primary w-full">
            {loading ? t('common.signingIn') : t('common.signIn')}
          </button>
        </form>

        <p className="mt-6 text-center text-xs font-medium text-text-secondary">{t('login.secureLogin')}</p>
      </div>
    </div>
  )
}
