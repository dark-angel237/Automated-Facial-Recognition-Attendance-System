import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Activity,
  ArrowLeft,
  Bell,
  BookOpen,
  Calendar,
  Camera,
  ClipboardList,
  GraduationCap,
  HelpCircle,
  LayoutDashboard,
  LogOut,
  Menu,
  ScrollText,
  Settings,
  ShieldCheck,
  UserPlus,
  Users,
  Video,
  X,
} from 'lucide-react'
import { useAuth } from '../AuthContext'
import { useLanguage, useT } from '../i18n'

export default function StitchShell({
  title,
  active = 'overview',
  mode = 'admin',
  children,
  actions,
  onNav,
  courseNav,
  onBack,
}) {
  const navigate = useNavigate()
  const { user, logout } = useAuth()
  const { lang, setLang } = useLanguage()
  const t = useT()
  const [mobileNavOpen, setMobileNavOpen] = useState(false)

  const adminNav = [
    { id: 'overview',    label: t('nav.overview'),     icon: LayoutDashboard },
    { id: 'students',   label: t('nav.students'),      icon: Users },
    { id: 'courses',    label: t('nav.courses'),       icon: BookOpen },
    { id: 'sessions',   label: t('nav.sessions'),      icon: Activity },
    { id: 'timetable',  label: t('nav.timetable'),     icon: Calendar },
    { id: 'recordings', label: t('nav.recordings'),    icon: Video },
    { id: 'audit',      label: t('nav.auditLog'),      icon: ScrollText },
    { id: 'config',     label: t('nav.systemConfig'),  icon: Settings },
  ]

  const lecturerNav = [
    { id: 'live',       label: t('nav.liveSession'),   icon: Activity },
    { id: 'attendance', label: t('nav.attendance'),    icon: ClipboardList },
    { id: 'enrol',      label: t('nav.enrolment'),     icon: UserPlus },
  ]

  const studentNav = [
    { id: 'courses',    label: t('nav.courses'),       icon: GraduationCap },
    { id: 'attendance', label: t('nav.attendance'),    icon: ClipboardList },
  ]

  const nav = mode === 'student' ? studentNav : mode === 'lecturer' ? lecturerNav : adminNav

  const handleNav = (id) => {
    setMobileNavOpen(false)
    if (onNav) return onNav(id)
    if (mode === 'student') return navigate('/student')
    if (id === 'enrol') return navigate('/enrol')
    if (id === 'attendance') return navigate('/lecturer?tab=attendance')
    if (mode === 'admin' && id === 'students') return navigate('/enrol')
    if (mode === 'admin') return
    if (mode === 'lecturer') return navigate('/lecturer')
    return navigate('/student')
  }

  const LanguageSwitcher = (
    <button
      onClick={() => setLang(lang === 'en' ? 'fr' : 'en')}
      className="rounded-full px-3 py-1.5 text-xs font-bold border border-border text-text-secondary hover:bg-slate-100 transition"
    >
      {lang === 'en' ? 'FR' : 'EN'}
    </button>
  )

  const SidebarContent = () => (
    <>
      <nav className="flex-1 space-y-1 px-3 py-4">
        {nav.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            onClick={() => handleNav(id)}
            className={`group flex w-full items-center gap-3 rounded-control border-l-4 px-3 py-3 text-sm font-semibold transition active:scale-[0.99] ${
              active === id
                ? 'border-accent bg-sidebar-active text-white'
                : 'border-transparent text-sidebar-text hover:bg-white/5 hover:text-white'
            }`}
          >
            <Icon className="h-4 w-4" />
            {label}
          </button>
        ))}
      </nav>

      {courseNav}

      <div className="border-t border-white/10 p-4">
        <div className="mb-3 rounded-card bg-white/5 p-3">
          <p className="truncate text-sm font-semibold text-white">{user?.full_name || user?.username || 'AFRAS User'}</p>
          <p className="text-xs capitalize text-slate-400">{user?.role || mode}</p>
        </div>
        <button
          onClick={logout}
          className="flex w-full items-center gap-3 rounded-control px-3 py-2.5 text-sm font-semibold text-red-400 transition hover:bg-red-500/20 hover:text-red-300 active:scale-[0.98]"
        >
          <LogOut className="h-4 w-4" /> {t('common.signOut')}
        </button>
      </div>
    </>
  )

  return (
    <div className="min-h-screen bg-background text-text-primary">
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-72 flex-col bg-sidebar text-sidebar-text lg:flex">
        <div className="flex h-20 items-center gap-3 px-6">
          <div className="flex h-11 w-11 items-center justify-center rounded-card bg-primary text-white shadow-card">
            <Camera className="h-6 w-6" />
          </div>
          <div>
            <p className="text-xl font-bold tracking-tight text-white">AFRAS</p>
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-slate-500">{t('common.universityPortal')}</p>
          </div>
        </div>

        <SidebarContent />
      </aside>

      {mobileNavOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <button
            type="button"
            aria-label="Close navigation"
            className="absolute inset-0 bg-slate-950/50"
            onClick={() => setMobileNavOpen(false)}
          />
          <aside className="relative flex h-full w-72 max-w-[85vw] flex-col bg-sidebar text-sidebar-text shadow-2xl">
            <div className="flex h-20 items-center justify-between gap-3 px-6">
              <div className="flex items-center gap-3">
                <div className="flex h-11 w-11 items-center justify-center rounded-card bg-primary text-white shadow-card">
                  <Camera className="h-6 w-6" />
                </div>
                <div>
                  <p className="text-xl font-bold tracking-tight text-white">AFRAS</p>
                  <p className="text-xs font-semibold uppercase tracking-[0.2em] text-slate-500">{t('common.universityPortal')}</p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setMobileNavOpen(false)}
                className="rounded-control p-2 text-sidebar-text transition hover:bg-white/5 hover:text-white"
                aria-label="Close navigation"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <nav className="flex-1 space-y-1 px-3 py-4">
              {nav.map(({ id, label, icon: Icon }) => (
                <button
                  key={id}
                  onClick={() => handleNav(id)}
                  className={`group flex w-full items-center gap-3 rounded-control border-l-4 px-3 py-3 text-sm font-semibold transition active:scale-[0.99] ${
                    active === id
                      ? 'border-accent bg-sidebar-active text-white'
                      : 'border-transparent text-sidebar-text hover:bg-white/5 hover:text-white'
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  {label}
                </button>
              ))}
            </nav>

            {courseNav && <div onClick={() => setMobileNavOpen(false)}>{courseNav}</div>}

            <div className="border-t border-white/10 p-4">
              <div className="mb-3 rounded-card bg-white/5 p-3">
                <p className="truncate text-sm font-semibold text-white">{user?.full_name || user?.username || 'AFRAS User'}</p>
                <p className="text-xs capitalize text-slate-400">{user?.role || mode}</p>
              </div>
              <button
                onClick={logout}
                className="flex w-full items-center gap-3 rounded-control px-3 py-2.5 text-sm font-semibold text-red-400 transition hover:bg-red-500/20 hover:text-red-300 active:scale-[0.98]"
              >
                <LogOut className="h-4 w-4" /> {t('common.signOut')}
              </button>
            </div>
          </aside>
        </div>
      )}

      <div className="lg:pl-72">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-border bg-white/95 px-4 backdrop-blur lg:px-8">
          <div className="flex items-center gap-3">
            {onBack && (
              <button onClick={onBack} className="rounded-control p-2 text-text-secondary hover:bg-slate-100">
                <ArrowLeft className="h-5 w-5" />
              </button>
            )}
            <button
              type="button"
              onClick={() => setMobileNavOpen(true)}
              className="rounded-control p-2 text-text-secondary hover:bg-slate-100 lg:hidden"
              aria-label="Open navigation"
              aria-expanded={mobileNavOpen}
            >
              <Menu className="h-5 w-5" />
            </button>
            <div>
              <h1 className="text-xl font-bold tracking-tight text-text-primary">{title}</h1>
              <p className="hidden text-xs text-text-secondary sm:block">{t('common.automatedFacial')}</p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            {actions}
            {LanguageSwitcher}
            <button className="rounded-full p-2 text-text-secondary transition hover:bg-slate-100 hover:text-text-primary">
              <Bell className="h-5 w-5" />
            </button>
            <button className="rounded-full p-2 text-text-secondary transition hover:bg-slate-100 hover:text-text-primary">
              <HelpCircle className="h-5 w-5" />
            </button>
            <div className="flex h-9 w-9 items-center justify-center rounded-full bg-primary text-sm font-bold text-white">
              {(user?.full_name || user?.username || 'A').slice(0, 1)}
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1440px] p-4 lg:p-8">
          {children}
        </main>
      </div>
    </div>
  )
}

export function EmptyState({ icon: Icon = ShieldCheck, title, message }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-card border border-dashed border-border bg-white px-6 py-12 text-center">
      <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-card bg-violet-50 text-accent">
        <Icon className="h-6 w-6" />
      </div>
      <p className="font-semibold text-text-primary">{title}</p>
      <p className="mt-1 max-w-sm text-sm text-text-secondary">{message}</p>
    </div>
  )
}
