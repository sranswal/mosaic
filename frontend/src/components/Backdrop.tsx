/* Cognee-style backdrop: a faint grid with mosaic tiles (squares + triangles in orange/cream) drifting down and
   flickering in and out. Canvas, fixed behind everything, theme-aware, respects prefers-reduced-motion. */
import { useEffect, useRef } from 'react'

type Tile = { x: number; y: number; s: number; v: number; kind: 0 | 1 | 2; hue: number; a: number; ta: number; t: number; rot: number }

export default function Backdrop() {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const c = ref.current!
    const ctx = c.getContext('2d')!
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const GRID = 44
    let raf = 0, tiles: Tile[] = [], mx = 0.5, my = 0.5
    const isDark = () => getComputedStyle(document.documentElement).colorScheme.includes('dark')

    const resize = () => {
      c.width = window.innerWidth * devicePixelRatio; c.height = window.innerHeight * devicePixelRatio
      c.style.width = window.innerWidth + 'px'; c.style.height = window.innerHeight + 'px'
      const n = Math.round((window.innerWidth * window.innerHeight) / 20000)
      tiles = Array.from({ length: n }, spawn)
    }
    const spawn = (): Tile => {
      const col = Math.floor(Math.random() * (window.innerWidth / GRID))
      return { x: col * GRID, y: Math.random() * window.innerHeight, s: GRID, v: 10 + Math.random() * 22,
               kind: Math.random() < 0.55 ? 0 : Math.random() < 0.5 ? 1 : 2, hue: Math.random(),
               a: 0, ta: 0.3 + Math.random() * 0.6, t: Math.random() * 6, rot: Math.floor(Math.random() * 4) }
    }
    const palette = (dark: boolean, hue: number) =>
      hue < 0.5 ? (dark ? '255,140,26' : '234,122,30') : hue < 0.8 ? (dark ? '255,184,77' : '245,176,67') : (dark ? '243,230,208' : '120,90,60')

    let last = performance.now()
    const draw = (now: number) => {
      const dt = Math.min(0.05, (now - last) / 1000); last = now
      const dark = isDark()
      ctx.setTransform(devicePixelRatio, 0, 0, devicePixelRatio, 0, 0)
      ctx.clearRect(0, 0, window.innerWidth, window.innerHeight)
      // grid
      ctx.strokeStyle = dark ? 'rgba(255,255,255,0.045)' : 'rgba(40,25,5,0.06)'
      ctx.lineWidth = 1
      const ox = (mx - 0.5) * 12, oy = (my - 0.5) * 12
      ctx.beginPath()
      for (let x = (ox % GRID) - GRID; x < window.innerWidth + GRID; x += GRID) { ctx.moveTo(x + 0.5, 0); ctx.lineTo(x + 0.5, window.innerHeight) }
      for (let y = (oy % GRID) - GRID; y < window.innerHeight + GRID; y += GRID) { ctx.moveTo(0, y + 0.5); ctx.lineTo(window.innerWidth, y + 0.5) }
      ctx.stroke()
      // tiles
      for (const t of tiles) {
        t.t += dt
        if (!reduce) t.y += t.v * dt
        const life = Math.sin(t.t * 0.9)  // fade in/out
        t.a = Math.max(0, life) * t.ta
        if (t.y > window.innerHeight + GRID || t.t > 7) Object.assign(t, spawn(), { y: -GRID })
        const x = t.x + ox, y = Math.floor(t.y / GRID) * GRID + oy   // snap to grid rows like cognee
        ctx.fillStyle = `rgba(${palette(dark, t.hue)},${t.a})`
        ctx.beginPath()
        if (t.kind === 0) { ctx.rect(x + 1, y + 1, t.s - 2, t.s - 2) }
        else { // triangle in one of four orientations
          const p = [[x + 1, y + 1], [x + t.s - 1, y + 1], [x + t.s - 1, y + t.s - 1], [x + 1, y + t.s - 1]]
          const tri = [p[t.rot % 4], p[(t.rot + 1) % 4], p[(t.rot + 2) % 4]]
          ctx.moveTo(tri[0][0], tri[0][1]); ctx.lineTo(tri[1][0], tri[1][1]); ctx.lineTo(tri[2][0], tri[2][1]); ctx.closePath()
        }
        ctx.fill()
      }
      // vignette so content stays readable
      const g = ctx.createRadialGradient(window.innerWidth / 2, window.innerHeight * 0.35, 100, window.innerWidth / 2, window.innerHeight * 0.35, Math.max(window.innerWidth, window.innerHeight) * 0.9)
      g.addColorStop(0, dark ? 'rgba(7,7,7,0)' : 'rgba(251,247,241,0)'); g.addColorStop(1, dark ? 'rgba(7,7,7,0.6)' : 'rgba(251,247,241,0.7)')
      ctx.fillStyle = g; ctx.fillRect(0, 0, window.innerWidth, window.innerHeight)
      raf = requestAnimationFrame(draw)
    }
    const move = (e: MouseEvent) => { mx = e.clientX / window.innerWidth; my = e.clientY / window.innerHeight }
    resize(); window.addEventListener('resize', resize); window.addEventListener('mousemove', move)
    raf = requestAnimationFrame(draw)
    return () => { cancelAnimationFrame(raf); window.removeEventListener('resize', resize); window.removeEventListener('mousemove', move) }
  }, [])
  return <canvas ref={ref} className="backdrop" aria-hidden />
}
