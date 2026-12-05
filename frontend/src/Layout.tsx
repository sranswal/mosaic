import { Link, Outlet, useLocation, useNavigate } from 'react-router-dom'
import Backdrop from './components/Backdrop'
import ChatDock from './components/ChatDock'
import Logo from './components/Logo'
import { readJob, resetSession, useJD } from './jd'
import { useTheme } from './theme'

export default function Layout() {
  const { pathname } = useLocation()
  const nav = useNavigate()
  // logo = start over: forget the job/JD and land on the fresh dashboard
  const home = (e: React.MouseEvent) => { e.preventDefault(); resetSession(); nav(`/?fresh=${Date.now()}`) }
  const [jd] = useJD()
  const [, setTheme, isDark] = useTheme()
  const job = readJob()
  const title = job ? `${job.job_id} · ${job.title}` : jd.split('\n').find(l => l.trim())?.trim().slice(0, 48)
  return (
    <div className="app">
      <Backdrop />
      <header className="topbar">
        <a href="/" onClick={home} className="brand"><Logo size={34} /><span className="wordmark">Mosaic</span></a>
        <nav>
          <Link to="/" className={pathname === '/' ? 'active' : ''}>Candidates</Link>
          {pathname.startsWith('/c/') && <>
            <span className="active">Profile</span>
            {title && <span className="crumb" title={jd}>matching against {title}</span>}
          </>}
          {/* <a href="https://www.cognee.ai" target="_blank" rel="noreferrer" className="powered">Cognee · Neo4j ↗</a> */}
          <button className="theme-toggle" title={isDark ? 'Switch to light' : 'Switch to dark'} onClick={() => setTheme(isDark ? 'light' : 'dark')}>{isDark ? '☀︎' : '☾'}</button>
        </nav>
      </header>
      <Outlet />
      <ChatDock />
    </div>
  )
}
