import { useMemo, useState } from 'react'
import { format } from 'date-fns'
import { parseApiDate } from '../utils/dates'
import {
  Bar, CartesianGrid, ComposedChart, Legend, Line, ReferenceLine,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import {
  AlertTriangle, BookOpen, ChevronDown, ChevronRight,
  Download, TrendingUp, Users,
} from 'lucide-react'
import { useT } from '../i18n'

// ── Helpers ──────────────────────────────────────────────────────────────────

function statusColor(pct, threshold) {
  if (pct >= threshold)           return 'text-success bg-emerald-50 border-emerald-200'
  if (pct >= threshold - 10)      return 'text-amber-700 bg-amber-50 border-amber-200'
  return 'text-danger bg-rose-50 border-rose-200'
}

function statusLabel(pct, threshold, t) {
  if (pct >= threshold)      return t('analytics.onTrack')
  if (pct >= threshold - 10) return t('analytics.borderline')
  return t('analytics.atRiskLabel')
}

function sessionStatusDot(status) {
  if (status === 'Present') return 'bg-success'
  if (status === 'Late')    return 'bg-amber-400'
  return 'bg-danger'
}

// ── Custom chart tooltip ──────────────────────────────────────────────────────

function ChartTooltip({ active, payload }) {
  if (!active || !payload?.length) return null
  const d = payload[0]?.payload
  return (
    <div className="rounded-card border border-border bg-white p-3 shadow-card text-xs space-y-0.5">
      <p className="font-bold text-sm mb-1">{format(parseApiDate(d.scheduled_start), 'MMM d, yyyy')}</p>
      <p className="text-success">Present: {d.present}</p>
      <p className="text-amber-600">Late: {d.late}</p>
      <p className="text-danger">Absent: {d.absent}</p>
      <p className="font-semibold mt-1 pt-1 border-t border-border">Session rate: {d.attendance_pct}%</p>
      <p className="text-accent">Cumulative: {d.cumulative_pct}%</p>
    </div>
  )
}

// ── CSV export ────────────────────────────────────────────────────────────────

function exportCsv(data) {
  const rows = data.students.map(s => ({
    Matricule:         s.matricule,
    Name:              s.name,
    'Total Sessions':  s.total_sessions,
    Present:           s.present,
    Late:              s.late,
    Absent:            s.absent,
    'Attendance %':    s.attendance_pct,
    'Below Threshold': s.below_threshold ? 'Yes' : 'No',
  }))
  const header = Object.keys(rows[0]).join(',')
  const body   = rows.map(r => Object.values(r).map(v => `"${v}"`).join(',')).join('\n')
  const blob   = new Blob([header + '\n' + body], { type: 'text/csv' })
  const url    = URL.createObjectURL(blob)
  const a      = Object.assign(document.createElement('a'), { href: url, download: `attendance_${data.course.code}.csv` })
  a.click()
  URL.revokeObjectURL(url)
}

// ── Main component ────────────────────────────────────────────────────────────

export default function CourseAnalytics({ courses, courseId, onCourseChange, data, loading }) {
  const t = useT()
  const [filter, setFilter]     = useState('all')     // 'all' | 'below' | 'above'
  const [sortBy, setSortBy]     = useState('absences') // 'absences' | 'name' | 'pct'
  const [expandedId, setExpand] = useState(null)

  const threshold = data?.threshold ?? 75

  // Build chart labels (short date)
  const chartData = useMemo(() => (
    (data?.sessions ?? []).map(s => ({
      ...s,
      label: format(parseApiDate(s.scheduled_start), 'MMM d'),
    }))
  ), [data])

  // Filter + sort students
  const students = useMemo(() => {
    let list = data?.students ?? []
    if (filter === 'below') list = list.filter(s => s.below_threshold)
    if (filter === 'above') list = list.filter(s => !s.below_threshold)
    return [...list].sort((a, b) => {
      if (sortBy === 'absences') return b.absent - a.absent
      if (sortBy === 'pct')      return a.attendance_pct - b.attendance_pct
      return a.name.localeCompare(b.name)
    })
  }, [data, filter, sortBy])

  // ── Course selector + header ────────────────────────────────────────────────
  return (
    <div className="space-y-6">

      {/* Top bar: course picker + export */}
      <div className="flex flex-wrap items-center gap-3">
        <div className="flex-1 min-w-[220px]">
          <label className="mb-1 block text-xs font-bold uppercase tracking-wide text-text-secondary">
            {t('analytics.selectCourseLabel')}
          </label>
          <select
            value={courseId ?? ''}
            onChange={e => onCourseChange(e.target.value)}
            className="input w-full max-w-xs"
          >
            <option value="" disabled>{t('analytics.pickCourse')}</option>
            {courses.map(c => (
              <option key={c.id} value={c.id}>{c.code} — {c.title}</option>
            ))}
          </select>
        </div>
        {data && (
          <button
            onClick={() => exportCsv(data)}
            className="flex items-center gap-2 btn-secondary"
          >
            <Download className="h-4 w-4" />
            {t('analytics.exportCsv')}
          </button>
        )}
      </div>

      {/* Loading skeleton */}
      {loading && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
            {[0,1,2,3].map(i => <div key={i} className="skeleton h-28" />)}
          </div>
          <div className="skeleton h-72" />
          <div className="skeleton h-64" />
        </div>
      )}

      {/* No course selected */}
      {!loading && !data && !courseId && (
        <div className="flex flex-col items-center justify-center rounded-card border border-dashed border-border bg-white py-16 text-center">
          <BookOpen className="mb-3 h-10 w-10 text-text-secondary" />
          <p className="font-semibold text-text-primary">{t('analytics.selectCourse')}</p>
          <p className="mt-1 text-sm text-text-secondary">{t('analytics.selectCourseMsg')}</p>
        </div>
      )}

      {/* No sessions yet */}
      {!loading && data && data.sessions.length === 0 && (
        <div className="flex flex-col items-center justify-center rounded-card border border-dashed border-border bg-white py-16 text-center">
          <TrendingUp className="mb-3 h-10 w-10 text-text-secondary" />
          <p className="font-semibold text-text-primary">{t('analytics.noSessions')}</p>
          <p className="mt-1 text-sm text-text-secondary">{t('analytics.noSessionsMsg')}</p>
        </div>
      )}

      {/* Main content */}
      {!loading && data && data.sessions.length > 0 && (
        <>
          {/* ── Summary cards ── */}
          <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
            <SummaryCard
              icon={TrendingUp}
              label={t('analytics.totalSessions')}
              value={data.summary.total_sessions}
              sub={t('analytics.closedSessions')}
              color="text-accent bg-violet-50"
            />
            <SummaryCard
              icon={Users}
              label={t('analytics.enrolled')}
              value={data.summary.total_enrolled}
              sub={t('analytics.enrolledStudents')}
              color="text-accent bg-violet-50"
            />
            <SummaryCard
              icon={AlertTriangle}
              label={t('analytics.atRisk')}
              value={data.summary.at_risk_count}
              sub={`< ${threshold}% ${t('analytics.attendanceRate')}`}
              color={data.summary.at_risk_count > 0 ? 'text-danger bg-rose-50' : 'text-success bg-emerald-50'}
            />
            <SummaryCard
              icon={TrendingUp}
              label={t('analytics.overallRate')}
              value={`${data.summary.overall_attendance_pct}%`}
              sub={t('analytics.acrossAllSessions')}
              color={data.summary.overall_attendance_pct >= threshold ? 'text-success bg-emerald-50' : 'text-danger bg-rose-50'}
            />
          </div>

          {/* ── Chart ── */}
          <div className="card p-5">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h2 className="text-lg font-bold tracking-tight">{t('analytics.chartTitle')}</h2>
                <p className="text-sm text-text-secondary">
                  {t('analytics.chartSub')} · {t('analytics.thresholdLabel')}: {threshold}%
                </p>
              </div>
            </div>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={chartData} margin={{ top: 4, right: 16, bottom: 28, left: 0 }}>
                  <CartesianGrid stroke="#E4E2F0" vertical={false} />
                  <XAxis
                    dataKey="label"
                    tickLine={false}
                    axisLine={false}
                    fontSize={11}
                    angle={-35}
                    textAnchor="end"
                    interval={0}
                    height={48}
                  />
                  <YAxis
                    tickLine={false}
                    axisLine={false}
                    fontSize={11}
                    domain={[0, 100]}
                    tickFormatter={v => `${v}%`}
                  />
                  <Tooltip content={<ChartTooltip />} />
                  <Legend
                    verticalAlign="top"
                    height={28}
                    formatter={value => <span className="text-xs font-semibold">{value}</span>}
                  />
                  {/* Threshold dashed line */}
                  <ReferenceLine
                    y={threshold}
                    stroke="#F43F5E"
                    strokeDasharray="5 3"
                    strokeWidth={1.5}
                    label={{ value: `${threshold}%`, position: 'insideTopRight', fontSize: 10, fill: '#F43F5E' }}
                  />
                  <Bar
                    dataKey="attendance_pct"
                    name={t('analytics.sessionRate')}
                    fill="#7C3AED"
                    radius={[4, 4, 0, 0]}
                    maxBarSize={40}
                  />
                  <Line
                    type="monotone"
                    dataKey="cumulative_pct"
                    name={t('analytics.cumulative')}
                    stroke="#10B981"
                    strokeWidth={2.5}
                    dot={false}
                    activeDot={{ r: 4 }}
                  />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* ── Student table ── */}
          <div className="card overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border p-5">
              <div>
                <h2 className="text-lg font-bold tracking-tight">{t('analytics.studentList')}</h2>
                <p className="text-sm text-text-secondary">
                  {students.length} {t('analytics.studentsShown')}
                  {data.summary.at_risk_count > 0 && (
                    <span className="ml-2 inline-flex items-center gap-1 font-bold text-danger">
                      <AlertTriangle className="h-3 w-3" />
                      {data.summary.at_risk_count} {t('analytics.atRiskLabel')}
                    </span>
                  )}
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <select
                  value={filter}
                  onChange={e => setFilter(e.target.value)}
                  className="input text-sm py-1.5"
                >
                  <option value="all">{t('analytics.filterAll')}</option>
                  <option value="below">{t('analytics.filterBelow')}</option>
                  <option value="above">{t('analytics.filterAbove')}</option>
                </select>
                <select
                  value={sortBy}
                  onChange={e => setSortBy(e.target.value)}
                  className="input text-sm py-1.5"
                >
                  <option value="absences">{t('analytics.sortAbsences')}</option>
                  <option value="pct">{t('analytics.sortRate')}</option>
                  <option value="name">{t('analytics.sortName')}</option>
                </select>
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="border-b border-border bg-slate-50 text-xs font-bold uppercase tracking-wide text-text-secondary">
                  <tr>
                    <th className="px-5 py-3 text-left">{t('analytics.colName')}</th>
                    <th className="px-4 py-3 text-center">{t('analytics.colPresent')}</th>
                    <th className="px-4 py-3 text-center">{t('analytics.colLate')}</th>
                    <th className="px-4 py-3 text-center">{t('analytics.colAbsent')}</th>
                    <th className="px-4 py-3 text-center">{t('analytics.colRate')}</th>
                    <th className="px-4 py-3 text-center">{t('analytics.colStatus')}</th>
                    <th className="px-3 py-3" />
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {students.length === 0 && (
                    <tr>
                      <td colSpan={7} className="py-10 text-center text-text-secondary">{t('common.noRecordsFound')}</td>
                    </tr>
                  )}
                  {students.map(s => (
                    <>
                      <tr
                        key={s.id}
                        className="cursor-pointer hover:bg-slate-50 transition"
                        onClick={() => setExpand(expandedId === s.id ? null : s.id)}
                      >
                        <td className="px-5 py-3">
                          <p className="font-semibold text-text-primary">{s.name}</p>
                          <p className="text-xs text-text-secondary">{s.matricule}</p>
                        </td>
                        <td className="px-4 py-3 text-center font-semibold text-success">{s.present}</td>
                        <td className="px-4 py-3 text-center font-semibold text-amber-600">{s.late}</td>
                        <td className="px-4 py-3 text-center font-semibold text-danger">{s.absent}</td>
                        <td className="px-4 py-3 text-center">
                          <span className="font-bold">{s.attendance_pct}%</span>
                        </td>
                        <td className="px-4 py-3 text-center">
                          <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-bold ${statusColor(s.attendance_pct, threshold)}`}>
                            {statusLabel(s.attendance_pct, threshold, t)}
                          </span>
                        </td>
                        <td className="px-3 py-3 text-text-secondary">
                          {expandedId === s.id
                            ? <ChevronDown className="h-4 w-4" />
                            : <ChevronRight className="h-4 w-4" />}
                        </td>
                      </tr>

                      {/* Expandable session breakdown */}
                      {expandedId === s.id && (
                        <tr key={`${s.id}-expand`}>
                          <td colSpan={7} className="bg-slate-50 px-5 py-3">
                            <p className="mb-2 text-xs font-bold uppercase tracking-wide text-text-secondary">
                              {t('analytics.sessionBreakdown')}
                            </p>
                            <div className="flex flex-wrap gap-2">
                              {s.session_records.map(sr => (
                                <div
                                  key={sr.session_id}
                                  className="flex items-center gap-1.5 rounded-control border border-border bg-white px-2.5 py-1.5 text-xs"
                                >
                                  <span className={`h-2 w-2 rounded-full ${sessionStatusDot(sr.status)}`} />
                                  <span className="font-medium">{format(parseApiDate(sr.date), 'MMM d')}</span>
                                  <span className="text-text-secondary">{sr.status}</span>
                                </div>
                              ))}
                            </div>
                          </td>
                        </tr>
                      )}
                    </>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  )
}

// ── Summary card ─────────────────────────────────────────────────────────────

function SummaryCard({ icon: Icon, label, value, sub, color }) {
  return (
    <div className="card p-5">
      <div className={`inline-flex rounded-control p-2.5 ${color}`}>
        <Icon className="h-5 w-5" />
      </div>
      <p className="mt-4 text-3xl font-bold tracking-tight">{value}</p>
      <p className="mt-0.5 text-sm font-semibold text-text-primary">{label}</p>
      <p className="mt-0.5 text-xs text-text-secondary">{sub}</p>
    </div>
  )
}
