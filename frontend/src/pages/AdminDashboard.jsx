import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { format } from 'date-fns'
import { API_BASE_URL } from '../api/client'
import { parseApiDate } from '../utils/dates'
import {
  Activity,
  BarChart3,
  BookOpen,
  Calendar,
  Download,
  Edit3,
  FileWarning,
  Plus,
  Play,
  Radio,
  Settings,
  ShieldCheck,
  Square,
  Trash2,
  Upload,
  Users,
  Video,
} from 'lucide-react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import toast from 'react-hot-toast'
import api from '../api/client'
import { useAuth } from '../AuthContext'
import StitchShell, { EmptyState } from '../components/StitchShell'
import CourseAnalytics from '../components/CourseAnalytics'
import { useT } from '../i18n'

const statusBadge = {
  pending: 'bg-slate-100 text-slate-700 border-slate-200',
  active: 'bg-emerald-50 text-success border-emerald-200',
  closed: 'bg-slate-100 text-text-secondary border-border',
}

function StatusBadge({ status }) {
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-bold capitalize ${statusBadge[status] || statusBadge.pending}`}>
      {status === 'active' && <span className="h-2 w-2 animate-pulse rounded-full bg-success" />}
      {status}
    </span>
  )
}

export default function AdminDashboard() {
  const navigate = useNavigate()
  const { user } = useAuth()
  const t = useT()
  const [tab, setTab] = useState('overview')
  const [stats, setStats] = useState(null)
  const [students, setStudents] = useState([])
  const [courses, setCourses] = useState([])
  const [sessions, setSessions] = useState([])
  const [auditEntries, setAuditEntries] = useState([])
  const [auditFilters, setAuditFilters] = useState({ action: '', from_date: '', to_date: '' })
  const [config, setConfig] = useState([])
  const [dirtyConfig, setDirtyConfig] = useState({})
  const [recordings, setRecordings] = useState([])
  const [recordingErrors, setRecordingErrors] = useState({})
  const [cameras, setCameras] = useState([])
  const [cameraScanLoading, setCameraScanLoading] = useState(false)
  const [loading, setLoading] = useState(false)
  const [panel, setPanel] = useState(null)
  const [editing, setEditing] = useState(null)
  const [lecturers, setLecturers] = useState([])
  const [newCourse, setNewCourse] = useState({ code: '', title: '', department: '', lecturer_id: '' })
  const [newSession, setNewSession] = useState({ course_id: '', lecturer_id: '', scheduled_start: '', grace_period_minutes: 10 })
  const [activeSessions, setActiveSessions] = useState([])
  const [trendData, setTrendData] = useState([])
  const [timetableSlots, setTimetableSlots] = useState([])
  const [csvFile, setCsvFile] = useState(null)
  const [uploadResult, setUploadResult] = useState(null)
  const [uploading, setUploading] = useState(false)
  const [showStudentImport, setShowStudentImport] = useState(false)
  const [studentCsvFile, setStudentCsvFile] = useState(null)
  const [studentUploadResult, setStudentUploadResult] = useState(null)
  const [studentUploading, setStudentUploading] = useState(false)
  const [analyticsCourseId, setAnalyticsCourseId] = useState('')
  const [analyticsData, setAnalyticsData] = useState(null)
  const [analyticsLoading, setAnalyticsLoading] = useState(false)

  const TABS = [
    { id: 'overview',    label: t('nav.overview') },
    { id: 'students',   label: t('nav.students') },
    { id: 'courses',    label: t('nav.courses') },
    { id: 'sessions',   label: t('nav.sessions') },
    { id: 'timetable',  label: t('nav.timetable') },
    { id: 'recordings', label: t('nav.recordings') },
    { id: 'audit',      label: t('nav.auditLog') },
    { id: 'config',     label: t('nav.systemConfig') },
    { id: 'analytics',  label: t('nav.analytics') },
  ]

  useEffect(() => { fetchTab() }, [tab, auditFilters])

  // Fetch analytics data whenever the selected course changes (or tab is first opened with a course)
  useEffect(() => {
    if (tab !== 'analytics' || !analyticsCourseId) return
    const run = async () => {
      setAnalyticsLoading(true)
      try {
        const { data } = await api.get(`/reports/course/${analyticsCourseId}/analytics`)
        setAnalyticsData(data)
      } catch (error) {
        toast.error(error.response?.data?.detail || t('errors.somethingWrong'))
        setAnalyticsData(null)
      } finally {
        setAnalyticsLoading(false)
      }
    }
    run()
  }, [analyticsCourseId, tab])

  // Keep active-session banner up-to-date independent of which tab is open
  useEffect(() => {
    const fetchActive = async () => {
      try {
        const { data } = await api.get('/dashboard/sessions?status=active')
        setActiveSessions(Array.isArray(data) ? data : [])
      } catch { /* silent */ }
    }
    fetchActive()
    const id = setInterval(fetchActive, 30000)
    return () => clearInterval(id)
  }, [])

  const fetchTab = async () => {
    setLoading(true)
    try {
      if (tab === 'overview') {
        const [{ data: statData }, { data: sessionData }, { data: courseData }, { data: trend }] = await Promise.all([
          api.get('/dashboard/stats'),
          api.get('/dashboard/sessions'),
          api.get('/dashboard/courses'),
          api.get('/dashboard/stats/attendance-trend'),
        ])
        setStats(statData)
        setSessions(sessionData)
        setCourses(courseData)
        setTrendData(trend.map((item) => ({
          day: format(parseApiDate(item.date), 'MMM d'),
          attendance: item.attendance,
        })))
      }
      if (tab === 'students') {
        const { data } = await api.get('/dashboard/students')
        setStudents(data)
      }
      if (tab === 'courses') {
        const { data } = await api.get('/dashboard/courses')
        setCourses(data)
      }
      if (tab === 'sessions') {
        const [{ data: sessionData }, { data: courseData }, { data: lecturerData }] = await Promise.all([
          api.get('/dashboard/sessions'),
          api.get('/dashboard/courses'),
          api.get('/dashboard/lecturers'),
        ])
        setSessions(sessionData)
        setCourses(courseData)
        setLecturers(lecturerData)
      }
      if (tab === 'audit') {
        const params = new URLSearchParams({ page: '1', page_size: '50' })
        if (auditFilters.action) params.set('action', auditFilters.action)
        if (auditFilters.from_date) params.set('from_date', auditFilters.from_date)
        if (auditFilters.to_date) params.set('to_date', auditFilters.to_date)
        const { data } = await api.get(`/dashboard/audit-log?${params.toString()}`)
        setAuditEntries(data)
      }
      if (tab === 'timetable') {
        const { data } = await api.get('/dashboard/timetable')
        setTimetableSlots(data)
        setUploadResult(null)
        setCsvFile(null)
      }
      if (tab === 'recordings') {
        const { data } = await api.get('/reports/recordings')
        setRecordings(data)
      }
      if (tab === 'config') {
        const { data } = await api.get('/dashboard/config')
        setConfig(data)
        setDirtyConfig({})
      }
      if (tab === 'analytics') {
        const { data } = await api.get('/dashboard/courses')
        setCourses(data)
        // Auto-select first course if none chosen yet
        if (!analyticsCourseId && data.length > 0) {
          setAnalyticsCourseId(data[0].id)
        }
      }
    } catch (error) {
      toast.error(error.response?.data?.detail || t('errors.somethingWrong'))
    } finally {
      setLoading(false)
    }
  }

  const createCourse = async () => {
    try {
      await api.post('/dashboard/courses', { ...newCourse, lecturer_id: newCourse.lecturer_id || user?.id || null })
      toast.success('Course created')
      setPanel(null)
      setNewCourse({ code: '', title: '', department: '', lecturer_id: '' })
      fetchTab()
    } catch (error) {
      toast.error(error.response?.data?.detail || t('errors.somethingWrong'))
    }
  }

  const createSession = async () => {
    if (!newSession.course_id || !newSession.scheduled_start) {
      toast.error('Please fill in all required fields (Course and Scheduled Start)')
      return
    }
    const selectedLecturer = lecturers.find((l) => l.id === newSession.lecturer_id)
    try {
      await api.post('/dashboard/sessions', {
        course_id: newSession.course_id,
        lecturer_name: selectedLecturer?.full_name || null,
        scheduled_start: newSession.scheduled_start,
        grace_period_minutes: newSession.grace_period_minutes,
      })
      toast.success('Session created')
      setPanel(null)
      setNewSession({ course_id: '', lecturer_id: '', scheduled_start: '', grace_period_minutes: 10 })
      fetchTab()
    } catch (error) {
      toast.error(error.response?.data?.detail || t('errors.somethingWrong'))
    }
  }

  const deleteItem = async (type, id) => {
    const confirmMessages = {
      session: 'Delete this session? All attendance records for this session will also be permanently deleted.',
      student: 'Delete this student? Their face data and enrolments will also be removed.',
      course:  'Delete this course?',
    }
    if (!window.confirm(confirmMessages[type] ?? `Are you sure you want to delete this ${type}?`)) return
    try {
      const endpoints = {
        student: `/dashboard/students/${id}`,
        course: `/dashboard/courses/${id}`,
        session: `/dashboard/sessions/${id}`,
      }
      await api.delete(endpoints[type])
      toast.success(`${type.charAt(0).toUpperCase() + type.slice(1)} deleted`)
      fetchTab()
    } catch (error) {
      toast.error(error.response?.data?.detail || t('errors.somethingWrong'))
    }
  }

  const deleteRecording = async (sessionId) => {
    if (!window.confirm('Delete this recording? This cannot be undone.')) return
    try {
      await api.delete(`/reports/recordings/${sessionId}`)
      toast.success('Recording deleted')
      setRecordings((prev) => prev.filter((r) => r.session_id !== sessionId))
      setRecordingErrors((prev) => { const n = { ...prev }; delete n[sessionId]; return n })
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Could not delete recording')
    }
  }

  const toDateTimeLocal = (value) => {
    if (!value) return ''
    const date = new Date(value)
    if (Number.isNaN(date.getTime())) return value
    const offset = date.getTimezoneOffset() * 60000
    return new Date(date.getTime() - offset).toISOString().slice(0, 16)
  }

  const openEdit = (type, item) => {
    const value = type === 'session'
      ? { ...item, scheduled_start: toDateTimeLocal(item.scheduled_start) }
      : { ...item }
    setEditing({ type, value })
  }

  const saveEdit = async () => {
    if (!editing) return
    const { type, value } = editing
    const endpoints = {
      student: `/dashboard/students/${value.id}`,
      course: `/dashboard/courses/${value.id}`,
      session: `/dashboard/sessions/${value.id}`,
    }
    const payloads = {
      student: {
        student_id: value.student_id,
        full_name: value.full_name,
        email: value.email || null,
        programme: value.programme,
        year_of_study: Number(value.year_of_study),
        is_active: value.is_active !== false,
      },
      course: {
        code: value.code,
        title: value.title,
        department: value.department || null,
        lecturer_id: value.lecturer_id || null,
        is_active: value.is_active !== false,
      },
      session: {
        course_id: value.course_id,
        lecturer_name: value.lecturer_name || null,
        scheduled_start: value.scheduled_start,
        grace_period_minutes: Number(value.grace_period_minutes),
        status: value.status,
      },
    }
    try {
      await api.patch(endpoints[type], payloads[type])
      toast.success('Changes saved')
      setEditing(null)
      fetchTab()
    } catch (error) {
      toast.error(error.response?.data?.detail || t('errors.somethingWrong'))
    }
  }

  const startAttendance = async (session) => {
    try {
      await api.post(`/recognition/start/${session.id}`)
      toast.success('Attendance recognition started')
      setSessions((prev) => prev.map((item) => item.id === session.id ? { ...item, status: 'active' } : item))
      navigate(`/lecturer?session=${session.id}`)
    } catch (error) {
      toast.error(error.response?.data?.detail || t('errors.somethingWrong'))
    }
  }

  const stopAttendance = async (session) => {
    try {
      const { data } = await api.post(`/recognition/stop/${session.id}`)
      toast.success(`Attendance stopped. ${data.absent_count ?? 0} absences inferred.`)
      setSessions((prev) => prev.map((item) => item.id === session.id ? { ...item, status: 'closed' } : item))
    } catch (error) {
      if (error.response?.status >= 500) {
        setSessions((prev) => prev.map((item) => item.id === session.id ? { ...item, status: 'closed' } : item))
        toast.success('Attendance stop sent. Backend notification task returned an error, but the session was refreshed as closed.')
        fetchTab()
      } else {
        toast.error(error.response?.data?.detail || t('errors.somethingWrong'))
      }
    }
  }

  const saveConfig = async (key, value) => {
    try {
      await api.put('/dashboard/config', { key, value })
      setDirtyConfig((prev) => ({ ...prev, [key]: false }))
      toast.success('Configuration saved')
    } catch (error) {
      toast.error(error.response?.data?.detail || t('errors.somethingWrong'))
    }
  }

  const scanCameras = async () => {
    setCameraScanLoading(true)
    try {
      const { data } = await api.get('/dashboard/cameras')
      setCameras(data)
      if (data.length === 0) toast('No cameras found — check your USB connection.')
    } catch {
      toast.error('Camera scan failed.')
    } finally {
      setCameraScanLoading(false)
    }
  }

  const selectCamera = async (index) => {
    try {
      await api.put('/dashboard/config', { key: 'camera_index', value: String(index) })
      setConfig((prev) => prev.map((item) => item.key === 'camera_index' ? { ...item, value: String(index) } : item))
      setDirtyConfig((prev) => ({ ...prev, camera_index: false }))
      toast.success(`Camera switched to index ${index}`)
    } catch {
      toast.error('Failed to switch camera.')
    }
  }

  const downloadTemplate = async () => {
    try {
      const response = await api.get('/dashboard/timetable/template', { responseType: 'blob' })
      const url = URL.createObjectURL(response.data)
      const a = document.createElement('a')
      a.href = url; a.download = 'timetable_template.csv'; a.click()
      URL.revokeObjectURL(url)
    } catch {
      toast.error('Failed to download template')
    }
  }

  const uploadTimetable = async () => {
    if (!csvFile) { toast.error('Please select a CSV file first'); return }
    setUploading(true)
    setUploadResult(null)
    try {
      const form = new FormData()
      form.append('file', csvFile)
      const { data } = await api.post('/dashboard/timetable/upload', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      setUploadResult(data)
      if (data.created_slots > 0) {
        toast.success(`Timetable uploaded — ${data.created_slots} slot(s) scheduled`)
        const { data: fresh } = await api.get('/dashboard/timetable')
        setTimetableSlots(fresh)
      } else {
        toast.error('Upload processed but no slots were created — check errors below')
      }
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Upload failed')
    } finally {
      setUploading(false)
    }
  }

  const downloadStudentTemplate = async () => {
    try {
      const response = await api.get('/dashboard/students/template', { responseType: 'blob' })
      const url = URL.createObjectURL(response.data)
      const a = document.createElement('a')
      a.href = url; a.download = 'students_template.csv'; a.click()
      URL.revokeObjectURL(url)
    } catch {
      toast.error('Failed to download template')
    }
  }

  const uploadStudents = async () => {
    if (!studentCsvFile) { toast.error('Please select a CSV file first'); return }
    setStudentUploading(true)
    setStudentUploadResult(null)
    try {
      const form = new FormData()
      form.append('file', studentCsvFile)
      const { data } = await api.post('/dashboard/students/upload', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      setStudentUploadResult(data)
      if (data.created_students > 0 || data.updated_students > 0) {
        toast.success(`Import complete — ${data.created_students} created, ${data.updated_students} updated`)
        const { data: fresh } = await api.get('/dashboard/students')
        setStudents(fresh)
      } else {
        toast.error('Import processed but no students were created — check errors below')
      }
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Upload failed')
    } finally {
      setStudentUploading(false)
    }
  }

  const title = TABS.find((item) => item.id === tab)?.label || t('nav.overview')
  const courseById = useMemo(() => new Map(courses.map((course) => [course.id, course])), [courses])
  const courseLabel = (courseId) => {
    const course = courseById.get(courseId)
    return course ? `${course.code} - ${course.title}` : courseId?.slice(0, 12) || t('lecturer.unknownCourse')
  }
  const sessionCourseLabel = (session) => {
    if (session.course_title) return session.course_title
    if (session.course_code) return session.course_code
    return courseLabel(session.course_id)
  }

  return (
    <StitchShell
      title={title}
      active={tab}
      mode="admin"
      onNav={(id) => setTab(id)}
      actions={<></>}
    >
      <div className="space-y-6">
        <div className="flex flex-wrap gap-2">
          {TABS.map((item) => (
            <button
              key={item.id}
              onClick={() => setTab(item.id)}
              className={`rounded-full border px-4 py-2 text-sm font-semibold transition active:scale-[0.98] ${
                tab === item.id ? 'border-primary bg-primary text-white' : 'border-border bg-white text-text-secondary hover:text-text-primary'
              }`}
            >
              {item.label}
            </button>
          ))}

          {activeSessions.length > 0 && (
            <button
              onClick={() => navigate(`/lecturer?session=${activeSessions[0].id}`)}
              className="ml-auto flex items-center gap-2 rounded-full border border-emerald-300 bg-emerald-50 px-4 py-2 text-sm font-bold text-success transition hover:bg-emerald-100 active:scale-[0.98]"
            >
              <span className="relative flex h-2 w-2">
                <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-success opacity-75" />
                <span className="relative inline-flex h-2 w-2 rounded-full bg-success" />
              </span>
              <Radio className="h-4 w-4" />
              {t('nav.liveSession')}
            </button>
          )}
          {tab === 'students' && (
            <div className="ml-auto flex gap-2">
              <button onClick={downloadStudentTemplate} className="btn-secondary flex items-center gap-2">
                <Download className="h-4 w-4" /> {t('admin.students.downloadTemplate')}
              </button>
              <button
                onClick={() => { setShowStudentImport((p) => !p); setStudentUploadResult(null); setStudentCsvFile(null) }}
                className={`btn-secondary flex items-center gap-2 ${showStudentImport ? 'border-accent text-accent' : ''}`}
              >
                <Upload className="h-4 w-4" /> {t('admin.importCsv')}
              </button>
              <button onClick={() => navigate('/enrol')} className="btn-primary flex items-center gap-2"><Plus className="h-4 w-4" /> {t('admin.enrolStudent')}</button>
            </div>
          )}
          {tab === 'courses' && <button onClick={() => setPanel('course')} className="btn-primary ml-auto"><Plus className="h-4 w-4" /> {t('admin.newCourse')}</button>}
          {tab === 'sessions' && <button onClick={() => setPanel('session')} className="btn-primary ml-auto"><Plus className="h-4 w-4" /> {t('admin.newSession')}</button>}
        </div>

        {loading && (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
            {[0, 1, 2, 3].map((item) => <div key={item} className="skeleton h-36" />)}
          </div>
        )}

        {!loading && tab === 'overview' && stats && (
          <div className="space-y-6">
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
              {[
                { label: t('admin.totalStudents'), value: stats.total_students, icon: Users, trend: '+2.4%' },
                { label: t('admin.totalCourses'), value: stats.total_courses, icon: BookOpen, trend: 'Stable' },
                { label: t('admin.activeSessions'), value: stats.active_sessions, icon: Activity, trend: 'Live' },
                { label: t('admin.overallAttendance'), value: `${stats.overall_attendance_pct}%`, icon: BarChart3, trend: '+4.1%' },
              ].map(({ label, value, icon: Icon, trend }) => (
                <div key={label} className="card p-5">
                  <div className="flex items-start justify-between">
                    <div className="rounded-control bg-violet-50 p-2.5 text-accent"><Icon className="h-5 w-5" /></div>
                    <span className="rounded-full bg-emerald-50 px-2 py-1 text-xs font-bold text-success">{trend}</span>
                  </div>
                  <p className="mt-5 text-3xl font-bold tracking-tight">{value}</p>
                  <p className="mt-1 text-sm font-medium text-text-secondary">{label}</p>
                </div>
              ))}
            </div>

            <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
              <div className="card p-5 xl:col-span-2">
                <div className="mb-4 flex items-center justify-between">
                  <div>
                    <h2 className="text-lg font-bold tracking-tight">{t('admin.attendanceTrends')}</h2>
                    <p className="text-sm text-text-secondary">{t('admin.last30Sessions')}</p>
                  </div>
                  <span className="rounded-full bg-violet-50 px-3 py-1 text-xs font-bold text-accent">{trendData.length} sessions</span>
                </div>
                <div className="h-72">
                  {trendData.length === 0 ? (
                    <div className="flex h-full items-center justify-center text-sm text-text-secondary">
                      {t('admin.noClosedSessionsYet')}
                    </div>
                  ) : (
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={trendData}>
                        <CartesianGrid stroke="#E4E2F0" vertical={false} />
                        <XAxis dataKey="day" tickLine={false} axisLine={false} fontSize={11} angle={-35} textAnchor="end" interval={0} height={44} />
                        <YAxis tickLine={false} axisLine={false} fontSize={12} domain={[0, 100]} tickFormatter={(v) => `${v}%`} />
                        <Tooltip formatter={(v) => [`${v}%`, 'Attendance']} />
                        <Bar dataKey="attendance" fill="#7C3AED" radius={[6, 6, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  )}
                </div>
              </div>

              <div className="space-y-6">
                <div className="card p-5">
                  <div className="mb-4 flex items-center justify-between">
                    <h2 className="text-lg font-bold tracking-tight">{t('admin.recentSessions')}</h2>
                    <Activity className="h-5 w-5 text-text-secondary" />
                  </div>
                  <div className="space-y-3">
                    {sessions.slice(0, 5).map((session) => (
                      <div key={session.id} className="flex items-center justify-between rounded-control border border-border p-3">
                        <div>
                          <p className="text-sm font-semibold text-text-primary">{sessionCourseLabel(session)}</p>
                          <p className="text-xs text-text-secondary">{format(parseApiDate(session.scheduled_start), 'MMM d, HH:mm')}</p>
                        </div>
                        <StatusBadge status={session.status} />
                      </div>
                    ))}
                  </div>
                </div>
                <div className="card border-danger/20 bg-rose-50 p-5">
                  <div className="flex items-center gap-3">
                    <div className="rounded-control bg-white p-2 text-danger"><FileWarning className="h-5 w-5" /></div>
                    <div>
                      <p className="text-3xl font-bold text-danger">0</p>
                      <p className="text-sm font-semibold text-rose-700">{t('admin.atRiskStudents')}</p>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {!loading && tab === 'courses' && (
          courses.length ? (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
              {courses.map((course) => (
                <div key={course.id} className="card p-5 transition hover:-translate-y-0.5 hover:border-accent">
                  <div className="mb-4 flex items-start justify-between">
                    <span className="rounded-full bg-violet-50 px-3 py-1 text-xs font-bold text-accent">{course.code}</span>
                    <label className="relative inline-flex cursor-pointer items-center">
                      <input type="checkbox" checked={course.is_active !== false} readOnly className="peer sr-only" />
                      <span className="h-6 w-11 rounded-full bg-slate-200 after:absolute after:left-0.5 after:top-0.5 after:h-5 after:w-5 after:rounded-full after:bg-white after:transition peer-checked:bg-success peer-checked:after:translate-x-5" />
                    </label>
                  </div>
                  <h3 className="text-lg font-bold tracking-tight">{course.title}</h3>
                  <p className="mt-1 text-sm text-text-secondary">{course.department || t('admin.noDepartment')}</p>
                  <div className="mt-5 border-t border-border pt-4">
                    <p className="text-xs font-semibold uppercase tracking-wide text-text-secondary">{t('admin.assignedLecturer')}</p>
                    <p className="mt-1 text-sm font-semibold text-text-primary">{course.lecturer_name || course.lecturer_id || t('common.unassigned')}</p>
                  </div>
                  <div className="mt-4 flex gap-2">
                    <button onClick={() => openEdit('course', course)} className="btn-secondary flex-1 px-3 py-2"><Edit3 className="h-4 w-4" /> {t('common.edit')}</button>
                    <button onClick={() => deleteItem('course', course.id)} className="btn-secondary px-3 py-2 text-danger"><Trash2 className="h-4 w-4" /></button>
                  </div>
                </div>
              ))}
            </div>
          ) : <EmptyState icon={BookOpen} title={t('admin.noCoursesYet')} message={t('admin.noCoursesMsg')} />
        )}

        {!loading && tab === 'students' && showStudentImport && (
          <div className="space-y-4">
            {/* Blueprint */}
            <div className="card border-violet-200 bg-violet-50 p-6">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div className="rounded-control bg-white p-2 text-accent"><Users className="h-5 w-5" /></div>
                  <div>
                    <h3 className="text-base font-bold tracking-tight text-text-primary">{t('admin.students.csvBlueprint')}</h3>
                    <p className="text-sm text-text-secondary">{t('admin.students.csvBlueprintMsg')}</p>
                  </div>
                </div>
                <button onClick={downloadStudentTemplate} className="btn-secondary flex items-center gap-2 text-sm">
                  <Download className="h-4 w-4" /> {t('admin.students.downloadTemplate')}
                </button>
              </div>
              <div className="overflow-auto rounded-control bg-white p-4">
                <table className="min-w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-border">
                      {[t('admin.students.column'), t('admin.students.required'), t('admin.students.example'), t('admin.students.notes')].map((h) => (
                        <th key={h} className="pb-2 pr-6 font-bold uppercase tracking-wide text-text-secondary">{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border font-mono">
                    {[
                      ['student_id', 'Yes', '21CE001', 'Matricule — unique identifier. Existing students are updated.'],
                      ['full_name', 'Yes', 'John Doe', 'Student\'s full name'],
                      ['programme', 'Yes', 'Computer Engineering', 'Degree programme / course of study'],
                      ['email', 'No', 'john@uni.edu', 'Must be unique across all students; blank is allowed'],
                      ['year_of_study', 'No', '2', 'Numeric year (defaults to 1 if blank)'],
                      ['course_codes', 'No', 'CE301;EE201;CV101', 'Semicolon-separated list of course codes to enrol in'],
                    ].map(([col, req, ex, note]) => (
                      <tr key={col}>
                        <td className="py-2 pr-6 font-bold text-accent">{col}</td>
                        <td className="pr-6">
                          <span className={`rounded-full px-2 py-0.5 text-[11px] font-bold ${req === 'Yes' ? 'bg-rose-100 text-danger' : 'bg-slate-100 text-text-secondary'}`}>{req}</span>
                        </td>
                        <td className="pr-6 text-text-primary">{ex}</td>
                        <td className="text-text-secondary">{note}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="mt-3 text-xs text-text-secondary">
                <span className="font-semibold text-amber-600">Note:</span> {t('admin.students.importNote')}
              </p>
            </div>

            {/* Upload */}
            <div className="card p-6">
              <h3 className="mb-4 text-base font-bold tracking-tight">{t('admin.students.uploadStudentsCsv')}</h3>
              <div className="flex flex-wrap items-center gap-3">
                <label className="flex cursor-pointer items-center gap-2 rounded-control border border-dashed border-border bg-slate-50 px-4 py-3 text-sm font-semibold text-text-secondary hover:border-accent hover:text-accent transition">
                  <Upload className="h-4 w-4" />
                  {studentCsvFile ? studentCsvFile.name : 'Choose CSV file…'}
                  <input
                    type="file"
                    accept=".csv,text/csv"
                    className="hidden"
                    onChange={(e) => { setStudentCsvFile(e.target.files[0] || null); setStudentUploadResult(null) }}
                  />
                </label>
                <button
                  onClick={uploadStudents}
                  disabled={!studentCsvFile || studentUploading}
                  className="btn-primary flex items-center gap-2 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {studentUploading ? t('admin.students.importing') : t('admin.students.importStudents')}
                </button>
              </div>

              {studentUploadResult && (
                <div className="mt-5 space-y-3">
                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                    {[
                      [t('admin.students.studentsCreated'), studentUploadResult.created_students, 'text-success'],
                      [t('admin.students.studentsUpdated'), studentUploadResult.updated_students, 'text-accent'],
                      [t('admin.students.enrolmentsAdded'), studentUploadResult.enrolled_courses, 'text-accent'],
                      [t('admin.students.alreadyEnrolled'), studentUploadResult.skipped_enrolments, 'text-text-secondary'],
                    ].map(([label, count, cls]) => (
                      <div key={label} className="rounded-control border border-border bg-slate-50 p-3 text-center">
                        <p className={`text-2xl font-bold ${cls}`}>{count}</p>
                        <p className="mt-0.5 text-xs font-semibold text-text-secondary">{label}</p>
                      </div>
                    ))}
                  </div>
                  {studentUploadResult.errors.length > 0 && (
                    <div className="rounded-control border border-danger/20 bg-rose-50 p-4">
                      <p className="mb-2 text-sm font-bold text-danger">{studentUploadResult.errors.length} {t('admin.students.rowWarnings')}</p>
                      <ul className="space-y-1">
                        {studentUploadResult.errors.map((err, idx) => (
                          <li key={idx} className="text-xs text-rose-700">• {err}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        )}

        {!loading && tab === 'students' && (
          students.length ? (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
              {students.map((student) => (
                <div key={student.id || student.student_id} className="card p-5 transition hover:-translate-y-0.5 hover:border-accent">
                  <div className="mb-4 flex items-start justify-between">
                    <span className="rounded-full bg-violet-50 px-3 py-1 text-xs font-bold text-accent">{student.student_id || 'Student'}</span>
                    <span className="rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-bold text-success">{t('common.active')}</span>
                  </div>
                  <h3 className="text-lg font-bold tracking-tight">{student.full_name || student.name || 'Unnamed Student'}</h3>
                  <p className="mt-1 text-sm text-text-secondary">{student.email || t('admin.noEmailProvided')}</p>
                  <div className="mt-5 border-t border-border pt-4">
                    <p className="text-xs font-semibold uppercase tracking-wide text-text-secondary">{t('admin.programme')}</p>
                    <p className="mt-1 text-sm font-semibold text-text-primary">{student.programme || t('admin.notAssigned')}</p>
                  </div>
                  <div className="mt-4 flex gap-2">
                    <button onClick={() => openEdit('student', student)} className="btn-secondary flex-1 px-3 py-2"><Edit3 className="h-4 w-4" /> {t('common.edit')}</button>
                    <button onClick={() => deleteItem('student', student.id || student.student_id)} className="btn-secondary px-3 py-2 text-danger"><Trash2 className="h-4 w-4" /></button>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <EmptyState icon={Users} title={t('admin.noStudentsFound')} message={t('admin.noStudentsMsg')} />
          )
        )}

        {!loading && tab === 'sessions' && (
          <DataTable
            headings={[
              t('admin.sessions.course'),
              t('admin.sessions.lecturer'),
              t('admin.sessions.scheduledStart'),
              t('admin.sessions.gracePeriod'),
              t('admin.sessions.status'),
              t('admin.sessions.actions'),
            ]}
            rows={sessions.map((session) => [
              <span className="font-semibold">{sessionCourseLabel(session)}</span>,
              session.lecturer_name || session.lecturer_id?.slice(0, 10) || t('common.unassigned'),
              format(parseApiDate(session.scheduled_start), 'PPp'),
              `${session.grace_period_minutes} min`,
              <StatusBadge status={session.status} />,
              <div className="flex flex-wrap gap-1">
                {session.status === 'active' ? (
                  <button onClick={() => stopAttendance(session)} className="rounded p-2 text-danger hover:bg-rose-50" title="Stop attendance"><Square className="h-4 w-4" /></button>
                ) : (
                  <button onClick={() => startAttendance(session)} className="rounded p-2 text-success hover:bg-emerald-50" title="Launch attendance"><Play className="h-4 w-4" /></button>
                )}
                <button onClick={() => openEdit('session', session)} className="rounded p-2 text-accent hover:bg-violet-50" title="Edit"><Edit3 className="h-4 w-4" /></button>
                <button onClick={() => deleteItem('session', session.id)} className="rounded p-2 text-danger hover:bg-rose-50" title="Delete"><Trash2 className="h-4 w-4" /></button>
              </div>,
            ])}
          />
        )}

        {!loading && tab === 'audit' && (
          <div className="space-y-4">
            <div className="card p-4">
              <div className="mb-4 flex items-center justify-between">
                <div className="flex flex-wrap gap-3">
                  <input type="date" value={auditFilters.from_date} onChange={(e) => setAuditFilters((p) => ({ ...p, from_date: e.target.value }))} className="input" />
                  <input type="date" value={auditFilters.to_date} onChange={(e) => setAuditFilters((p) => ({ ...p, to_date: e.target.value }))} className="input" />
                  <input value={auditFilters.action} onChange={(e) => setAuditFilters((p) => ({ ...p, action: e.target.value }))} placeholder={t('admin.audit.actionType')} className="input" />
                </div>
                <span className="rounded-full border border-danger/20 bg-rose-50 px-3 py-1 text-xs font-black tracking-wide text-danger">{t('admin.audit.insertOnly')}</span>
              </div>
              <DataTable
                dense
                headings={[
                  t('admin.audit.timestamp'),
                  t('admin.audit.actor'),
                  t('admin.audit.action'),
                  t('admin.audit.target'),
                  t('admin.audit.details'),
                  t('admin.audit.ipAddress'),
                ]}
                rows={auditEntries.map((entry) => [
                  <span className="font-mono text-xs">{entry.created_at ? format(parseApiDate(entry.created_at), 'yyyy-MM-dd HH:mm:ss') : '-'}</span>,
                  <span>{entry.actor_name || entry.actor_id?.slice(0, 8) || 'System'} <span className="ml-2 rounded-full bg-violet-50 px-2 py-0.5 text-xs font-bold text-accent">{entry.actor_role || 'actor'}</span></span>,
                  entry.action,
                  <span>{entry.target_type || '-'} <span className="font-mono text-xs text-text-secondary">{entry.target_id?.slice(0, 8) || ''}</span></span>,
                  entry.detail || '-',
                  <span className="font-mono text-xs">{entry.ip_address || '-'}</span>,
                ])}
              />
            </div>
          </div>
        )}

        {!loading && tab === 'timetable' && (
          <div className="space-y-6">
            {/* Blueprint */}
            <div className="card border-violet-200 bg-violet-50 p-6">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div className="rounded-control bg-white p-2 text-accent"><Calendar className="h-5 w-5" /></div>
                  <div>
                    <h3 className="text-base font-bold tracking-tight text-text-primary">{t('admin.timetable.csvBlueprint')}</h3>
                    <p className="text-sm text-text-secondary">{t('admin.timetable.csvBlueprintMsg')}</p>
                  </div>
                </div>
                <button onClick={downloadTemplate} className="btn-secondary flex items-center gap-2 text-sm">
                  <Download className="h-4 w-4" /> {t('admin.timetable.downloadTemplate')}
                </button>
              </div>
              <div className="overflow-auto rounded-control bg-white p-4">
                <table className="min-w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-border">
                      {[t('admin.timetable.column'), t('admin.timetable.required'), t('admin.timetable.valuesExample'), t('admin.timetable.notes')].map((h) => (
                        <th key={h} className="pb-2 pr-6 font-bold uppercase tracking-wide text-text-secondary">{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border font-mono">
                    {[
                      ['day', 'Yes', 'mon / tue / wed / thu / fri / sat / sun', 'Day of the week (3-letter abbreviation)'],
                      ['course_code', 'Yes', 'CS101', 'Unique course identifier — created if not found'],
                      ['course_title', 'Yes', 'Introduction to Programming', 'Full course name'],
                      ['department', 'No', 'Computer Science', 'Faculty / department name'],
                      ['start_time', 'Yes', '08:00', '24-hour HH:MM format'],
                      ['end_time', 'Yes', '09:30', '24-hour HH:MM format'],
                      ['lecturer_username', 'No', 'jane.smith', 'Must match an existing account OR auto-create with name + email'],
                      ['lecturer_name', 'No', 'Dr. Jane Smith', 'Full name — used when auto-creating a new lecturer'],
                      ['lecturer_email', 'No', 'jane@uni.edu', 'Email — used when auto-creating a new lecturer'],
                    ].map(([col, req, ex, note]) => (
                      <tr key={col}>
                        <td className="py-2 pr-6 font-bold text-accent">{col}</td>
                        <td className="pr-6">
                          <span className={`rounded-full px-2 py-0.5 text-[11px] font-bold ${req === 'Yes' ? 'bg-rose-100 text-danger' : 'bg-slate-100 text-text-secondary'}`}>{req}</span>
                        </td>
                        <td className="pr-6 text-text-primary">{ex}</td>
                        <td className="text-text-secondary">{note}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="mt-3 text-xs text-text-secondary">
                <span className="font-semibold text-danger">Warning:</span> {t('admin.timetable.timetableWarning')}
              </p>
            </div>

            {/* Upload */}
            <div className="card p-6">
              <h3 className="mb-4 text-base font-bold tracking-tight">{t('admin.timetable.uploadTimetableCsv')}</h3>
              <div className="flex flex-wrap items-center gap-3">
                <label className="flex cursor-pointer items-center gap-2 rounded-control border border-dashed border-border bg-slate-50 px-4 py-3 text-sm font-semibold text-text-secondary hover:border-accent hover:text-accent transition">
                  <Upload className="h-4 w-4" />
                  {csvFile ? csvFile.name : 'Choose CSV file…'}
                  <input
                    type="file"
                    accept=".csv,text/csv"
                    className="hidden"
                    onChange={(e) => { setCsvFile(e.target.files[0] || null); setUploadResult(null) }}
                  />
                </label>
                <button
                  onClick={uploadTimetable}
                  disabled={!csvFile || uploading}
                  className="btn-primary flex items-center gap-2 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {uploading ? t('admin.timetable.uploading') : t('admin.timetable.uploadApply')}
                </button>
              </div>

              {uploadResult && (
                <div className="mt-5 space-y-3">
                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                    {[
                      [t('admin.timetable.slotsCreated'), uploadResult.created_slots, 'text-success'],
                      [t('admin.timetable.coursesCreated'), uploadResult.created_courses, 'text-accent'],
                      [t('admin.timetable.coursesUpdated'), uploadResult.updated_courses, 'text-accent'],
                      [t('admin.timetable.lecturersCreated'), uploadResult.created_lecturers, 'text-text-primary'],
                    ].map(([label, count, cls]) => (
                      <div key={label} className="rounded-control border border-border bg-slate-50 p-3 text-center">
                        <p className={`text-2xl font-bold ${cls}`}>{count}</p>
                        <p className="mt-0.5 text-xs font-semibold text-text-secondary">{label}</p>
                      </div>
                    ))}
                  </div>
                  {uploadResult.errors.length > 0 && (
                    <div className="rounded-control border border-danger/20 bg-rose-50 p-4">
                      <p className="mb-2 text-sm font-bold text-danger">{uploadResult.errors.length} {t('admin.timetable.rowErrors')}</p>
                      <ul className="space-y-1">
                        {uploadResult.errors.map((err, idx) => (
                          <li key={idx} className="text-xs text-rose-700">• {err}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Current timetable */}
            <div>
              <div className="mb-3 flex items-center gap-2">
                <h3 className="text-base font-bold tracking-tight">{t('admin.timetable.currentTimetable')}</h3>
                <span className="rounded-full bg-violet-50 px-2.5 py-1 text-xs font-bold text-accent">{timetableSlots.length} slot{timetableSlots.length !== 1 ? 's' : ''}</span>
              </div>
              {timetableSlots.length === 0 ? (
                <EmptyState icon={Calendar} title={t('admin.timetable.noTimetable')} message={t('admin.timetable.noTimetableMsg')} />
              ) : (
                <DataTable
                  headings={[
                    t('admin.timetable.day'),
                    t('nav.courses'),
                    t('admin.timetable.title'),
                    t('admin.timetable.time'),
                    t('admin.lecturer'),
                  ]}
                  rows={timetableSlots.map((slot) => [
                    <span className="font-mono font-bold uppercase">{slot.day}</span>,
                    <span className="rounded-full bg-violet-50 px-2.5 py-1 text-xs font-bold text-accent">{slot.course_code || slot.course_id.slice(0, 8)}</span>,
                    slot.course_title || '—',
                    <span className="font-mono text-sm">{slot.start_time} – {slot.end_time}</span>,
                    slot.lecturer_name || <span className="text-text-secondary italic">{t('common.unassigned')}</span>,
                  ])}
                />
              )}
            </div>
          </div>
        )}

        {!loading && tab === 'recordings' && (
          recordings.length === 0 ? (
            <EmptyState icon={Video} title={t('admin.recordings.noRecordings')} message={t('admin.recordings.noRecordingsMsg')} />
          ) : (
            <div className="space-y-3">
              {recordings.map((rec) => {
                const token = localStorage.getItem('access_token')
                const streamUrl = `${API_BASE_URL}/reports/recordings/${rec.session_id}/stream?token=${token}`
                const downloadUrl = `${API_BASE_URL}/reports/recordings/${rec.session_id}?token=${token}`
                return (
                  <div key={rec.session_id} className="card overflow-hidden">
                    <div className="flex items-center gap-4 px-5 py-4">
                      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-card bg-violet-50 text-accent">
                        <Video className="h-5 w-5" />
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="font-semibold text-text-primary flex items-center gap-2">
                          {rec.course_code ? `${rec.course_code} — ${rec.course_title}` : 'Unknown Course'}
                          {!rec.course_code && (
                            <span className="rounded-full bg-rose-100 px-2 py-0.5 text-[10px] font-bold text-danger">{t('admin.recordings.sessionDeleted')}</span>
                          )}
                        </p>
                        <p className="mt-0.5 text-xs text-text-secondary">
                          {rec.scheduled_start ? format(parseApiDate(rec.scheduled_start), 'PPP · HH:mm') : '—'}
                          {rec.lecturer_name && ` · ${rec.lecturer_name}`}
                          <span className="ml-3 font-mono">{rec.size_mb} MB</span>
                        </p>
                      </div>
                      <div className="flex items-center gap-2 shrink-0">
                        <a
                          href={downloadUrl}
                          download={rec.filename}
                          className="btn-secondary flex items-center gap-2 text-sm"
                        >
                          <Download className="h-4 w-4" /> {t('common.download')}
                        </a>
                        <button
                          onClick={() => deleteRecording(rec.session_id)}
                          className="rounded p-2 text-danger hover:bg-rose-50"
                          title={t('admin.recordings.deleteRecording')}
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </div>
                    {recordingErrors[rec.session_id] ? (
                      <div className="flex items-center justify-between border-t border-border bg-slate-50 px-5 py-3">
                        <span className="text-xs text-text-secondary italic">{t('admin.recordings.couldNotLoad')}</span>
                        <a href={downloadUrl} download={rec.filename} className="btn-secondary flex items-center gap-1.5 text-xs">
                          <Download className="h-3 w-3" /> {t('admin.recordings.downloadToView')}
                        </a>
                      </div>
                    ) : (
                      <video
                        key={rec.session_id}
                        src={streamUrl}
                        controls
                        preload="metadata"
                        className="w-full bg-black border-t border-border"
                        style={{ maxHeight: '320px' }}
                        onError={() => setRecordingErrors(prev => ({ ...prev, [rec.session_id]: true }))}
                      />
                    )}
                  </div>
                )
              })}
            </div>
          )
        )}

        {tab === 'analytics' && (
          <CourseAnalytics
            courses={courses}
            courseId={analyticsCourseId}
            onCourseChange={(id) => { setAnalyticsCourseId(id); setAnalyticsData(null) }}
            data={analyticsData}
            loading={analyticsLoading}
          />
        )}

        {!loading && tab === 'config' && (
          config.length === 0 ? (
            <EmptyState icon={Settings} title={t('admin.config.noConfig')} message={t('admin.config.noConfigMsg')} />
          ) : (
            <div className="space-y-4">
              {/* Camera Device Picker */}
              <div className="card p-5">
                <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <p className="font-bold text-text-primary">{t('admin.config.cameraDevice')}</p>
                    <p className="mt-0.5 text-xs text-text-secondary">
                      {t('admin.config.cameraDeviceDesc')} <span className="font-mono font-bold text-accent">{config.find((c) => c.key === 'camera_index')?.value ?? '0'}</span>
                      {' · '}{t('admin.config.cameraDeviceNote')}
                    </p>
                  </div>
                  <button
                    onClick={scanCameras}
                    disabled={cameraScanLoading}
                    className="btn-secondary flex items-center gap-2 text-sm disabled:opacity-50"
                  >
                    {cameraScanLoading ? t('admin.config.scanning') : t('admin.config.scanCameras')}
                  </button>
                </div>
                {cameras.length > 0 && (
                  <div className="flex flex-wrap gap-3">
                    {cameras.map((cam) => {
                      const activeCamera = String(cam.index) === (config.find((c) => c.key === 'camera_index')?.value ?? '0')
                      return (
                        <button
                          key={cam.index}
                          onClick={() => selectCamera(cam.index)}
                          className={`flex flex-col items-center rounded-card border-2 text-sm font-semibold transition overflow-hidden ${
                            activeCamera
                              ? 'border-accent bg-violet-50 text-accent'
                              : 'border-border bg-white text-text-primary hover:border-accent/40'
                          }`}
                        >
                          {cam.preview ? (
                            <img
                              src={`data:image/jpeg;base64,${cam.preview}`}
                              alt={`Camera ${cam.index} preview`}
                              className="w-40 h-28 object-cover bg-slate-100"
                            />
                          ) : (
                            <div className="w-40 h-28 bg-slate-100 flex items-center justify-center text-text-secondary text-xs">{t('common.noPreview')}</div>
                          )}
                          <div className="px-4 py-2 text-center">
                            <div className="flex items-center justify-center gap-2">
                              <span className="text-lg font-black">Index {cam.index}</span>
                              {activeCamera && <span className="rounded-full bg-accent px-2 py-0.5 text-[10px] font-bold text-white">{t('common.active')}</span>}
                            </div>
                            <span className="font-mono text-xs text-text-secondary">{cam.resolution}</span>
                            {cam.name && <p className="mt-0.5 text-xs text-text-secondary truncate max-w-[150px]">{cam.name}</p>}
                          </div>
                        </button>
                      )
                    })}
                  </div>
                )}
                {cameras.length === 0 && (
                  <p className="text-sm text-text-secondary">{t('admin.config.clickToScan')}</p>
                )}
              </div>

              {/* Other Config Keys */}
              <div className="card divide-y divide-border">
                {config.map((cfg) => {
                  const descriptions = {
                    recognition_threshold:  'Minimum cosine similarity score (0–1) to confirm a face match',
                    grace_period_minutes:   'Minutes after session start within which arrivals are marked Present (not Late)',
                    min_attendance_percent: 'Minimum attendance % before a student is flagged at-risk',
                    frame_skip:             'Process every Nth camera frame — higher is faster but less accurate',
                    min_consecutive_frames: 'Number of consecutive frames a face must appear in to confirm attendance',
                    camera_index:           'Camera device index — use the scanner above to pick the right device',
                  }
                  return (
                    <div key={cfg.key} className="grid grid-cols-1 gap-4 p-5 lg:grid-cols-[1fr_280px_auto] lg:items-center">
                      <div>
                        <p className="font-mono text-sm font-bold text-text-primary">{cfg.key}</p>
                        <p className="mt-1 text-xs text-text-secondary">{descriptions[cfg.key] || (cfg.updated_at ? `Last updated ${format(parseApiDate(cfg.updated_at), 'PPp')}` : 'System configuration key')}</p>
                      </div>
                      <input
                        value={cfg.value}
                        onChange={(e) => {
                          setConfig((prev) => prev.map((item) => item.key === cfg.key ? { ...item, value: e.target.value } : item))
                          setDirtyConfig((prev) => ({ ...prev, [cfg.key]: true }))
                        }}
                        className="input w-full"
                      />
                      {dirtyConfig[cfg.key] ? (
                        <button onClick={() => saveConfig(cfg.key, cfg.value)} className="btn-primary whitespace-nowrap">{t('common.save')}</button>
                      ) : (
                        <span className="text-sm font-semibold text-success">{t('common.saved')}</span>
                      )}
                    </div>
                  )
                })}
              </div>
            </div>
          )
        )}
      </div>

      {panel && (
        <SlideOver title={panel === 'course' ? t('admin.newCourse') : t('admin.newSession')} onClose={() => setPanel(null)} t={t}>
          {panel === 'course' ? (
            <div className="space-y-4">
              <Field label={t('admin.courseCode')} value={newCourse.code} onChange={(value) => setNewCourse({ ...newCourse, code: value })} />
              <Field label={t('admin.courseTitle')} value={newCourse.title} onChange={(value) => setNewCourse({ ...newCourse, title: value })} />
              <Field label={t('admin.department')} value={newCourse.department} onChange={(value) => setNewCourse({ ...newCourse, department: value })} />
              <Field label={t('admin.assignLecturer')} value={newCourse.lecturer_id} onChange={(value) => setNewCourse({ ...newCourse, lecturer_id: value })} />
              <button onClick={createCourse} className="btn-primary w-full">{t('admin.createCourse')}</button>
            </div>
          ) : (
            <div className="space-y-4">
              <label className="block">
                <span className="mb-1.5 block text-sm font-semibold">{t('admin.course')}</span>
                <select value={newSession.course_id} onChange={(e) => {
                  const selectedCourse = courses.find((c) => c.id === e.target.value)
                  const matchedLecturer = lecturers.find((l) => l.full_name === selectedCourse?.lecturer_name)
                  setNewSession({ ...newSession, course_id: e.target.value, lecturer_id: matchedLecturer?.id || '' })
                }} className="input w-full">
                  <option value="">{t('admin.selectCourse')}</option>
                  {courses.map((course) => <option key={course.id} value={course.id}>{course.code} — {course.title}</option>)}
                </select>
              </label>
              <label className="block">
                <span className="mb-1.5 block text-sm font-semibold">{t('admin.lecturer')}</span>
                <select value={newSession.lecturer_id} onChange={(e) => setNewSession({ ...newSession, lecturer_id: e.target.value })} className="input w-full">
                  <option value="">{t('admin.selectLecturer')}</option>
                  {lecturers.map((l) => <option key={l.id} value={l.id}>{l.full_name}</option>)}
                </select>
              </label>
              <Field type="datetime-local" label={t('admin.scheduledStart')} value={newSession.scheduled_start} onChange={(value) => setNewSession({ ...newSession, scheduled_start: value })} />
              <Field type="number" label={t('admin.gracePeriod')} value={newSession.grace_period_minutes} onChange={(value) => setNewSession({ ...newSession, grace_period_minutes: Number(value) })} />
              <button onClick={createSession} disabled={!newSession.course_id || !newSession.scheduled_start} className="btn-primary w-full disabled:opacity-50 disabled:cursor-not-allowed">{t('admin.createSession')}</button>
            </div>
          )}
        </SlideOver>
      )}

      {editing && (
        <SlideOver title={editing.type === 'student' ? t('admin.editStudent') : editing.type === 'course' ? t('admin.editCourse') : t('admin.editSession')} onClose={() => setEditing(null)} t={t}>
          <EditForm
            type={editing.type}
            value={editing.value}
            courses={courses}
            onChange={(value) => setEditing((prev) => ({ ...prev, value }))}
            onSave={saveEdit}
            t={t}
          />
        </SlideOver>
      )}
    </StitchShell>
  )
}

function EditForm({ type, value, onChange, onSave, courses = [], t }) {
  const fields = {
    student: [
      ['student_id', t('admin.studentIdField')],
      ['full_name', t('enrolment.fullName')],
      ['email', t('enrolment.email')],
      ['programme', t('admin.programme')],
      ['year_of_study', t('enrolment.yearOfStudy'), 'number'],
    ],
    course: [
      ['code', t('admin.courseCode')],
      ['title', t('admin.courseTitle')],
      ['department', t('admin.department')],
      ['lecturer_id', t('admin.assignLecturer')],
    ],
    session: [
      ['course_id', t('admin.courseField')],
      ['lecturer_name', t('admin.lecturerName')],
      ['scheduled_start', t('admin.scheduledStart'), 'datetime-local'],
      ['grace_period_minutes', t('admin.gracePeriodField'), 'number'],
      ['status', t('admin.statusField')],
    ],
  }

  return (
    <div className="space-y-4">
      {(fields[type] || []).map(([key, label, inputType = 'text']) => (
        key === 'course_id' && type === 'session' ? (
          <label key={key} className="block">
            <span className="mb-1.5 block text-sm font-semibold">{t('admin.courseField')}</span>
            <select value={value?.course_id ?? ''} onChange={(e) => onChange({ ...value, course_id: e.target.value })} className="input w-full">
              <option value="">{t('admin.selectCourse')}</option>
              {courses.map((course) => <option key={course.id} value={course.id}>{course.code} - {course.title}</option>)}
            </select>
          </label>
        ) : (
          <Field
            key={key}
            type={inputType}
            label={label}
            value={value?.[key] ?? ''}
            onChange={(next) => onChange({ ...value, [key]: inputType === 'number' ? Number(next) : next })}
          />
        )
      ))}
      <button onClick={onSave} className="btn-primary w-full">{t('admin.saveChanges')}</button>
    </div>
  )
}

function Field({ label, value, onChange, type = 'text' }) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-sm font-semibold text-text-primary">{label}</span>
      <input type={type} value={value} onChange={(e) => onChange(e.target.value)} className="input w-full" />
    </label>
  )
}

function SlideOver({ title, children, onClose, t }) {
  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/40">
      <div className="h-full w-full max-w-md bg-white p-6 shadow-xl">
        <div className="mb-6 flex items-start justify-between">
          <div>
            <h2 className="text-xl font-bold tracking-tight">{title}</h2>
            <p className="text-sm text-text-secondary">{t('common.completeFormBelow')}</p>
          </div>
          <button onClick={onClose} className="rounded-control px-3 py-2 text-text-secondary hover:bg-slate-100">{t('common.close')}</button>
        </div>
        {children}
      </div>
    </div>
  )
}

function DataTable({ headings, rows, dense = false }) {
  const t = useT()
  if (!rows.length) return <EmptyState icon={ShieldCheck} title={t('common.noRecordsFound')} message={t('common.noRecordsFoundMsg')} />
  return (
    <div className="overflow-hidden rounded-card border border-border bg-white">
      <div className="max-h-[620px] overflow-auto">
        <table className="min-w-full text-left text-sm">
          <thead className="sticky top-0 z-10 border-b border-border bg-slate-50">
            <tr>{headings.map((heading) => <th key={heading} className="px-4 py-3 text-xs font-bold uppercase tracking-wide text-text-secondary">{heading}</th>)}</tr>
          </thead>
          <tbody className="divide-y divide-border">
            {rows.map((row, index) => (
              <tr key={index} className="transition hover:bg-slate-50">
                {row.map((cell, cellIndex) => <td key={cellIndex} className={`px-4 ${dense ? 'py-2.5' : 'py-3'} text-text-primary`}>{cell}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="flex items-center justify-between border-t border-border bg-white px-4 py-3 text-sm text-text-secondary">
        <span>{t('common.showingRecords').replace('{n}', rows.length)}</span>
        <div className="flex gap-2"><button className="btn-secondary px-3 py-1.5">{t('common.prev')}</button><button className="btn-secondary px-3 py-1.5">{t('common.next')}</button></div>
      </div>
    </div>
  )
}
