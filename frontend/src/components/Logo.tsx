import { useState } from 'react'

/* Uses the real logo from /public when present (logo-mark.png preferred for the header, else logo.png);
   falls back to an inline SVG recreation of the mark. */
export default function Logo({ size = 30 }: { size?: number }) {
  const [src, setSrc] = useState<string | null>('/logo-mark.png')
  if (src) {
    return <img className="logo" src={src} width={size} height={size} alt="Mosaic"
                onError={() => setSrc(src === '/logo-mark.png' ? '/logo.png' : null)} />
  }
  return (
    <svg className="logo" width={size} height={size} viewBox="0 0 100 100" aria-label="Mosaic">
      <defs>
        <linearGradient id="mz-a" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#ffb84d" /><stop offset="1" stopColor="#ff8c1a" /></linearGradient>
        <linearGradient id="mz-b" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#ff8c1a" /><stop offset="1" stopColor="#d1621a" /></linearGradient>
        <linearGradient id="mz-c" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#f6ead6" /><stop offset="1" stopColor="#dcc7a4" /></linearGradient>
      </defs>
      <polygon points="6,6 44,44 6,58" fill="url(#mz-a)" />
      <polygon points="58,6 94,6 94,58 58,94" fill="url(#mz-b)" />
      <polygon points="18,52 54,32 54,72" fill="url(#mz-c)" />
      <polygon points="6,64 30,76 6,94" fill="url(#mz-a)" />
      <polygon points="62,60 94,60 94,94" fill="url(#mz-c)" />
    </svg>
  )
}
