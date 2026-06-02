'use client'

import { useMemo, useState, useCallback } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { ChatMessage } from '@/lib/types'
import { Download, X, FileText, Loader } from 'lucide-react'

interface Props {
  message: ChatMessage
  onClose?: () => void
}

// Target word count per visual page (≈ A4 page of prose)
const WORDS_PER_PAGE = 400

// Split a chunk at paragraph boundaries whenever it exceeds WORDS_PER_PAGE
function splitByParagraphs(chunk: string): string[] {
  const paras = chunk.split(/\n{2,}/).filter(p => p.trim())
  const result: string[] = []
  let bucket: string[] = []
  let wc = 0

  for (const para of paras) {
    const pw = para.trim().split(/\s+/).length
    if (wc > 0 && wc + pw > WORDS_PER_PAGE) {
      result.push(bucket.join('\n\n'))
      bucket = [para]
      wc = pw
    } else {
      bucket.push(para)
      wc += pw
    }
  }
  if (bucket.length) result.push(bucket.join('\n\n'))
  return result.filter(Boolean)
}

// Main splitter:
//  1. Hard break at --- markers
//  2. New page at any H1 or H2 heading  (# or ##, but NOT ###)
//  3. If any resulting page is too long, further split by paragraph word-count
//  4. If the whole document is one chunk (no headings), split by paragraphs directly
function splitIntoPages(content: string): string[] {
  const lines = content.split('\n')
  const chunks: string[] = []
  let current: string[] = []

  for (const line of lines) {
    const trimmed = line.trim()

    if (trimmed === '---') {
      if (current.some(l => l.trim())) {
        chunks.push(current.join('\n').trim())
        current = []
      }
    } else if (/^#{1,2} /.test(line) && current.some(l => l.trim())) {
      // H1 or H2 heading starts a new section
      chunks.push(current.join('\n').trim())
      current = [line]
    } else {
      current.push(line)
    }
  }
  if (current.some(l => l.trim())) chunks.push(current.join('\n').trim())

  const headingChunks = chunks.filter(Boolean)

  // Fallback: no headings found but content is long → split by paragraph/word-count
  if (headingChunks.length <= 1) {
    const totalWords = content.trim().split(/\s+/).length
    if (totalWords > WORDS_PER_PAGE) {
      return splitByParagraphs(content)
    }
    return headingChunks
  }

  // Further split any chunk that is individually too long
  return headingChunks.flatMap(chunk => {
    const wc = chunk.trim().split(/\s+/).length
    return wc > WORDS_PER_PAGE * 1.8 ? splitByParagraphs(chunk) : [chunk]
  })
}

const mdComponents: React.ComponentProps<typeof ReactMarkdown>['components'] = {
  h1: ({ children }) => (
    <h1 className="text-[26px] font-bold text-gray-900 mt-8 mb-5 pb-3 border-b-2 border-gray-200 first:mt-0 leading-tight">
      {children}
    </h1>
  ),
  h2: ({ children }) => (
    <h2 className="text-xl font-bold text-gray-800 mt-8 mb-3 leading-snug">
      {children}
    </h2>
  ),
  h3: ({ children }) => (
    <h3 className="text-base font-semibold text-gray-700 mt-5 mb-2">
      {children}
    </h3>
  ),
  h4: ({ children }) => (
    <h4 className="text-sm font-semibold text-gray-600 mt-4 mb-1.5 uppercase tracking-wide">
      {children}
    </h4>
  ),
  p: ({ children }) => (
    <p className="text-gray-700 leading-7 mb-4 text-[15px] text-justify">
      {children}
    </p>
  ),
  table: ({ children }) => (
    <div className="my-6 overflow-x-auto rounded-lg border border-gray-200 shadow-sm">
      <table className="w-full text-sm border-collapse">{children}</table>
    </div>
  ),
  thead: ({ children }) => (
    <thead className="bg-[#1e3a5f] text-white">{children}</thead>
  ),
  tbody: ({ children }) => (
    <tbody className="divide-y divide-gray-100">{children}</tbody>
  ),
  th: ({ children }) => (
    <th className="px-4 py-3 text-left font-semibold text-[13px] text-white">
      {children}
    </th>
  ),
  td: ({ children }) => (
    <td className="px-4 py-3 text-gray-700 text-[14px]">
      {children}
    </td>
  ),
  tr: ({ children }) => (
    <tr className="even:bg-blue-50/30 hover:bg-blue-50/50 transition-colors">
      {children}
    </tr>
  ),
  blockquote: ({ children }) => (
    <div className="my-5 pl-4 py-3 pr-5 border-l-4 border-[#2e6db4] bg-[#ebf4ff] rounded-r-lg text-[#1e4d8c] text-[14px] leading-relaxed">
      {children}
    </div>
  ),
  ul: ({ children }) => (
    <ul className="list-disc list-outside pl-6 mb-4 space-y-1.5 text-gray-700 text-[15px]">
      {children}
    </ul>
  ),
  ol: ({ children }) => (
    <ol className="list-decimal list-outside pl-6 mb-4 space-y-1.5 text-gray-700 text-[15px]">
      {children}
    </ol>
  ),
  li: ({ children }) => (
    <li className="leading-7">{children}</li>
  ),
  strong: ({ children }) => (
    <strong className="font-semibold text-gray-900">{children}</strong>
  ),
  em: ({ children }) => (
    <em className="italic text-gray-600">{children}</em>
  ),
  hr: () => null, // hr marks page breaks — we consume them as page splits, not visually
  code: ({ children, className }) => {
    if (className?.includes('language-')) {
      return (
        <pre className="bg-gray-50 border border-gray-200 rounded-lg px-5 py-4 my-4 overflow-x-auto">
          <code className="text-[13px] text-gray-800 font-mono leading-relaxed">
            {children}
          </code>
        </pre>
      )
    }
    return (
      <code className="bg-gray-100 text-blue-700 px-1.5 py-0.5 rounded text-[13px] font-mono">
        {children}
      </code>
    )
  },
  a: ({ href, children }) => (
    <a href={href} className="text-blue-600 underline underline-offset-2 hover:text-blue-800 transition-colors">
      {children}
    </a>
  ),
}

function extractTitle(content: string): string {
  const m = content.match(/^# +(.+)/m)
  return m ? m[1].trim() : 'Document'
}

type DlState = 'idle' | 'loading' | 'not_ready' | 'error'

async function fetchAndDownload(url: string, filename: string, maxRetries = 8, retryDelayMs = 3000): Promise<void> {
  for (let attempt = 0; attempt < maxRetries; attempt++) {
    const res = await fetch(url)
    if (res.ok) {
      const blob = await res.blob()
      const blobUrl = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = blobUrl
      link.download = filename
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
      URL.revokeObjectURL(blobUrl)
      return
    }
    if (res.status !== 404) throw new Error('download_failed')
    // 404 means the partial build hasn't finished yet — wait and retry
    if (attempt < maxRetries - 1) {
      await new Promise(r => setTimeout(r, retryDelayMs))
    }
  }
  throw Object.assign(new Error('not_ready'), { code: 'not_ready' })
}

export default function DocumentPanel({ message, onClose }: Props) {
  const [dlState, setDlState] = useState<DlState>('idle')

  const handleDownload = useCallback(async () => {
    if (!message.downloadUrl || dlState === 'loading') return
    const title = extractTitle(message.content)
    const filename = `${title.replace(/[\\/:*?"<>|,]/g, ' ').trim().replace(/\s+/g, '_').split('_').map(w => w ? w[0].toUpperCase() + w.slice(1) : w).join('_')}.docx`
    setDlState('loading')
    try {
      await fetchAndDownload(message.downloadUrl, filename)
      setDlState('idle')
    } catch (e: any) {
      const state: DlState = e.code === 'not_ready' ? 'not_ready' : 'error'
      setDlState(state)
      setTimeout(() => setDlState('idle'), 5000)
    }
  }, [message.downloadUrl, message.content, dlState])

  const pages = useMemo(() => {
    if (!message.content) return []
    return splitIntoPages(message.content)
  }, [message.content])

  const totalPages = pages.length || 1
  const docTitle = useMemo(() => extractTitle(message.content), [message.content])

  return (
    <div className="flex flex-col h-full min-h-0 bg-gray-300">
      {/* ── Header ── */}
      <div className="flex items-center justify-between px-5 py-2.5 border-b border-gray-400/40 bg-gray-200 shrink-0">
        <div className="flex items-center gap-3">
          <FileText size={15} className="text-[#1e4d8c]" />
          <span className="text-sm font-semibold text-gray-700">Document</span>
          {message.isStreaming && (
            <span className="flex gap-[3px] items-center">
              {[0, 1, 2].map(i => (
                <span
                  key={i}
                  className="w-1.5 h-1.5 rounded-full bg-blue-500 animate-bounce"
                  style={{ animationDelay: `${i * 0.13}s` }}
                />
              ))}
            </span>
          )}
          {!message.isStreaming && totalPages > 0 && (
            <span className="text-[11px] text-gray-500 bg-gray-300 px-2 py-0.5 rounded-full">
              {totalPages} page{totalPages !== 1 ? 's' : ''}
            </span>
          )}
        </div>
        <div className="flex items-center gap-2">
          {/* Download button — always visible */}
          {message.downloadUrl ? (
            <button
              onClick={handleDownload}
              disabled={dlState === 'loading'}
              title={
                dlState === 'not_ready'
                  ? 'Document is still being prepared — try again in a moment'
                  : dlState === 'error'
                  ? 'Download failed — try again'
                  : 'Download DOCX'
              }
              className={`flex items-center gap-1.5 text-xs font-medium px-3 py-1.5 rounded-lg transition-colors shadow-sm
                ${dlState === 'not_ready'
                  ? 'bg-amber-500 hover:bg-amber-600 text-white'
                  : dlState === 'error'
                  ? 'bg-red-500 hover:bg-red-600 text-white'
                  : 'bg-[#1e4d8c] hover:bg-[#1e3a5f] active:bg-[#142c5c] text-white disabled:opacity-60 disabled:cursor-not-allowed'
                }`}
            >
              {dlState === 'loading'
                ? <Loader size={13} className="animate-spin" />
                : <Download size={13} />
              }
              {dlState === 'loading'  ? 'Downloading…'
               : dlState === 'not_ready' ? 'Not ready yet…'
               : dlState === 'error'     ? 'Failed — retry'
               : 'Download DOCX'}
            </button>
          ) : (
            <span
              title="DOCX will be ready when generation completes"
              className="flex items-center gap-1.5 text-xs font-medium
                         bg-gray-100 text-gray-400 px-3 py-1.5 rounded-lg
                         border border-gray-200 cursor-not-allowed select-none"
            >
              <Download size={13} />
              {message.isStreaming ? 'Preparing…' : 'Download DOCX'}
            </span>
          )}

          {onClose && (
            <button
              onClick={onClose}
              title="Close document panel"
              className="p-1.5 rounded-lg text-gray-500 hover:text-gray-700 hover:bg-gray-300 transition-colors"
            >
              <X size={15} />
            </button>
          )}
        </div>
      </div>

      {/* ── Pages ── */}
      <div className="flex-1 min-h-0 overflow-y-auto py-8 px-4">
        <div className="flex flex-col items-center gap-8">

          {pages.length === 0 && message.isStreaming && (
            // Empty state while first content arrives
            <div
              className="bg-white shadow-[0_4px_24px_rgba(0,0,0,0.15)] rounded-sm w-full"
              style={{ maxWidth: 794, minHeight: 400, padding: '56px clamp(24px,8%,80px)' }}
            >
              <div className="flex items-center gap-2 text-gray-400 text-sm">
                <span className="inline-block w-2 h-5 bg-blue-400 animate-pulse rounded-sm" />
                Generating…
              </div>
            </div>
          )}

          {pages.map((pageContent, i) => (
            <div key={i} className="w-full" style={{ maxWidth: 794 }}>
              {/* Page card */}
              <div
                className="bg-white shadow-[0_4px_24px_rgba(0,0,0,0.15)] rounded-sm relative"
                style={{
                  minHeight: 1123,
                  padding: '56px clamp(24px,8%,80px) 72px',
                }}
              >
                {/* Header bar mirroring the DOCX header */}
                <div className="absolute top-0 left-0 right-0 flex justify-end items-center px-8 py-3 border-b border-gray-100">
                  <span className="text-[10px] text-gray-300 italic truncate max-w-[60%]">
                    {docTitle}
                  </span>
                </div>

                <div className="mt-4">
                  <ReactMarkdown remarkPlugins={[remarkGfm]} components={mdComponents}>
                    {pageContent}
                  </ReactMarkdown>
                </div>

                {/* Streaming cursor on the last page */}
                {message.isStreaming && i === pages.length - 1 && (
                  <span className="inline-block w-2 h-5 bg-blue-500 animate-pulse rounded-sm ml-0.5 align-middle" />
                )}

                {/* Footer bar mirroring the DOCX footer */}
                <div className="absolute bottom-0 left-0 right-0 flex justify-center items-center px-8 py-3 border-t border-gray-100">
                  <span className="text-[10px] text-gray-300">
                    {i + 1} / {totalPages}
                  </span>
                </div>
              </div>
            </div>
          ))}

        </div>
      </div>
    </div>
  )
}
