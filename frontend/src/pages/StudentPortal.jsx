import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { AlertTriangle, BookOpen, Camera, CheckCircle2, Clock3, User, XCircle } from 'lucide-react'
import { format } from 'date-fns'
import { parseApiDate } from '../utils/dates'
import toast from 'react-hot-toast'
import api from '../api/client'
import { useAuth } from '../AuthContext'
import StitchShell, { EmptyState } from '../components/StitchShell'
import { useT } from '../i18n'

const STATUS = {
  Present: { icon: CheckCircle2, color: 'text-success' },
  Late: { icon: Clock3, color: 'text-warning' },
  Absent: { icon: XCircle, color: 'text-danger' },
}

export default function StudentPortal() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const t = useT()
  const [courses, setCourses] = useState([])
  const [selected, setSelected] = useState(null)
  const [records, setRecords] = useState([])
  const [summary, setSummary] = useState(null)
  const [loading, setLoading] = useState(false)
  const [tab, setTab] = useState('courses')
  const [hasEmbedding, setHasEmbedding] = useState(null)

  useEffect(() => { fetchCourses(); checkEmbedding() }, [])
  useEffect(() => { if (selected) fetchCourseAttendance(selected.id) }, [selected])

  const checkEmbedding = async () => {
    try {
      await api.get('/enrol/my-profile')
      setHasEmbedding(!!user?.student_uuid)
    } catch {
      setHasEmbedding(false)
    }
  }

  const fetchCourses = async () => {
    try {
      const { data } = await api.get('/dashboard/courses')
      setCourses(data)
      if (data[0]) setSelected(data[0])
    } catch (error) {
      toast.error(error.response?.data?.detail || t('errors.somethingWrong'))
    }
  }

  const fetchCourseAttendance = async (courseId) => {
    setLoading(true)
    try {
      const [{ data: sum }, { data: history }] = await Promise.all([
        api.get(`/attendance/student/me/course/${courseId}/summary`),
        api.get('/attendance/student/me/all'),
      ])
      setSummary(sum)
      setRecords(history.filter((record) => record.course_id === courseId))
    } catch (error) {
      toast.error(error.response?.data?.detail || t('errors.somethingWrong'))
    } finally {
      setLoading(false)
    }
  }

  const pct = summary?.attendance_pct || 0
  const progressColor = pct >= 75 ? 'bg-success' : pct >= 60 ? 'bg-warning' : 'bg-danger'

  const handleRegisterFace = () => {
    if (user?.student_uuid) {
      navigate(`/enrol?mode=student&uuid=${user.student_uuid}`)
    } else {
      toast.error('Student profile not linked. Contact an administrator.')
    }
  }

  return (
    <StitchShell
      title={tab === 'attendance' ? t('attendance.title') : t('student.portal')}
      active={tab}
      mode="student"
      onNav={setTab}
      courseNav={
        <div className="max-h-72 overflow-auto border-t border-white/10 px-3 py-4">
          <p className="mb-2 px-3 text-xs font-bold uppercase tracking-wide text-slate-500">{t('student.enrolledCourses')}</p>
          {courses.map((course) => (
            <button
              key={course.id}
              onClick={() => {
                setSelected(course)
                setTab('attendance')
              }}
              className={`mb-1 w-full rounded-control px-3 py-2 text-left text-sm transition ${
                selected?.id === course.id ? 'bg-primary text-white' : 'text-sidebar-text hover:bg-white/5 hover:text-white'
              }`}
            >
              <span className="block font-bold">{course.code}</span>
              <span className="block truncate text-xs opacity-70">{course.title}</span>
            </button>
          ))}
        </div>
      }
    >
      {/* Face registration prompt */}
      {hasEmbedding === false && (
        <div className="mb-6 flex items-center justify-between gap-4 rounded-card border border-accent/30 bg-violet-50 px-5 py-4">
          <div className="flex items-center gap-3 text-accent">
            <Camera className="h-5 w-5 shrink-0" />
            <p className="font-semibold text-sm">{t('student.faceNotRegistered')}</p>
          </div>
          <button onClick={handleRegisterFace} className="btn-primary shrink-0 text-sm px-4 py-2">
            {t('student.registerFace')}
          </button>
        </div>
      )}

      {hasEmbedding === true && (
        <div className="mb-6 flex items-center justify-between gap-4 rounded-card border border-success/30 bg-emerald-50 px-5 py-4">
          <div className="flex items-center gap-3 text-success">
            <CheckCircle2 className="h-5 w-5 shrink-0" />
            <p className="font-semibold text-sm">{t('student.faceRegistered')}</p>
          </div>
          <button onClick={handleRegisterFace} className="btn-secondary shrink-0 text-sm px-4 py-2">
            {t('student.reRegister')}
          </button>
        </div>
      )}

      {!selected ? (
        <EmptyState title={t('student.selectCourse')} message={t('student.selectCourseMsg')} />
      ) : tab === 'courses' ? (
        <div className="space-y-6">
          <div className="card p-6">
            <span className="rounded-full bg-violet-50 px-3 py-1 text-xs font-bold text-accent">{selected.code}</span>
            <h2 className="mt-3 text-2xl font-bold tracking-tight">{selected.title}</h2>
            <p className="mt-1 text-sm text-text-secondary">{selected.department || t('student.noDepartment')}</p>
          </div>

          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {courses.map((course) => (
              <button
                key={course.id}
                onClick={() => {
                  setSelected(course)
                  setTab('attendance')
                }}
                className={`card p-5 text-left transition hover:-translate-y-0.5 hover:border-accent ${
                  selected?.id === course.id ? 'border-accent' : ''
                }`}
              >
                <div className="mb-4 flex h-10 w-10 items-center justify-center rounded-card bg-violet-50 text-accent">
                  <BookOpen className="h-5 w-5" />
                </div>
                <p className="text-xs font-bold uppercase tracking-wide text-text-secondary">{course.code}</p>
                <h3 className="mt-1 text-lg font-bold tracking-tight">{course.title}</h3>
                <p className="mt-2 text-sm text-text-secondary">{course.department || t('student.noDepartment')}</p>
              </button>
            ))}
          </div>
        </div>
      ) : (
        <div className="space-y-6">
          {summary && pct < 75 && (
            <div className="flex items-center gap-3 rounded-card border border-danger/20 bg-rose-50 px-5 py-4 text-danger">
              <AlertTriangle className="h-5 w-5" />
              <p className="font-semibold">{t('student.belowThreshold')}</p>
            </div>
          )}

          <div className="card p-6">
            <span className="rounded-full bg-violet-50 px-3 py-1 text-xs font-bold text-accent">{selected.code}</span>
            <h2 className="mt-3 text-2xl font-bold tracking-tight">{selected.title}</h2>
            <p className="mt-1 text-sm text-text-secondary">{selected.department}</p>
          </div>

          <div className="card p-6">
            <div className="mb-5 flex items-center justify-between">
              <div>
                <h3 className="text-xl font-bold tracking-tight">{t('student.attendanceSummary')}</h3>
                <p className="text-sm text-text-secondary">{t('student.currentPerformance')}</p>
              </div>
              {summary && <span className="text-2xl font-bold text-primary">{pct.toFixed(1)}%</span>}
            </div>

            {summary && (
              <>
                <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
                  {[
                    [t('student.total'), summary.total_sessions],
                    [t('student.present'), summary.attended],
                    [t('student.late'), summary.late],
                    [t('student.absent'), summary.absent],
                  ].map(([label, value]) => (
                    <div key={label} className="rounded-card border border-border bg-slate-50 p-4 text-center">
                      <p className="text-2xl font-bold">{value}</p>
                      <p className="text-xs font-bold uppercase tracking-wide text-text-secondary">{label}</p>
                    </div>
                  ))}
                </div>
                <div className="mt-6 h-4 overflow-hidden rounded-full bg-slate-100">
                  <div className={`h-full rounded-full ${progressColor} transition-all duration-300`} style={{ width: `${Math.min(100, pct)}%` }} />
                </div>
              </>
            )}
          </div>

          <div className="card overflow-hidden">
            <div className="border-b border-border px-6 py-4">
              <h3 className="text-lg font-bold tracking-tight">{t('student.sessionHistory')}</h3>
            </div>
            {loading ? (
              <div className="p-6"><div className="skeleton h-48" /></div>
            ) : records.length ? (
              <div className="divide-y divide-border">
                {records.map((record) => {
                  const meta = STATUS[record.status] || STATUS.Absent
                  const Icon = meta.icon
                  const sessionTime = record.session_start
                    ? format(parseApiDate(record.session_start), 'PPP · HH:mm')
                    : record.first_recognised_at
                      ? format(parseApiDate(record.first_recognised_at), 'PPP · HH:mm')
                      : t('student.dateNotRecorded')
                  return (
                    <div key={record.id} className="flex items-start gap-4 px-6 py-4 transition hover:bg-slate-50">
                      <Icon className={`mt-0.5 h-5 w-5 shrink-0 ${meta.color}`} />
                      <div className="flex-1 min-w-0">
                        <p className="text-sm font-bold text-text-primary">
                          {record.course_code ? `${record.course_code} — ${record.course_title}` : 'Unknown Course'}
                        </p>
                        <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-text-secondary">
                          <span>{sessionTime}</span>
                          {record.lecturer_name && (
                            <span className="flex items-center gap-1">
                              <User className="h-3 w-3" />{record.lecturer_name}
                            </span>
                          )}
                        </div>
                      </div>
                      <span className={`shrink-0 text-sm font-bold ${meta.color}`}>{record.status}</span>
                    </div>
                  )
                })}
              </div>
            ) : (
              <div className="p-6"><EmptyState title={t('student.noHistory')} message={t('student.noHistoryMsg')} /></div>
            )}
          </div>
        </div>
      )}
    </StitchShell>
  )
}
