'use client'

import { useState, useRef, useEffect, useCallback, KeyboardEvent } from 'react'
import { Send, Square, PlusCircle, FileText } from 'lucide-react'
import clsx from 'clsx'
import MessageBubble from './MessageBubble'
import DocumentPanel from './DocumentPanel'
import { useChat } from '@/lib/useChat'

const SUGGESTION_PROMPTS = [
  'Write a comprehensive 40-page report on Artificial Intelligence in Healthcare',
  'Create a detailed technical document about Microservices Architecture',
  'Generate a thorough business plan for a SaaS startup',
  'Write a complete guide on Climate Change: Causes, Effects, and Solutions',
]

const MIN_CHAT_WIDTH  = 260
const MAX_CHAT_WIDTH  = 600
const DEFAULT_CHAT_WIDTH = 380

export default function ChatInterface() {
  const { messages, isLoading, sendMessage, stopGeneration, newChat } = useChat()
  const [input, setInput] = useState('')
  const [closedDocId, setClosedDocId]   = useState<string | null>(null)
  const [chatWidth, setChatWidth]       = useState(DEFAULT_CHAT_WIDTH)
  const [isDragging, setIsDragging]     = useState(false)
  const dragStartX   = useRef(0)
  const dragStartW   = useRef(0)
  const messagesEndRef      = useRef<HTMLDivElement>(null)
  const messagesScrollRef   = useRef<HTMLDivElement>(null)
  const textareaRef         = useRef<HTMLTextAreaElement>(null)
  const userScrolledUpRef   = useRef(false)
  const isEmptyChat = messages.length === 0

  const latestDocMsg = [...messages]
    .reverse()
    .find(m => m.role === 'assistant' && m.isDocumentMode)

  const showDocPanel = !!latestDocMsg && latestDocMsg.id !== closedDocId

  // ── Drag-to-resize logic ────────────────────────────────────────────────
  const onDragStart = useCallback((e: React.MouseEvent) => {
    e.preventDefault()
    setIsDragging(true)
    dragStartX.current = e.clientX
    dragStartW.current = chatWidth
  }, [chatWidth])

  useEffect(() => {
    if (!isDragging) return

    const onMouseMove = (e: MouseEvent) => {
      const delta    = e.clientX - dragStartX.current
      const newWidth = Math.min(Math.max(dragStartW.current + delta, MIN_CHAT_WIDTH), MAX_CHAT_WIDTH)
      setChatWidth(newWidth)
    }
    const onMouseUp = () => setIsDragging(false)

    window.addEventListener('mousemove', onMouseMove)
    window.addEventListener('mouseup',   onMouseUp)
    return () => {
      window.removeEventListener('mousemove', onMouseMove)
      window.removeEventListener('mouseup',   onMouseUp)
    }
  }, [isDragging])

  // ── Smart auto-scroll ───────────────────────────────────────────────────
  // Track whether the user has scrolled away from the bottom.
  const handleMessagesScroll = useCallback(() => {
    const el = messagesScrollRef.current
    if (!el) return
    // Consider "at bottom" if within 80px of the bottom edge
    const atBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 80
    userScrolledUpRef.current = !atBottom
  }, [])

  // Auto-scroll only when the user hasn't manually scrolled up.
  useEffect(() => {
    if (!userScrolledUpRef.current) {
      messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
    }
  }, [messages])

  useEffect(() => {
    const ta = textareaRef.current
    if (!ta) return
    ta.style.height = 'auto'
    ta.style.height = `${Math.min(ta.scrollHeight, 200)}px`
  }, [input])

  const handleSend = () => {
    const trimmed = input.trim()
    if (!trimmed || isLoading) return
    setInput('')
    // Reset so we scroll down to show the new message and loading state
    userScrolledUpRef.current = false
    sendMessage(trimmed)
  }

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  return (
    <div
      className={clsx(
        'flex h-screen bg-claude-bg text-claude-text overflow-hidden',
        isDragging && 'select-none cursor-col-resize'
      )}
    >
      {/* ── Left: Chat panel ── */}
      <div
        style={showDocPanel ? { width: chatWidth, minWidth: chatWidth, maxWidth: chatWidth } : undefined}
        className={clsx(
          'flex flex-col overflow-hidden shrink-0 transition-[border] duration-150',
          showDocPanel ? 'border-r border-claude-border' : 'flex-1'
        )}
      >
        {/* Header */}
        <header className="shrink-0 flex items-center justify-between px-5 py-3.5 border-b border-claude-border bg-claude-sidebar">
          <div className="flex items-center gap-2">
            <FileText size={18} className="text-claude-accent" />
            <h1 className="font-semibold text-sm text-claude-text">Long Content Bot</h1>
            <span className="text-[11px] text-claude-muted bg-claude-surface px-2 py-0.5 rounded-full">
              40+ pages
            </span>
          </div>
          <button
            onClick={newChat}
            className="flex items-center gap-1.5 text-xs text-claude-muted hover:text-claude-text transition-colors px-2.5 py-1.5 rounded-lg hover:bg-claude-surface"
          >
            <PlusCircle size={13} />
            New chat
          </button>
        </header>

        {/* Messages */}
        <div
          ref={messagesScrollRef}
          onScroll={handleMessagesScroll}
          className="flex-1 overflow-y-auto"
        >
          <div className={clsx('px-4 py-6', showDocPanel ? 'max-w-full' : 'max-w-3xl mx-auto')}>
            {isEmptyChat ? (
              <div className="flex flex-col items-center justify-center min-h-[60vh] text-center px-4">
                <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-orange-400 to-pink-500 flex items-center justify-center mb-5 shadow-xl shadow-orange-500/20">
                  <FileText size={28} className="text-white" />
                </div>
                <h2 className="text-xl font-bold text-claude-text mb-2">AI Document Generator</h2>
                <p className="text-claude-muted text-sm max-w-xs mb-8 leading-relaxed">
                  Generate 40+ page professional documents from a single prompt.
                </p>
                <div className="flex flex-col gap-2.5 w-full">
                  {SUGGESTION_PROMPTS.map((p, i) => (
                    <button
                      key={i}
                      onClick={() => { setInput(p); textareaRef.current?.focus() }}
                      className="text-left text-xs text-claude-muted border border-claude-border rounded-xl px-3.5 py-2.5
                                 hover:border-claude-accent/50 hover:text-claude-text hover:bg-claude-surface
                                 transition-all duration-200 leading-relaxed"
                    >
                      {p}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              <>
                {messages.map(msg => (
                  <MessageBubble
                    key={msg.id}
                    message={msg}
                    onOpenPanel={msg.isDocumentMode ? () => setClosedDocId(null) : undefined}
                  />
                ))}
              </>
            )}
            <div ref={messagesEndRef} />
          </div>
        </div>

        {/* Input */}
        <div className="shrink-0 border-t border-claude-border bg-claude-sidebar px-4 py-3">
          <div className="relative flex items-end gap-3 bg-claude-surface border border-claude-border rounded-xl px-3.5 py-2.5
                          focus-within:border-claude-accent/60 transition-colors">
            <textarea
              ref={textareaRef}
              value={input}
              onChange={e => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Describe the document you want…"
              rows={1}
              disabled={isLoading}
              className="flex-1 bg-transparent resize-none outline-none text-claude-text placeholder-claude-muted
                         text-sm leading-relaxed max-h-[150px] disabled:opacity-50"
            />
            <div className="flex items-center gap-2 flex-shrink-0">
              {isLoading ? (
                <button
                  onClick={stopGeneration}
                  className="w-7 h-7 rounded-lg bg-red-500/20 hover:bg-red-500/30 border border-red-500/40
                             flex items-center justify-center text-red-400 transition-colors"
                >
                  <Square size={12} fill="currentColor" />
                </button>
              ) : (
                <button
                  onClick={handleSend}
                  disabled={!input.trim()}
                  className={clsx(
                    'w-7 h-7 rounded-lg flex items-center justify-center transition-all duration-200',
                    input.trim()
                      ? 'bg-claude-accent hover:bg-claude-accent-hover text-white shadow-md shadow-claude-accent/20'
                      : 'bg-claude-border text-claude-muted cursor-not-allowed'
                  )}
                >
                  <Send size={12} />
                </button>
              )}
            </div>
          </div>
          <p className="text-center text-[10px] text-claude-muted mt-1.5 opacity-50">
            Enter to send · Shift+Enter for new line
          </p>
        </div>
      </div>

      {/* ── Drag handle ── */}
      {showDocPanel && (
        <div
          onMouseDown={onDragStart}
          className={clsx(
            'relative shrink-0 w-[5px] cursor-col-resize group z-20',
            'flex items-center justify-center',
            'bg-claude-border hover:bg-claude-accent/40 transition-colors duration-150',
            isDragging && 'bg-claude-accent/60'
          )}
          title="Drag to resize"
        >
          {/* Visible grip dots */}
          <div className="flex flex-col gap-[3px] opacity-40 group-hover:opacity-80 transition-opacity">
            {[0,1,2,3,4].map(i => (
              <div key={i} className="w-[3px] h-[3px] rounded-full bg-claude-muted" />
            ))}
          </div>
        </div>
      )}

      {/* ── Right: Document panel ── */}
      {showDocPanel && latestDocMsg && (
        <div className="flex-1 overflow-hidden">
          <DocumentPanel
            message={latestDocMsg}
            onClose={() => setClosedDocId(latestDocMsg.id)}
          />
        </div>
      )}
    </div>
  )
}
