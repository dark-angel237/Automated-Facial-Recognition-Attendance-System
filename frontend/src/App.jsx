import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { Toaster } from 'react-hot-toast'
import { AuthProvider, useAuth } from './AuthContext'

import Login from './pages/Login'
import AdminDashboard from './pages/AdminDashboard'
import LecturerView from './pages/LecturerView'
import StudentPortal from './pages/StudentPortal'
import EnrolmentWizard from './pages/EnrolmentWizard'

function ProtectedRoute({ children, roles }) {
  const { user } = useAuth()
  const role = user?.role?.toLowerCase()
  if (!user) return <Navigate to="/login" replace />
  if (roles && !roles.includes(role)) return <Navigate to="/login" replace />
  return children
}

function RootRedirect() {
  const { user } = useAuth()
  const role = user?.role?.toLowerCase()
  if (!user) return <Navigate to="/login" replace />
  if (role === 'admin') return <Navigate to="/admin" replace />
  if (role === 'lecturer') return <Navigate to="/lecturer" replace />
  return <Navigate to="/student" replace />
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Toaster position="top-right" toastOptions={{ duration: 4000 }} />
        <Routes>
          <Route path="/" element={<RootRedirect />} />
          <Route path="/login" element={<Login />} />
          <Route path="/admin" element={
            <ProtectedRoute roles={['admin']}>
              <AdminDashboard />
            </ProtectedRoute>
          } />
          <Route path="/lecturer" element={
            <ProtectedRoute roles={['admin', 'lecturer']}>
              <LecturerView />
            </ProtectedRoute>
          } />
          <Route path="/student" element={
            <ProtectedRoute roles={['student', 'admin']}>
              <StudentPortal />
            </ProtectedRoute>
          } />
          <Route path="/enrol" element={
            <ProtectedRoute roles={['admin', 'lecturer', 'student']}>
              <EnrolmentWizard />
            </ProtectedRoute>
          } />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}
