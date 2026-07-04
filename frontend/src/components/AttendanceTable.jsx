import { AlertTriangle, CheckCircle2, Clock3, XCircle } from 'lucide-react'
import { format } from 'date-fns'
import { EmptyState } from './StitchShell'
import { parseApiDate } from '../utils/dates'
import { useT } from '../i18n'

const STATUS = {
  Present: { icon: CheckCircle2, classes: 'bg-emerald-50 text-success border-emerald-200' },
  Late:    { icon: Clock3,        classes: 'bg-amber-50 text-warning border-amber-200' },
  Absent:  { icon: XCircle,       classes: 'bg-rose-50 text-danger border-rose-200' },
}

export default function AttendanceTable({ records = [], onOverride, canOverride = false }) {
  const t = useT()

  if (!records.length) {
    return <EmptyState icon={CheckCircle2} title={t('attendance.noRecords')} message={t('attendance.noRecordsMsg')} />
  }

  return (
    <div className="overflow-hidden rounded-card border border-border bg-white">
      <div className="max-h-[560px] overflow-auto">
        <table className="min-w-full text-left text-sm">
          <thead className="sticky top-0 z-10 border-b border-border bg-slate-50">
            <tr>
              {[
                t('attendance.matricule'),
                t('attendance.fullName'),
                t('attendance.status'),
                t('attendance.recognisedAt'),
                t('attendance.confidence'),
                t('attendance.override'),
              ].map((heading) => (
                <th key={heading} className="px-4 py-3 text-xs font-bold uppercase tracking-wide text-text-secondary">
                  {heading}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {records.map((record) => {
              const meta = STATUS[record.status] || STATUS.Absent
              const Icon = meta.icon
              const recognisedAt = parseApiDate(record.first_recognised_at)
              return (
                <tr key={record.id} className="transition hover:bg-slate-50">
                  <td className="px-4 py-3 font-mono text-xs text-text-primary">
                    {record.student_matricule || record.student_id?.slice(0, 12) || '—'}
                  </td>
                  <td className="px-4 py-3 font-medium text-text-primary">
                    {record.student_name || '—'}
                  </td>
                  <td className="px-4 py-3">
                    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-bold ${meta.classes}`}>
                      <Icon className="h-3.5 w-3.5" />
                      {record.status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-text-secondary">
                    {recognisedAt ? format(recognisedAt, 'HH:mm:ss') : '—'}
                  </td>
                  <td className="px-4 py-3">
                    <span className="rounded-full bg-violet-50 px-2.5 py-1 text-xs font-bold text-accent">
                      {record.similarity_score ? `${(record.similarity_score * 100).toFixed(1)}%` : '—'}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    {canOverride && (
                      <button onClick={() => onOverride?.(record)} className="text-xs font-bold text-accent hover:text-primary hover:underline">
                        {t('attendance.override')}
                      </button>
                    )}
                    {record.manually_overridden && (
                      <span className="ml-2 inline-flex items-center gap-1 text-xs font-medium text-warning">
                        <AlertTriangle className="h-3.5 w-3.5" /> {t('attendance.manual')}
                      </span>
                    )}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}
