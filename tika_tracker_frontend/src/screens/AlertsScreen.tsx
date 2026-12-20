import { useCallback, useEffect, useState } from 'react'
import { AlertTriangle, Bell, CheckCheck, CheckCircle2, ChevronRight, MessageCircleQuestion, ShieldCheck, Syringe, UsersRound, WifiOff } from 'lucide-react'
import { Card, PageTitle } from '../components/Shell'
import { useApp } from '../app/AppContext'
import { api, ApiError } from '../api/client'
import type { NotificationOut, NotificationsOut } from '../api/types'
import { t } from '../i18n'

const SAFE_LINKS = new Set(['home', 'family', 'rabies', 'reminders', 'ask', 'scan', 'adult', 'digital', 'profile'])

function iconFor(kind: string) {
  if (kind === 'dose_overdue' || kind === 'dose_escalation') return { Icon: AlertTriangle, color: 'red-bg' }
  if (kind === 'dose_due') return { Icon: Syringe, color: 'amber-bg' }
  if (kind === 'dose_upcoming' || kind === 'travel_nudge' || kind === 'campaign') return { Icon: Syringe, color: 'blue-bg' }
  if (kind === 'dose_confirmed') return { Icon: CheckCircle2, color: 'green-bg' }
  if (kind === 'handoff_answer') return { Icon: MessageCircleQuestion, color: 'blue-bg' }
  if (kind === 'share_request') return { Icon: UsersRound, color: 'blue-bg' }
  return { Icon: Bell, color: 'blue-bg' }
}

/** Live in-app notifications (FR-NTF-01..04). Written before any SMS is tried, so alerts work even when SMS is off. */
export function AlertsScreen({ onChanged }: { onChanged?: (unread: number) => void }) {
  const { d, lang, go, notify } = useApp()
  const s = d.alertsS
  const [data, setData] = useState<NotificationsOut | null>(null)
  const [failed, setFailed] = useState(false)
  const [busy, setBusy] = useState(false)

  const load = useCallback(async () => {
    try {
      const r = await api<NotificationsOut>('family', '/notifications?limit=100')
      setData(r); setFailed(false); onChanged?.(r.unread)
    } catch { setFailed(true) }
  }, [onChanged])

  useEffect(() => { load() }, [load])

  const formatTime = (iso: string) => {
    const dt = new Date(iso)
    const now = new Date()
    const dayKey = (x: Date) => `${x.getFullYear()}-${x.getMonth()}-${x.getDate()}`
    const yest = new Date(now); yest.setDate(now.getDate() - 1)
    const locale = lang === 'bn' ? 'bn-BD' : 'en-GB'
    const hhmm = dt.toLocaleTimeString(locale, { hour: 'numeric', minute: '2-digit' })
    if (dayKey(dt) === dayKey(now)) return `${s.today}, ${hhmm}`
    if (dayKey(dt) === dayKey(yest)) return s.yesterday
    return dt.toLocaleDateString(locale, { day: 'numeric', month: 'short' })
  }

  const openItem = async (item: NotificationOut) => {
    if (!item.read_at && data) {
      try {
        await api<NotificationOut>('family', `/notifications/${item.id}/read`, { method: 'POST' })
        const nextUnread = Math.max(0, data.unread - 1)
        setData({ unread: nextUnread, items: data.items.map(x => x.id === item.id ? { ...x, read_at: new Date().toISOString() } : x) })
        onChanged?.(nextUnread)
      } catch { /* navigation still works */ }
    }
    if (item.link && SAFE_LINKS.has(item.link)) go(item.link)
  }

  const markAll = async () => {
    if (!data || data.unread === 0) return
    setBusy(true)
    try {
      await api('family', '/notifications/read-all', { method: 'POST' })
      setData({ unread: 0, items: data.items.map(x => x.read_at ? x : { ...x, read_at: new Date().toISOString() }) })
      onChanged?.(0)
      notify(s.markedAll)
    } catch (e) { notify(e instanceof ApiError ? e.message : s.loadFailed) } finally { setBusy(false) }
  }

  return <main className="content narrow">
    <PageTitle eyebrow={s.eyebrow} title={s.title} subtitle={s.subtitle}/>
    {failed && <div className="review-warning offline" role="status"><WifiOff size={16}/> {s.loadFailed} <button className="link-button" onClick={load}>{s.retry}</button></div>}
    <Card className="alerts-list">
      <div className="alerts-head">
        <div className="alert-date">{data ? (data.unread > 0 ? t(s.unreadCount, { n: data.unread }, lang) : s.allRead) : s.loading}</div>
        {data && data.unread > 0 && <button type="button" className="btn outline" disabled={busy} onClick={markAll}><CheckCheck size={14}/> {s.markAll}</button>}
      </div>
      {!data && !failed && <p className="muted-copy">{s.loading}</p>}
      {data && data.items.length === 0 && <div className="alerts-empty"><Bell size={28}/><b>{s.empty}</b><p>{s.emptySub}</p></div>}
      {data?.items.map(item => {
        const { Icon, color } = iconFor(item.kind)
        const unread = !item.read_at
        return <button key={item.id} type="button" className={`alert-row${unread ? ' unread' : ''}`} onClick={() => openItem(item)}>
          <span className={`alert-icon ${color}`}><Icon size={17}/></span>
          <span><b>{item.title[lang]}</b><small>{item.body[lang]}</small></span>
          {unread && <i className="alert-dot" aria-hidden="true"/>}
          <time>{formatTime(item.created_at)}</time>
          <ChevronRight size={15}/>
        </button>
      })}
    </Card>
    <p className="privacy-line"><ShieldCheck size={14}/> {s.smsNote}</p>
  </main>
}
