'use client'

import { useState, useCallback, useRef } from 'react'
import { ChatMessage, SSEEvent, AgentStatus, AgentName } from './types'

function makeId() {
  return Math.random().toString(36).slice(2)
}

export function useChat() {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [isLoading, setIsLoading] = useState(false)
  const sessionIdRef = useRef<string | null>(null)
  const abortRef = useRef<AbortController | null>(null)

  const updateLastAssistantMsg = useCallback((updater: (msg: ChatMessage) => ChatMessage) => {
    setMessages(prev => {
      const copy = [...prev]
      for (let i = copy.length - 1; i >= 0; i--) {
        if (copy[i].role === 'assistant') {
          copy[i] = updater(copy[i])
          return copy
        }
      }
      return copy
    })
  }, [])

  const sendMessage = useCallback(async (prompt: string) => {
    if (isLoading) return

    // Add user message
    const userMsg: ChatMessage = {
      id: makeId(),
      role: 'user',
      content: prompt,
      isStreaming: false,
      isDocumentMode: false,
      agentStatuses: [],
    }

    // Add empty assistant message placeholder
    const assistantMsg: ChatMessage = {
      id: makeId(),
      role: 'assistant',
      content: '',
      isStreaming: true,
      isDocumentMode: false,
      agentStatuses: [],
    }

    setMessages(prev => [...prev, userMsg, assistantMsg])
    setIsLoading(true)

    abortRef.current = new AbortController()

    try {
      const response = await fetch('/api/chat', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'text/event-stream',
        },
        body: JSON.stringify({
          prompt,
          session_id: sessionIdRef.current,
        }),
        signal: abortRef.current.signal,
      })

      if (!response.ok || !response.body) {
        throw new Error(`HTTP ${response.status}`)
      }

      const reader = response.body.getReader()
      const decoder = new TextDecoder()
      let buf = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        buf += decoder.decode(value, { stream: true })
        const lines = buf.split('\n')
        buf = lines.pop() ?? ''

        for (const line of lines) {
          if (!line.startsWith('data: ')) continue
          const raw = line.slice(6).trim()
          if (!raw) continue

          let event: SSEEvent
          try {
            event = JSON.parse(raw)
          } catch {
            continue
          }

          handleEvent(event)
        }
      }
    } catch (err: any) {
      if (err.name !== 'AbortError') {
        updateLastAssistantMsg(msg => ({
          ...msg,
          error: err.message ?? 'Connection failed',
          isStreaming: false,
        }))
      }
    } finally {
      setIsLoading(false)
      updateLastAssistantMsg(msg => ({ ...msg, isStreaming: false }))
    }

    function handleEvent(event: SSEEvent) {
      switch (event.type) {
        case 'session':
          sessionIdRef.current = event.session_id ?? sessionIdRef.current
          break

        case 'agent_status':
          updateLastAssistantMsg(msg => {
            const statuses = msg.agentStatuses.map(s => ({ ...s, active: false }))
            const existing = statuses.findIndex(s => s.agent === event.agent)
            const newStatus: AgentStatus = {
              agent: event.agent as AgentName,
              message: event.message ?? '',
              active: true,
            }
            if (existing >= 0) statuses[existing] = newStatus
            else statuses.push(newStatus)
            return { ...msg, agentStatuses: statuses }
          })
          break

        case 'outline':
          updateLastAssistantMsg(msg => ({ ...msg, outline: event.sections, isDocumentMode: true }))
          break

        case 'section_start':
          updateLastAssistantMsg(msg => ({
            ...msg,
            sectionInfo: {
              title: event.title ?? '',
              index: event.index ?? 0,
              total: event.total ?? 0,
            },
          }))
          break

        case 'token':
          updateLastAssistantMsg(msg => ({
            ...msg,
            content: msg.content + (event.content ?? ''),
          }))
          break

        case 'complete':
          updateLastAssistantMsg(msg => ({
            ...msg,
            downloadUrl: event.download_url,
            isStreaming: false,
            agentStatuses: msg.agentStatuses.map(s => ({ ...s, active: false })),
          }))
          break

        case 'error':
          updateLastAssistantMsg(msg => ({
            ...msg,
            error: event.message ?? 'Unknown error',
            isStreaming: false,
          }))
          break

        case 'done':
          updateLastAssistantMsg(msg => ({ ...msg, isStreaming: false }))
          break
      }
    }
  }, [isLoading, updateLastAssistantMsg])

  const stopGeneration = useCallback(() => {
    abortRef.current?.abort()
    setIsLoading(false)
    updateLastAssistantMsg(msg => {
      const sessionId = sessionIdRef.current
      // Kick off a partial build on the server so the download URL works immediately.
      if (sessionId && msg.content && !msg.downloadUrl) {
        fetch(`/api/build-partial/${sessionId}`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ content: msg.content }),
        }).catch(() => {})
      }
      return {
        ...msg,
        isStreaming: false,
        downloadUrl: msg.downloadUrl ?? (sessionId ? `/api/download/${sessionId}` : undefined),
      }
    })
  }, [updateLastAssistantMsg])

  const newChat = useCallback(() => {
    sessionIdRef.current = null
    setMessages([])
    setIsLoading(false)
  }, [])

  return { messages, isLoading, sendMessage, stopGeneration, newChat }
}
