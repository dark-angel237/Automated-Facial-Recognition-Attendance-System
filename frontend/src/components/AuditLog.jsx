import { format } from 'date-fns'
import { Shield } from 'lucide-react'

export default function AuditLog({ entries = [] }) {
  if (!entries.length) {
    return <p className="text-gray-400 text-sm text-center py-8">No audit log entries.</p>
  }

  return (
    <div className="space-y-2">
      {entries.map((entry) => (
        <div key={entry.id} className="flex items-start gap-3 bg-white border border-gray-100 rounded-lg px-4 py-3 text-sm">
          <Shield className="w-4 h-4 text-afras-500 mt-0.5 flex-shrink-0" />
          <div className="flex-1 min-w-0">
            <div className="flex items-center justify-between">
              <span className="font-medium text-gray-800">{entry.action}</span>
              <span className="text-xs text-gray-400">{format(new Date(entry.created_at), 'MMM d, HH:mm')}</span>
            </div>
            <p className="text-gray-500 text-xs mt-0.5">
              {entry.actor_role} · {entry.actor_id?.slice(0, 8)}
              {entry.target_type && ` → ${entry.target_type}`}
            </p>
            {entry.detail && (
              <p className="text-gray-400 text-xs mt-1 truncate">{entry.detail}</p>
            )}
          </div>
        </div>
      ))}
    </div>
  )
}
