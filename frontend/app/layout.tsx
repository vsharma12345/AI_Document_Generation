import type { Metadata } from 'next'
import './globals.css'

export const metadata: Metadata = {
  title: 'Long Content Bot — AI Document Generator',
  description: 'Generate 40+ page professional documents with AI, streamed live.',
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark">
      <body className="antialiased">{children}</body>
    </html>
  )
}
