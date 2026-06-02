'use client'

import { Download } from 'lucide-react'

interface Props {
  downloadUrl: string
}

export default function DownloadButton({ downloadUrl }: Props) {
  return (
    <a
      href={downloadUrl}
      download
      className="inline-flex items-center gap-2 mt-4 px-4 py-2 rounded-lg
                 bg-claude-accent hover:bg-claude-accent-hover text-white text-sm font-medium
                 transition-colors duration-200 shadow-lg shadow-claude-accent/20"
    >
      <Download size={16} />
      Download .docx
    </a>
  )
}
