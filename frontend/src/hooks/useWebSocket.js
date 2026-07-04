import { useEffect, useRef, useCallback } from 'react'

export function useWebSocket(url, { onMessage, onOpen, onClose, enabled = true } = {}) {
  const wsRef = useRef(null)
  const retryRef = useRef(0)
  const timerRef = useRef(null)
  const shouldReconnectRef = useRef(false)
  const handlersRef = useRef({ onMessage, onOpen, onClose })

  useEffect(() => {
    handlersRef.current = { onMessage, onOpen, onClose }
  }, [onMessage, onOpen, onClose])

  const connect = useCallback(() => {
    if (!enabled || !url) return
    clearTimeout(timerRef.current)
    shouldReconnectRef.current = true
    const ws = new WebSocket(url)
    ws.binaryType = 'blob'
    wsRef.current = ws

    ws.onopen = () => {
      retryRef.current = 0
      handlersRef.current.onOpen?.()
    }

    ws.onmessage = (evt) => handlersRef.current.onMessage?.(evt)

    ws.onclose = () => {
      handlersRef.current.onClose?.()
      if (!shouldReconnectRef.current) return
      const delay = Math.min(30000, 500 * 2 ** retryRef.current)
      retryRef.current++
      timerRef.current = setTimeout(connect, delay)
    }

    ws.onerror = () => ws.close()
  }, [url, enabled])

  useEffect(() => {
    connect()
    return () => {
      shouldReconnectRef.current = false
      clearTimeout(timerRef.current)
      wsRef.current?.close()
    }
  }, [connect])

  const send = useCallback((data) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(data)
    }
  }, [])

  return { send }
}
