export type AgentName =
  | 'ContextAgent'
  | 'ResearchAgent'
  | 'WriterAgent'
  | 'EditorAgent'
  | 'FormatterAgent'
  | 'RefinementAgent'

export interface SSEEvent {
  type:
    | 'session'
    | 'agent_status'
    | 'context_ready'
    | 'outline'
    | 'section_start'
    | 'token'
    | 'section_end'
    | 'complete'
    | 'error'
    | 'done'
  // session
  session_id?: string
  // agent_status
  agent?: AgentName
  message?: string
  // context_ready
  intent?: 'new_doc' | 'refinement'
  topic?: string
  tone?: string
  target_pages?: number
  // outline
  sections?: string[]
  // section_start / section_end
  title?: string
  index?: number
  total?: number
  // token
  content?: string
  // complete
  download_url?: string
  // error
}

export interface AgentStatus {
  agent: AgentName
  message: string
  active: boolean
}

export type MessageRole = 'user' | 'assistant'

export interface ChatMessage {
  id: string
  role: MessageRole
  content: string          // accumulated text for assistant
  isStreaming: boolean
  isDocumentMode: boolean  // true when this message is a document generation response
  downloadUrl?: string
  agentStatuses: AgentStatus[]
  outline?: string[]
  sectionInfo?: { title: string; index: number; total: number }
  error?: string
}
