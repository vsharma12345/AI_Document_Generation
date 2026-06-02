'use client'

import { useState } from 'react'
import { ChevronDown } from 'lucide-react'
import { AgentStatus } from '@/lib/types'
import clsx from 'clsx'

const STEP_LABEL: Record<string, string> = {
  ContextAgent:    'Analyzed request',
  ResearchAgent:   'Built document outline',
  WriterAgent:     'Writing content',
  EditorAgent:     'Editing & polishing',
  FormatterAgent:  'Formatting document',
  RefinementAgent: 'Refining sections',
}

const STEP_ACTIVE_LABEL: Record<string, string> = {
  ContextAgent:    'Analyzing request…',
  ResearchAgent:   'Building outline…',
  WriterAgent:     'Writing content…',
  EditorAgent:     'Polishing document…',
  FormatterAgent:  'Formatting document…',
  RefinementAgent: 'Refining sections…',
}

interface Props {
  statuses: AgentStatus[]
  outline?: string[]
  sectionInfo?: { title: string; index: number; total: number }
}

export default function AgentProgress({ statuses, outline, sectionInfo }: Props) {
  const [open, setOpen] = useState(true)

  if (statuses.length === 0) return null

  const active = statuses.find(s => s.active)
  const isDone  = !active

  const headerLabel = active
    ? (STEP_ACTIVE_LABEL[active.agent] ?? active.message)
    : 'Document ready'

  return (
    <div className="mb-4 rounded-xl border border-claude-border overflow-hidden text-sm select-none">
      {/* ── Header (always visible, click to toggle) ── */}
      <button
        onClick={() => setOpen(o => !o)}
        className="w-full flex items-center gap-2.5 px-3.5 py-2.5 bg-claude-surface/60 hover:bg-claude-surface/90 transition-colors text-left"
      >
        {/* Status indicator */}
        {isDone ? (
          <span className="w-4 h-4 rounded-full bg-green-500/20 flex items-center justify-center text-green-400 text-[11px] shrink-0">
            ✓
          </span>
        ) : (
          <span className="flex gap-[3px] items-center shrink-0 py-px">
            {[0, 1, 2].map(i => (
              <span
                key={i}
                className="w-1.5 h-1.5 rounded-full bg-claude-accent animate-bounce"
                style={{ animationDelay: `${i * 0.13}s` }}
              />
            ))}
          </span>
        )}

        {/* Label */}
        <span className={clsx('font-medium text-sm truncate', isDone ? 'text-claude-muted' : 'text-claude-text')}>
          {headerLabel}
        </span>

        {/* Chevron */}
        <ChevronDown
          size={13}
          className={clsx(
            'ml-auto shrink-0 text-claude-muted/50 transition-transform duration-200',
            open && 'rotate-180'
          )}
        />
      </button>

      {/* ── Expandable detail ── */}
      {open && (
        <div className="px-4 py-3 space-y-1 border-t border-claude-border/40 bg-claude-bg/30">
          {/* Pipeline steps */}
          {statuses.map(s => (
            <div key={s.agent} className="flex items-center gap-2.5 py-[3px]">
              <span className="w-3.5 text-center shrink-0">
                {s.active
                  ? <span className="text-claude-accent text-xs">›</span>
                  : <span className="text-green-500/60 text-[11px]">✓</span>
                }
              </span>
              <span className={clsx('text-xs', s.active ? 'text-claude-text font-medium' : 'text-claude-muted')}>
                {s.active ? (STEP_ACTIVE_LABEL[s.agent] ?? s.agent) : (STEP_LABEL[s.agent] ?? s.agent)}
              </span>
            </div>
          ))}

          {/* Document outline */}
          {outline && outline.length > 0 && (
            <div className="mt-2.5 pt-2.5 border-t border-claude-border/30">
              <p className="text-[10px] font-semibold text-claude-muted uppercase tracking-widest mb-2 pl-6">
                Sections
              </p>
              {outline.map((section, i) => {
                const isCurrent  = !isDone && sectionInfo?.index === i
                const isWritten  = isDone || (sectionInfo != null && sectionInfo.index > i)
                return (
                  <div
                    key={i}
                    className={clsx(
                      'flex items-center gap-2 text-xs py-[3px] pl-6',
                      isCurrent  ? 'text-claude-accent'    :
                      isWritten  ? 'text-claude-muted/40'  :
                                   'text-claude-muted/70'
                    )}
                  >
                    <span className="w-4 text-right shrink-0 opacity-50">{i + 1}.</span>
                    <span className="truncate">{section}</span>
                    {isWritten  && <span className="ml-auto shrink-0 text-green-500/50 text-[10px]">✓</span>}
                    {isCurrent  && <span className="ml-auto shrink-0 text-claude-accent text-[10px] animate-pulse">writing…</span>}
                  </div>
                )
              })}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
