import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { Download, LayoutDashboard, Play, Search, Square, UserCheck, Users, Video, X } from 'lucide-react'
import { format } from 'date-fns'
import { parseApiDate } from '../utils/dates'
import toast from 'react-hot-toast'
import api, { API_BASE_URL } from '../api/client'
import StitchShell from '../components/StitchShell'
import LiveFeed from '../components/LiveFeed'
import AttendanceTable from '../components/AttendanceTable'
import { useT } from '../i18n'
import { useAuth } from '../AuthContext'

export default function LecturerView() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const t = useT()
  const { user } = useAuth()
  const [sessions, setSessions] = useState([])
  const [selectedSession, setSelectedSession] = useState(null)
  const [records, setRecords] = useState([])
  const [activeSessionId, setActiveSessionId] = useState(null)
  const [loading, setLoading] = useState(false)
  const [query, setQuery] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [overrideModal, setOverrideModal] = useState(null)
  const [overrideForm, setOverrideForm] = useState({ status: 'Present', reason: '' })
  const [showRecordingError, setShowRecordingError] = useState(false)

  useEffect(() => { fetchSessions() }, [])
  useEffect(() => {
    if (selectedSession) {
      fetchRecords(selectedSession.id)
      if (selectedSession.status === 'active') setActiveSessionId(selectedSession.id)
    }
  }, [selectedSession?.id])

  useEffect(() => {
    const sessionId = searchParams.get('session')
    if (sessionId && sessions.length > 0) {
      const session = sessions.find(s => s.id === sessionId)
      if (session) setSelectedSession(session)
    }
  }, [searchParams, sessions])

  const fetchSessions = async () => {
    try {
      const { data } = await api.get('/dashboard/sessions')
      setSessions(data)
      if (!selectedSession && data[0]) setSelectedSession(data[0])
    } catch (error) {
      toast.error(error.response?.data?.detail || t('errors.somethingWrong'))
    }
  }

  const fetchRecords = async (sessionId, silent = false) => {
    if (!silent) setLoading(true)
    try {
      const { data } = await api.get(`/attendance/${sessionId}`)
      setRecords(data)
    } catch (error) {
      if (!silent) toast.error(error.response?.data?.detail || t('errors.somethingWrong'))
    } finally {
      if (!silent) setLoading(false)
    }
  }

  // Poll every 5 s while recognition is running so the table updates in real time
  useEffect(() => {
    if (!activeSessionId) return
    const id = setInterval(() => fetchRecords(activeSessionId, true), 5000)
    return () => clearInterval(id)
  }, [activeSessionId])

  const filteredRecords = useMemo(() => (
    records.filter((record) => {
      const text = `${record.student_id || ''} ${record.student_name || ''} ${record.full_name || ''}`.toLowerCase()
      return (!query || text.includes(query.toLowerCase())) && (!statusFilter || record.status === statusFilter)
    })
  ), [records, query, statusFilter])

  const counts = useMemo(() => ({
    Present: records.filter((record) => record.status === 'Present').length,
    Late: records.filter((record) => record.status === 'Late').length,
    Absent: records.filter((record) => record.status === 'Absent').length,
  }), [records])

  const courseName = (session) => {
    if (!session) return t('lecturer.selectSession')
    if (session.course_title) return session.course_title
    if (session.course_code) return session.course_code
    return session.course_id || t('lecturer.unknownCourse')
  }

  const startRecognition = async () => {
    if (!selectedSession) return
    try {
      await api.post(`/recognition/start/${selectedSession.id}`)
      setActiveSessionId(selectedSession.id)
      setSelectedSession((prev) => ({ ...prev, status: 'active' }))
      toast.success('Recognition started')
    } catch (error) {
      if (error.response?.status >= 500) {
        setActiveSessionId(null)
        setSelectedSession((prev) => ({ ...prev, status: 'closed' }))
        toast.success('Session stop was sent. Refreshing the session now.')
        fetchRecords(selectedSession.id)
        fetchSessions()
      } else {
        toast.error(error.response?.data?.detail || t('errors.somethingWrong'))
      }
    }
  }

  const stopRecognition = async () => {
    if (!selectedSession) return
    try {
      const { data } = await api.post(`/recognition/stop/${selectedSession.id}`)
      setActiveSessionId(null)
      setSelectedSession((prev) => ({ ...prev, status: 'closed' }))
      toast.success(`Session stopped. ${data.absent_count} absences inferred.`)
      fetchRecords(selectedSession.id)
      fetchSessions()
    } catch (error) {
      toast.error(error.response?.data?.detail || t('errors.somethingWrong'))
    }
  }

  const handleExport = async (formatType) => {
    if (!selectedSession) return
    try {
      const response = await api.get(`/reports/session/${selectedSession.id}?format=${formatType}`, { responseType: 'blob' })
      const url = URL.createObjectURL(response.data)
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = `attendance_${selectedSession.id.slice(0, 8)}.${formatType}`
      anchor.click()
      URL.revokeObjectURL(url)
      toast.success(`${formatType.toUpperCase()} export downloaded`)
    } catch (error) {
      toast.error(error.response?.data?.detail || t('errors.somethingWrong'))
    }
  }

  const openOverrideModal = (record) => {
    setShowRecordingError(false)
    setOverrideModal(record)
    setOverrideForm({ status: record.status, reason: '' })
  }

  const closeOverrideModal = () => {
    setOverrideModal(null)
  }

  const submitOverride = async () => {
    if (!overrideForm.reason.trim()) return
    try {
      await api.patch(`/attendance/${overrideModal.id}`, overrideForm)
      toast.success('Attendance override applied')
      closeOverrideModal()
      fetchRecords(selectedSession.id)
    } catch (error) {
      toast.error(error.response?.data?.detail || t('errors.somethingWrong'))
    }
  }

  const active = activeSessionId === selectedSession?.id
  const view = searchParams.get('tab') === 'attendance' ? 'attendance' : 'live'
  const sessionQuery = selectedSession ? `session=${encodeURIComponent(selectedSession.id)}` : ''

  const handleShellNav = (id) => {
    if (id === 'enrol') return navigate('/enrol')
    if (id === 'attendance') {
      const query = selectedSession ? `?tab=attendance&${sessionQuery}` : '?tab=attendance'
      return navigate(`/lecturer${query}`)
    }
    if (id === 'live') {
      const query = selectedSession ? `?${sessionQuery}` : ''
      return navigate(`/lecturer${query}`)
    }
  }

  const attendanceRegister = (
    <section className="card overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border p-5">
        <div>
          <h2 className="text-xl font-bold tracking-tight">{t('lecturer.attendanceRegister')}</h2>
          <p className="text-sm text-text-secondary">{filteredRecords.length} {t('lecturer.studentsShown').replace('{n}', '')}</p>
        </div>
        <div className="flex gap-2">
          <button onClick={() => handleExport('csv')} className="btn-secondary"><Download className="h-4 w-4" /> CSV</button>
          <button onClick={() => handleExport('pdf')} className="btn-secondary"><Download className="h-4 w-4" /> PDF</button>
          {selectedSession && (
            <a
              href={`${API_BASE_URL}/reports/recordings/${selectedSession.id}?token=${localStorage.getItem('access_token')}`}
              download
              className="btn-secondary flex items-center gap-2"
              title={t('lecturer.recording')}
            >
              <Video className="h-4 w-4" /> {t('lecturer.recording')}
            </a>
          )}
        </div>
      </div>

      <div className="flex flex-wrap gap-3 border-b border-border p-4">
        <div className="relative min-w-64 flex-1">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-text-secondary" />
          <input value={query} onChange={(e) => setQuery(e.target.value)} className="input w-full pl-10" placeholder={t('lecturer.searchStudent')} />
        </div>
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="input">
          <option value="">{t('lecturer.allStatuses')}</option>
          <option>Present</option>
          <option>Late</option>
          <option>Absent</option>
        </select>
      </div>

      <div className="p-4">
        {loading ? <div className="skeleton h-80" /> : (
          <AttendanceTable records={filteredRecords} canOverride onOverride={openOverrideModal} />
        )}
      </div>

      <div className="grid grid-cols-3 gap-3 border-t border-border bg-slate-50 p-4">
        {[
          [t('attendance.present'), counts.Present, 'text-success', UserCheck],
          [t('attendance.late'), counts.Late, 'text-warning', Users],
          [t('attendance.absent'), counts.Absent, 'text-danger', X],
        ].map(([label, value, color, Icon]) => (
          <div key={label} className="rounded-control bg-white p-3 text-center shadow-card">
            <Icon className={`mx-auto mb-1 h-4 w-4 ${color}`} />
            <p className="text-2xl font-bold">{value}</p>
            <p className="text-xs font-semibold text-text-secondary">{label}</p>
          </div>
        ))}
      </div>
    </section>
  )

  return (
    <StitchShell
      title={view === 'attendance' ? t('attendance.title') : t('nav.liveSession')}
      active={view}
      mode="lecturer"
      onNav={handleShellNav}
      onBack={() => navigate(-1)}
      actions={
        user?.role === 'admin' ? (
          <button
            onClick={() => navigate('/admin')}
            className="flex items-center gap-2 rounded-full border border-border bg-white px-3 py-1.5 text-xs font-bold text-text-secondary transition hover:border-primary hover:text-primary"
          >
            <LayoutDashboard className="h-3.5 w-3.5" />
            Admin Panel
          </button>
        ) : null
      }
    >
      <div className={view === 'attendance' ? 'space-y-6' : 'grid grid-cols-1 gap-6 xl:grid-cols-[40fr_60fr]'}>
        {view === 'attendance' && attendanceRegister}

        <section className={view === 'attendance' ? 'grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(18rem,24rem)]' : 'space-y-4'}>
          <div className="card p-5">
            <div className="mb-4 flex items-start justify-between gap-4">
              <div>
                <p className="text-xs font-bold uppercase tracking-wide text-text-secondary">{t('common.sessionInfo')}</p>
                <h2 className="mt-1 text-xl font-bold tracking-tight">{courseName(selectedSession)}</h2>
                {selectedSession && (
                  <p className="mt-1 text-sm text-text-secondary">
                    {format(new Date(selectedSession.scheduled_start), 'PPP · HH:mm')} · Grace: {selectedSession.grace_period_minutes} min
                  </p>
                )}
              </div>
              <span className="rounded-full bg-violet-50 px-3 py-1 text-xs font-bold text-accent">{t('attendance.countdown')} {selectedSession?.grace_period_minutes || 0}:00</span>
            </div>
            <button
              onClick={active ? stopRecognition : startRecognition}
              disabled={!selectedSession}
              className={`w-full rounded-control px-5 py-4 text-base font-bold text-white transition active:scale-[0.98] disabled:opacity-60 ${
                active ? 'animate-pulse bg-danger' : 'bg-success'
              }`}
            >
              <span className="inline-flex items-center justify-center gap-2">
                {active ? <Square className="h-5 w-5" /> : <Play className="h-5 w-5" />}
                {active ? t('attendance.stopRecognition') : t('attendance.startRecognition')}
              </span>
            </button>
          </div>

          <div className="card p-4">
            <LiveFeed sessionId={selectedSession?.id} enabled={active} />
          </div>

          <div className="card overflow-hidden">
            <div className="border-b border-border px-4 py-3">
              <p className="text-sm font-bold">{t('common.sessionList')}</p>
            </div>
            <div className="max-h-72 overflow-auto">
              {sessions.map((session) => (
                <button
                  key={session.id}
                  onClick={() => setSelectedSession(session)}
                  className={`flex w-full items-center justify-between border-b border-border px-4 py-3 text-left transition hover:bg-slate-50 ${
                    selectedSession?.id === session.id ? 'bg-violet-50' : ''
                  }`}
                >
                  <div>
                    <p className="text-sm font-bold">{courseName(session)}</p>
                    <p className="text-xs text-text-secondary">{format(parseApiDate(session.scheduled_start), 'MMM d, HH:mm')}</p>
                  </div>
                  <span className="text-xs font-bold capitalize text-text-secondary">{session.status}</span>
                </button>
              ))}
            </div>
          </div>
        </section>

        {view === 'live' && attendanceRegister}
      </div>

      {overrideModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-xl max-h-[90vh] overflow-y-auto rounded-card bg-white shadow-xl">
            {/* Header */}
            <div className="sticky top-0 z-10 flex items-start justify-between border-b border-border bg-white px-6 py-5">
              <div>
                <h3 className="text-xl font-bold tracking-tight">{overrideModal.student_name || overrideModal.full_name || 'Student'}</h3>
                <p className="mt-0.5 text-sm text-text-secondary">
                  {t('lecturer.currentStatus')} <span className="font-bold capitalize">{overrideModal.status}</span>
                  {overrideModal.first_recognised_at && (
                    <> · {t('lecturer.recognisedAt')} {format(parseApiDate(overrideModal.first_recognised_at), 'HH:mm:ss')}</>
                  )}
                </p>
              </div>
              <button onClick={closeOverrideModal} className="rounded-control p-1.5 text-text-secondary hover:bg-slate-100">
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="px-6 py-5 space-y-5">
              {/* Session recording */}
              {selectedSession && (() => {
                const token = localStorage.getItem('access_token')
                const streamUrl = `${API_BASE_URL}/reports/recordings/${selectedSession.id}/stream?token=${token}`
                const downloadUrl = `${API_BASE_URL}/reports/recordings/${selectedSession.id}?token=${token}`
                return (
                  <div className="overflow-hidden rounded-control border border-border">
                    <div className="flex items-center justify-between border-b border-border bg-slate-50 px-4 py-3">
                      <div className="flex items-center gap-2">
                        <Video className="h-4 w-4 text-text-secondary" />
                        <p className="text-sm font-semibold">{t('lecturer.sessionRecording')}</p>
                        <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[11px] font-bold text-amber-700">{t('lecturer.reviewBeforeOverriding')}</span>
                      </div>
                      <a href={downloadUrl} download className="btn-secondary flex items-center gap-1.5 py-1 px-2.5 text-xs">
                        <Download className="h-3 w-3" /> {t('common.download')}
                      </a>
                    </div>

                    {showRecordingError ? (
                      <div className="flex flex-col items-center gap-3 bg-slate-50 px-4 py-6 text-center">
                        <p className="text-sm text-text-secondary">
                          {t('lecturer.recordingCouldNotLoad')}
                        </p>
                        <a href={downloadUrl} download className="btn-secondary flex items-center gap-2 text-sm">
                          <Download className="h-4 w-4" /> {t('lecturer.downloadToView')}
                        </a>
                      </div>
                    ) : (
                      <video
                        key={selectedSession.id}
                        src={streamUrl}
                        controls
                        preload="metadata"
                        className="w-full bg-black"
                        style={{ maxHeight: '280px' }}
                        onError={() => setShowRecordingError(true)}
                      />
                    )}
                  </div>
                )
              })()}

              {/* New status selector */}
              <div>
                <p className="mb-2 text-sm font-semibold">{t('lecturer.overrideStatusTo')}</p>
                <div className="grid grid-cols-3 gap-2">
                  {['Present', 'Late', 'Absent'].map((status) => (
                    <button
                      key={status}
                      onClick={() => setOverrideForm((prev) => ({ ...prev, status }))}
                      className={`rounded-control border px-4 py-3 text-sm font-bold transition active:scale-[0.98] ${
                        overrideForm.status === status
                          ? 'border-accent bg-violet-50 text-accent'
                          : 'border-border bg-white text-text-secondary hover:bg-slate-50'
                      }`}
                    >
                      {status}
                    </button>
                  ))}
                </div>
              </div>

              {/* Reason */}
              <label className="block">
                <span className="mb-1.5 block text-sm font-semibold">{t('lecturer.reasonRequired')} <span className="text-danger">*</span></span>
                <textarea
                  value={overrideForm.reason}
                  onChange={(e) => setOverrideForm((prev) => ({ ...prev, reason: e.target.value }))}
                  rows={3}
                  className="input w-full resize-none"
                  placeholder={t('lecturer.reasonPlaceholder')}
                />
              </label>

              <div className="flex justify-end gap-2">
                <button onClick={closeOverrideModal} className="btn-secondary">{t('common.cancel')}</button>
                <button
                  onClick={submitOverride}
                  disabled={!overrideForm.reason.trim()}
                  className="btn-primary disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {t('lecturer.applyOverride')}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </StitchShell>
  )
}
