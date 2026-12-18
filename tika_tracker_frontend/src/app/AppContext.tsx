import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { household, type Person } from '../data/mock'
import { dictionary, type Language } from '../i18n'
import { screens, type Screen } from './ui'

type Theme = 'light' | 'dark'
const initialTheme = (): Theme => {
  try { const saved = localStorage.getItem('tika-theme'); if (saved === 'light' || saved === 'dark') return saved } catch { /* storage unavailable */ }
  return window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}
const fromHash = (): Screen => { const h = location.hash.replace('#', '') as Screen; return screens.includes(h) ? h : 'landing' }

/** Everything screens share: navigation, language, theme, toasts, modals and the selected person.
 *  Only this provider knows how the state is held; screens read it through useApp(). */
type AppState = {
  screen: Screen
  go: (next: string, remember?: boolean) => void
  back: (fallback: Screen) => () => void
  lang: Language
  setLang: (l: Language) => void
  d: (typeof dictionary)[Language]
  theme: Theme
  setTheme: (t: Theme | ((t: Theme) => Theme)) => void
  toast: string
  notify: (message: string) => void
  modal: string
  setModal: (m: string) => void
  selected: Person
  setSelected: (p: Person) => void
  showProfile: (p: Person) => void
  scanFor: Person
  setScanFor: (p: Person) => void
  confirmed: string[]
  setConfirmed: (f: (x: string[]) => string[]) => void
}

const AppContext = createContext<AppState | null>(null)

export function useApp(): AppState {
  const ctx = useContext(AppContext)
  if (!ctx) throw new Error('useApp must be used inside <AppProvider>')
  return ctx
}

export function AppProvider({ children }: { children: ReactNode }) {
  const [screen, setScreen] = useState<Screen>(fromHash)
  const [scanFor, setScanFor] = useState<Person>(household[3])
  const trail = useRef<Screen[]>([])
  const [lang, setLang] = useState<Language>('en')
  const [theme, setTheme] = useState<Theme>(initialTheme)
  const [selected, setSelected] = useState<Person>(household[3])
  const [modal, setModal] = useState('')
  const [toast, setToast] = useState('')
  const [confirmed, setConfirmed] = useState<string[]>([])

  useEffect(() => {
    const root = document.documentElement
    root.dataset.theme = theme
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', theme === 'dark' ? '#101a26' : '#f3f8fc')
    try { localStorage.setItem('tika-theme', theme) } catch { /* storage unavailable */ }
    const before = () => { root.dataset.theme = 'light' }, after = () => { root.dataset.theme = theme }
    window.addEventListener('beforeprint', before); window.addEventListener('afterprint', after)
    return () => { window.removeEventListener('beforeprint', before); window.removeEventListener('afterprint', after) }
  }, [theme])

  const go = (next: string, remember = true) => { const valid = next as Screen; if (valid === screen) return; if (remember) trail.current.push(screen); setScreen(valid); location.hash = valid }
  const back = (fallback: Screen) => () => go(trail.current.pop() ?? fallback, false)
  const toastTimer = useRef(0)
  // Each toast gets its full 2.8 s: a newer one cancels the older one's timer.
  const notify = (message: string) => { setToast(message); clearTimeout(toastTimer.current); toastTimer.current = window.setTimeout(() => setToast(''), 2800) }
  const showProfile = (p: Person) => { setSelected(p); go('profile-person') }

  useEffect(() => { const sync = () => setScreen(fromHash()); window.addEventListener('hashchange', sync); return () => window.removeEventListener('hashchange', sync) }, [])
  useEffect(() => { window.scrollTo(0, 0) }, [screen])
  useEffect(() => { const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setModal('') }; window.addEventListener('keydown', onKey); return () => window.removeEventListener('keydown', onKey) }, [])

  const value: AppState = {
    screen, go, back, lang, setLang, d: dictionary[lang], theme, setTheme, toast, notify, modal, setModal,
    selected, setSelected, showProfile, scanFor, setScanFor, confirmed, setConfirmed,
  }
  return <AppContext.Provider value={value}>{children}</AppContext.Provider>
}
