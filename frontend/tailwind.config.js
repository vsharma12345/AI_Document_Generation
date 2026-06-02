/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    './pages/**/*.{js,ts,jsx,tsx,mdx}',
    './components/**/*.{js,ts,jsx,tsx,mdx}',
    './app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      colors: {
        claude: {
          bg: '#1a1a1a',
          sidebar: '#111111',
          surface: '#2a2a2a',
          border: '#3a3a3a',
          accent: '#cc785c',
          'accent-hover': '#b5694e',
          text: '#ececec',
          muted: '#8c8c8c',
          user: '#2a2a2a',
          assistant: 'transparent',
        },
      },
      typography: {
        invert: {
          css: {
            '--tw-prose-body': '#d1d5db',
            '--tw-prose-headings': '#f3f4f6',
            '--tw-prose-code': '#f472b6',
            '--tw-prose-pre-bg': '#1f2937',
          },
        },
      },
    },
  },
  plugins: [],
}
