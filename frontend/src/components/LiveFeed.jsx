import { useRef, useState } from 'react'
import { ScanFace, Wifi, WifiOff } from 'lucide-react'
import { useWebSocket } from '../hooks/useWebSocket'
import { toWebSocketUrl } from '../api/client'
import { useT } from '../i18n'

export default function LiveFeed({ sessionId, enabled = false }) {
  const canvasRef = useRef(null)
  const decodingRef = useRef(false)
  const pendingFrameRef = useRef(null)
  const [connected, setConnected] = useState(false)
  const [recognised, setRecognised] = useState([])
  const t = useT()

  const wsUrl = sessionId ? toWebSocketUrl(`/recognition/ws/stream/${sessionId}`) : null

  const drawFrame = async (blob) => {
    pendingFrameRef.current = blob
    if (decodingRef.current) return

    decodingRef.current = true
    try {
      while (pendingFrameRef.current) {
        const nextFrame = pendingFrameRef.current
        pendingFrameRef.current = null
        const canvas = canvasRef.current
        const ctx = canvas?.getContext('2d')
        if (!canvas || !ctx) continue

        if ('createImageBitmap' in window) {
          const bitmap = await createImageBitmap(nextFrame)
          ctx.drawImage(bitmap, 0, 0, canvas.width, canvas.height)
          bitmap.close?.()
        } else {
          const url = URL.createObjectURL(nextFrame)
          await new Promise((resolve, reject) => {
            const image = new Image()
            image.onload = () => {
              ctx.drawImage(image, 0, 0, canvas.width, canvas.height)
              URL.revokeObjectURL(url)
              resolve()
            }
            image.onerror = () => {
              URL.revokeObjectURL(url)
              reject(new Error('Unable to decode live feed frame'))
            }
            image.src = url
          })
        }
      }
    } catch {
      pendingFrameRef.current = null
    } finally {
      decodingRef.current = false
    }
  }

  useWebSocket(wsUrl, {
    enabled,
    onOpen: () => setConnected(true),
    onClose: () => setConnected(false),
    onMessage: (event) => {
      if (event.data instanceof Blob) {
        drawFrame(event.data)
        return
      }
      try {
        const payload = JSON.parse(event.data)
        if (payload.recognised) setRecognised(payload.recognised)
      } catch {}
    },
  })

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2 text-sm">
        {enabled && connected ? (
          <><Wifi className="h-4 w-4 text-success" /><span className="font-semibold text-success">{t('live.live')}</span></>
        ) : (
          <><WifiOff className="h-4 w-4 text-text-secondary" /><span className="font-semibold text-text-secondary">{enabled ? t('live.connecting') : t('live.idle')}</span></>
        )}
        {sessionId && <span className="ml-auto font-mono text-xs text-text-secondary">{sessionId.slice(0, 8)}</span>}
      </div>

      <div className="relative aspect-video overflow-hidden rounded-card bg-slate-950">
        {enabled ? (
          <canvas ref={canvasRef} width={1280} height={720} className="h-full w-full object-cover" />
        ) : (
          <div className="absolute inset-0 flex flex-col items-center justify-center text-slate-400">
            <ScanFace className="mb-3 h-10 w-10" />
            <p className="text-sm font-semibold">{t('live.startMsg')}</p>
          </div>
        )}
      </div>

      <div className="rounded-card border border-border bg-slate-50 p-3">
        <p className="mb-2 text-xs font-bold uppercase tracking-wide text-text-secondary">
          {recognised.length > 0
            ? `${recognised.length} student${recognised.length === 1 ? '' : 's'} recognised`
            : 'No students recognised yet'}
        </p>
        {recognised.length > 0 && (
          <div className="grid grid-cols-2 gap-1.5">
            {recognised.map((item) => (
              <div key={item.student_uuid} className="flex items-center gap-2 rounded-control bg-white px-3 py-2 text-sm shadow-sm">
                <span className="h-2 w-2 shrink-0 rounded-full bg-success" />
                <span className="min-w-0 flex-1 truncate font-semibold text-emerald-900">{item.name || item.student_uuid.slice(0, 8)}</span>
                <span className="shrink-0 rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-bold text-success">{(item.score * 100).toFixed(0)}%</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
