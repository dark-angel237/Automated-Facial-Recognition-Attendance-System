import { User, GraduationCap } from 'lucide-react'

export default function StudentCard({ student }) {
  return (
    <div className="bg-white border border-gray-200 rounded-xl p-4 hover:shadow-md transition-shadow">
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-full bg-afras-100 flex items-center justify-center">
          <User className="w-5 h-5 text-afras-600" />
        </div>
        <div>
          <p className="font-semibold text-gray-800">{student.full_name}</p>
          <p className="text-xs text-gray-500">{student.student_id}</p>
        </div>
      </div>
      <div className="mt-3 flex items-center gap-2 text-xs text-gray-500">
        <GraduationCap className="w-3.5 h-3.5" />
        <span>{student.programme} · Year {student.year_of_study}</span>
      </div>
    </div>
  )
}
