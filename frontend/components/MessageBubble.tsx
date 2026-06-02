'use client'

import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { ChatMessage } from '@/lib/types'
import AgentProgress from './AgentProgress'
import DownloadButton from './DownloadButton'
import clsx from 'clsx'
import { User, Bot, FileText } from 'lucide-react'

interface Props {
  message: ChatMessage
  onOpenPanel?: () => void
}

export default function MessageBubble({ message, onOpenPanel }: Props) {
  const isUser = message.role === 'user'

  if (isUser) {
    return (
      <div className="flex justify-end gap-2.5 mb-5">
        <div className="max-w-[85%] rounded-2xl rounded-tr-sm bg-claude-surface border border-claude-border px-4 py-3">
          <p className="text-claude-text text-sm whitespace-pre-wrap leading-relaxed">
            {message.content}
          </p>
        </div>
        <div className="flex-shrink-0 w-7 h-7 rounded-full bg-claude-accent flex items-center justify-center mt-1">
          <User size={14} className="text-white" />
        </div>
      </div>
    )
  }

  // Assistant message
  return (
    <div className="flex gap-2.5 mb-5">
      <div className="flex-shrink-0 w-7 h-7 rounded-full bg-gradient-to-br from-orange-400 to-pink-500 flex items-center justify-center mt-1">
        <Bot size={14} className="text-white" />
      </div>

      <div className="flex-1 min-w-0">
        {/* Agent progress — clicking reopens the document panel */}
        <div
          onClick={message.isDocumentMode && onOpenPanel ? onOpenPanel : undefined}
          className={clsx(message.isDocumentMode && onOpenPanel && 'cursor-pointer')}
        >
          <AgentProgress
            statuses={message.agentStatuses}
            outline={message.outline}
            sectionInfo={message.sectionInfo}
          />
        </div>

        {/* Error state */}
        {message.error && (
          <div className="rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-3 text-red-400 text-sm">
            {message.error}
          </div>
        )}

        {/* Document mode: content is in the right panel */}
        {message.isDocumentMode ? (
          <>
            {/* Clickable area — reopens the panel when clicked */}
            {onOpenPanel && (
              <button
                onClick={onOpenPanel}
                className="flex items-center gap-2 mt-1 px-3 py-1.5 rounded-lg text-xs text-claude-muted
                           hover:text-claude-text hover:bg-claude-surface border border-transparent
                           hover:border-claude-border transition-all duration-150 group"
              >
                <FileText size={12} className="text-claude-accent group-hover:text-claude-accent" />
                <span>
                  {message.isStreaming ? 'Generating document…' : 'View document →'}
                </span>
              </button>
            )}
            {message.downloadUrl && !message.isStreaming && (
              <DownloadButton downloadUrl={message.downloadUrl} />
            )}
          </>
        ) : (
          <>
            {/* Chat content — rendered as markdown */}
            {message.content && (
              <div
                className={clsx(
                  'prose prose-invert prose-sm max-w-none',
                  'prose-headings:text-claude-text prose-headings:font-semibold',
                  'prose-p:text-gray-300 prose-p:leading-relaxed',
                  'prose-code:text-pink-400 prose-code:bg-gray-800 prose-code:px-1 prose-code:py-0.5 prose-code:rounded prose-code:text-xs',
                  'prose-pre:bg-gray-900 prose-pre:border prose-pre:border-claude-border',
                  'prose-blockquote:border-claude-accent prose-blockquote:text-claude-muted',
                  'prose-strong:text-claude-text',
                  'prose-a:text-blue-400',
                  'prose-ul:text-gray-300 prose-ol:text-gray-300',
                  'prose-li:marker:text-claude-muted',
                  'prose-hr:border-claude-border',
                  'prose-table:text-gray-300',
                  'prose-th:border-claude-border prose-td:border-claude-border',
                )}
              >
                <ReactMarkdown remarkPlugins={[remarkGfm]}>
                  {message.content}
                </ReactMarkdown>
                {message.isStreaming && (
                  <span className="inline-block w-2 h-4 bg-claude-accent ml-0.5 animate-pulse rounded-sm" />
                )}
              </div>
            )}

            {message.downloadUrl && !message.isStreaming && (
              <DownloadButton downloadUrl={message.downloadUrl} />
            )}
          </>
        )}
      </div>
    </div>
  )
}
