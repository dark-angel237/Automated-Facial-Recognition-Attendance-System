import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { ArrowLeft, Camera, CheckCircle2, User } from 'lucide-react'
import toast from 'react-hot-toast'
import api from '../api/client'
import { useAuth } from '../AuthContext'
import { useT } from '../i18n'

const TOTAL_FRAMES = 5
const POSE_HINTS = ['Look straight at the camera', 'Turn slightly to the left', 'Turn slightly to the right', 'Tilt your head up', 'Tilt your head down']

const checkCameraAvailability = async () => {
  try {
    const devices = await navigator.mediaDevices.enumerateDevices()
    return devices.some((d) => d.kind === 'videoinput')
  } catch {
    return false
  }
}

export default function EnrolmentWizard() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const { user } = useAuth()
  const t = useT()

  // student mode: URL contains ?mode=student&uuid=<student_uuid>
  const studentMode = searchParams.get('mode') === 'student'
  const urlUuid     = searchParams.get('uuid') || null

  // Steps defined inside render so they pick up translations
  const STEPS_ADMIN   = [t('enrolment.studentProfile'), t('enrolment.faceCapture'), t('enrolment.complete')]
  const STEPS_STUDENT = [t('enrolment.faceCapture'), t('enrolment.complete')]
  const STEPS         = studentMode ? STEPS_STUDENT : STEPS_ADMIN

  const videoRef   = useRef(null)
  const canvasRef  = useRef(null)
  const streamRef  = useRef(null)
  const captureIntervalRef = useRef(null)
  const finalisingRef      = useRef(false)
  const captureStartTimeRef = useRef(null)

  // In student mode step 0 = face capture, step 1 = complete.
  // In admin  mode step 0 = profile, step 1 = face capture, step 2 = complete.
  const [step, setStep] = useState(0)
  const [form, setForm] = useState({ student_id: '', full_name: '', email: '', programme: '', year_of_study: 1 })
  const [studentUuid, setStudentUuid] = useState(studentMode ? urlUuid : null)
  const [frameCount, setFrameCount] = useState(0)
  const [totalRequired, setTotalRequired] = useState(TOTAL_FRAMES)
  const [nextPose, setNextPose] = useState(POSE_HINTS[0])
  const [captureActive, setCaptureActive] = useState(false)
  const [accepted, setAccepted] = useState([])
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [cameraReady, setCameraReady] = useState(false)
  const [cameraStatus, setCameraStatus] = useState('checking')
  const [lastRejectionReason, setLastRejectionReason] = useState(null)
  const MAX_CAPTURE_TIME = 120000

  // Capture step index relative to STEPS array
  const captureStepIndex = studentMode ? 0 : 1
  const completeStepIndex = studentMode ? 1 : 2

  const stopCamera = useCallback(() => {
    streamRef.current?.getTracks().forEach((t) => t.stop())
    streamRef.current = null
    clearInterval(captureIntervalRef.current)
    setCaptureActive(false)
  }, [])

  const requestCameraPermission = useCallback(async () => {
    setCameraStatus('checking')
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { width: 1280, height: 720 } })
      stream.getTracks().forEach((t) => t.stop())
      setCameraReady(true)
      setCameraStatus('ready')
      toast.success('Camera permission granted!')
    } catch (error) {
      if (error.name === 'NotAllowedError' || error.name === 'PermissionDeniedError') {
        toast.error('Camera permission denied. Please grant permission in browser settings.')
        setCameraStatus('denied')
      } else if (error.name === 'NotFoundError' || error.name === 'DevicesNotFoundError') {
        toast.error('No camera found on this device.')
        setCameraStatus('not_found')
      } else {
        toast.error('Failed to access camera.')
        setCameraStatus('error')
      }
    }
  }, [])

  useEffect(() => () => stopCamera(), [stopCamera])

  useEffect(() => {
    const checkCamera = async () => {
      const has = await checkCameraAvailability()
      setCameraReady(has)
      setCameraStatus(has ? 'ready' : 'not_found')
    }
    checkCamera()
  }, [])

  const startCamera = useCallback(async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { width: 1280, height: 720 } })
      streamRef.current = stream
      if (videoRef.current) {
        videoRef.current.srcObject = stream
        await videoRef.current.play()
      }
      return true
    } catch (error) {
      let msg = 'Unable to access camera.'
      if (error.name === 'NotAllowedError' || error.name === 'PermissionDeniedError') msg = 'Camera access denied. Grant permissions and try again.'
      else if (error.name === 'NotFoundError') msg = 'No camera found. Connect a camera and try again.'
      else if (error.name === 'NotReadableError') msg = 'Camera is in use by another app.'
      toast.error(msg)
      return false
    }
  }, [])

  // Start camera when we reach the capture step
  useEffect(() => {
    if (step !== captureStepIndex || !studentUuid) return
    let cancelled = false
    const prepare = async () => {
      const ready = await startCamera()
      if (!cancelled && ready) startCapture()
    }
    prepare()
    return () => { cancelled = true }
  }, [step, studentUuid, startCamera])

  const createProfile = async (e) => {
    e.preventDefault()
    setLoading(true)
    try {
      const { data } = await api.post('/enrol/profile', { ...form, year_of_study: Number(form.year_of_study) })
      setStudentUuid(data.id)
      setStep(captureStepIndex)
      toast.success('Profile created')
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Something went wrong')
    } finally {
      setLoading(false)
    }
  }

  const startCapture = () => {
    if (captureActive) return
    captureStartTimeRef.current = Date.now()
    setCaptureActive(true)
    captureIntervalRef.current = setInterval(captureFrame, 800)
  }

  const stopCapture = () => {
    clearInterval(captureIntervalRef.current)
    setCaptureActive(false)
  }

  const captureFrame = useCallback(async () => {
    if (!videoRef.current || !canvasRef.current || !studentUuid || finalisingRef.current) return

    const elapsed = Date.now() - (captureStartTimeRef.current || Date.now())
    if (elapsed > MAX_CAPTURE_TIME) {
      toast.error('Capture timeout. Please try again.')
      stopCamera()
      setCaptureActive(false)
      clearInterval(captureIntervalRef.current)
      return
    }

    const ctx = canvasRef.current.getContext('2d')
    ctx.drawImage(videoRef.current, 0, 0, 640, 480)
    const image = canvasRef.current.toDataURL('image/jpeg', 0.85).split(',')[1]
    try {
      const { data } = await api.post(`/enrol/capture/${studentUuid}`, { image })
      if (!data) return

      setAccepted((prev) => [...prev.slice(-19), data.accepted])
      setFrameCount(data.frame_count ?? 0)
      setTotalRequired(data.total_required ?? TOTAL_FRAMES)
      if (data.next_pose) setNextPose(data.next_pose)

      if (data.accepted === false && data.reason) setLastRejectionReason(data.reason)
      else if (data.accepted === true) setLastRejectionReason(null)

      if (data.frame_count && data.frame_count >= (data.total_required ?? TOTAL_FRAMES) && !finalisingRef.current) {
        finalisingRef.current = true
        clearInterval(captureIntervalRef.current)
        setCaptureActive(false)
        finalise()
      }
    } catch (error) {
      toast.error(error.response?.data?.detail || error.message || 'Capture failed')
    }
  }, [studentUuid])

  const finalise = async () => {
    setLoading(true)
    try {
      const { data } = await api.post(`/enrol/finalise/${studentUuid}`)
      setResult(data)
      stopCamera()
      setStep(completeStepIndex)
      toast.success('Face registration complete!')
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Something went wrong')
    } finally {
      setLoading(false)
      finalisingRef.current = false
    }
  }

  const reset = () => {
    setStep(0)
    setFrameCount(0)
    setTotalRequired(TOTAL_FRAMES)
    setNextPose(POSE_HINTS[0])
    setAccepted([])
    if (!studentMode) setStudentUuid(null)
    setResult(null)
    setForm({ student_id: '', full_name: '', email: '', programme: '', year_of_study: 1 })
  }

  return (
    <div className="min-h-screen bg-background">
      <header className="flex h-16 items-center justify-between border-b border-border bg-white px-6">
        <button onClick={() => navigate(-1)} className="btn-secondary px-3">
          <ArrowLeft className="h-4 w-4" /> {t('common.back')}
        </button>
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-card bg-primary text-white">
            <Camera className="h-5 w-5" />
          </div>
          <div>
            <h1 className="font-bold tracking-tight">
              {studentMode ? t('enrolment.faceRegistration') : t('enrolment.studentEnrolment')}
            </h1>
            <p className="text-xs text-text-secondary">
              {studentMode ? `${t('enrolment.registeringFor')} ${user?.full_name || 'student'}` : t('enrolment.biometricCapture')}
            </p>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-5xl p-6">
        {/* Step indicator */}
        <div className="mb-8 flex items-center justify-center">
          {STEPS.map((label, i) => (
            <div key={label} className="flex items-center">
              <div className="flex flex-col items-center">
                <div className={`flex h-10 w-10 items-center justify-center rounded-full text-sm font-bold ${i < step ? 'bg-success text-white' : i === step ? 'bg-primary text-white' : 'bg-slate-200 text-text-secondary'}`}>
                  {i < step ? <CheckCircle2 className="h-5 w-5" /> : i + 1}
                </div>
                <p className={`mt-2 text-sm font-semibold ${i === step ? 'text-text-primary' : 'text-text-secondary'}`}>{label}</p>
              </div>
              {i < STEPS.length - 1 && <div className={`mx-4 h-0.5 w-28 ${i < step ? 'bg-success' : 'bg-border'}`} />}
            </div>
          ))}
        </div>

        {/* Step 0 (admin mode only): profile form */}
        {!studentMode && step === 0 && (
          <form onSubmit={createProfile} className="card mx-auto max-w-2xl p-6">
            <div className="mb-5 flex items-center gap-2"><User className="h-5 w-5 text-accent" /><h2 className="text-xl font-bold">{t('enrolment.studentProfile')}</h2></div>

            {cameraStatus === 'checking' && <div className="mb-5 rounded-card border border-blue-200 bg-blue-50 p-4 text-sm text-blue-900">{t('enrolment.cameraChecking')}</div>}
            {cameraStatus === 'ready'    && <div className="mb-5 rounded-card border border-green-200 bg-green-50 p-4 text-sm text-green-900">{t('enrolment.cameraReady')}</div>}
            {(cameraStatus === 'denied' || cameraStatus === 'not_found' || cameraStatus === 'error') && (
              <div className="mb-5 rounded-card border border-red-200 bg-red-50 p-4">
                <p className="text-sm font-semibold text-red-900">{t('enrolment.cameraUnavailable')}</p>
                <button type="button" onClick={requestCameraPermission} className="btn-secondary mt-3 w-full text-sm">{t('enrolment.tryAgain')}</button>
              </div>
            )}

            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {[
                ['student_id', t('enrolment.studentId'), 'text'],
                ['full_name', t('enrolment.fullName'), 'text'],
                ['email', t('enrolment.email'), 'email'],
                ['programme', t('enrolment.programme'), 'text'],
                ['year_of_study', t('enrolment.yearOfStudy'), 'number'],
              ].map(([key, label, type]) => (
                <label key={key} className={key === 'programme' ? 'md:col-span-2' : ''}>
                  <span className="mb-1.5 block text-sm font-semibold">{label}</span>
                  <input type={type} value={form[key]} onChange={(e) => setForm({...form,[key]:e.target.value})} required={key !== 'email'} className="input w-full" />
                </label>
              ))}
            </div>
            <button type="submit" disabled={loading || cameraStatus === 'denied' || cameraStatus === 'not_found'} className="btn-primary mt-5 w-full">
              {loading ? t('enrolment.creating') : t('enrolment.continueToCapture')}
            </button>
          </form>
        )}

        {/* Capture step */}
        {step === captureStepIndex && (
          <div className="space-y-5">
            <div className="relative overflow-hidden rounded-card border border-border bg-slate-950 shadow-card">
              <video ref={videoRef} className="aspect-video w-full object-cover" playsInline muted />
              <canvas ref={canvasRef} width={640} height={480} className="hidden" />
              <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
                <div className={`relative h-72 w-56 rounded-[45%] border-4 ${accepted.at(-1) === false ? 'border-danger shadow-[0_0_30px_rgba(220,38,38,0.55)]' : 'border-success shadow-[0_0_30px_rgba(5,150,105,0.55)]'}`}>
                  <div className="absolute left-3 right-3 top-1/2 h-0.5 bg-white/80 animate-scan" />
                </div>
              </div>
            </div>

            <div className="card p-5">
              <div className="mb-3 flex items-center justify-between">
                <div>
                  <h2 className="text-lg font-bold">{nextPose}</h2>
                  <p className="text-sm text-text-secondary">{t('enrolment.captureInstruction')}</p>
                </div>
                <Camera className="h-5 w-5 text-accent" />
              </div>

              {lastRejectionReason && (
                <div className="mb-4 rounded-card border border-yellow-200 bg-yellow-50 p-3 text-sm text-yellow-900">
                  <p className="font-semibold">⚠️ Last frame rejected:</p>
                  <p className="mt-1">{lastRejectionReason}</p>
                </div>
              )}

              <div className="mb-3 flex justify-between text-sm font-semibold text-text-secondary">
                <span>{t('enrolment.framesCaptured')}</span>
                <span>{frameCount} / {totalRequired}</span>
              </div>
              <div className="h-3 overflow-hidden rounded-full bg-slate-100">
                <div className="h-full rounded-full bg-accent transition-all" style={{ width: `${Math.min(100,(frameCount/totalRequired)*100)}%` }} />
              </div>
              <div className="mt-4 flex flex-wrap gap-1">
                {accepted.slice(-20).map((ok, i) => <span key={i} className={`h-3 w-3 rounded-full ${ok ? 'bg-success' : 'bg-danger'}`} />)}
              </div>
              {captureActive && <p className="mt-4 text-sm font-semibold text-accent">{t('enrolment.capturingFrames')}</p>}
              {captureActive && (
                <button
                  type="button"
                  onClick={() => { stopCapture(); stopCamera(); setStep(studentMode ? 0 : 0); setFrameCount(0); setAccepted([]); setLastRejectionReason(null) }}
                  className="btn-secondary mt-4 w-full text-sm"
                >
                  {t('enrolment.abort')}
                </button>
              )}
            </div>
          </div>
        )}

        {/* Complete step */}
        {step === completeStepIndex && result && (
          <div className="card mx-auto max-w-2xl p-8 text-center">
            <div className="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-full bg-emerald-50 text-success">
              <CheckCircle2 className="h-10 w-10" />
            </div>
            <h2 className="text-2xl font-bold tracking-tight">
              {studentMode ? t('enrolment.faceRegistered') : t('enrolment.enrolmentComplete')}
            </h2>
            <p className="mt-2 text-text-secondary">{result.message}</p>
            <div className="mt-6 rounded-card bg-slate-50 p-4 text-left">
              <Row label={t('enrolment.student')} value={result.full_name} />
              <Row label={t('enrolment.uuid')}    value={result.student_uuid} mono />
              <Row label={t('enrolment.framesUsed')} value={result.frames_used} />
            </div>
            <div className="mt-6 flex justify-center gap-3">
              {studentMode ? (
                <button onClick={() => navigate('/student')} className="btn-primary">{t('enrolment.backToPortal')}</button>
              ) : (
                <>
                  <button onClick={reset} className="btn-secondary">{t('enrolment.enrolAnother')}</button>
                  <button onClick={() => navigate(-1)} className="btn-primary">{t('common.done')}</button>
                </>
              )}
            </div>
          </div>
        )}
      </main>
    </div>
  )
}

function Row({ label, value, mono }) {
  return (
    <div className="flex justify-between border-b border-border py-2 last:border-0">
      <span className="text-text-secondary">{label}</span>
      <span className={mono ? 'font-mono text-xs font-semibold' : 'font-semibold'}>{value}</span>
    </div>
  )
}
