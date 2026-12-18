import { ArrowRight, CheckCircle2 } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { PANELS } from '@/api/client'
import { useApp } from '@/app/AppContext'
import { useAuth } from '@/app/AuthContext'
import { panelHome } from '@/app/ui'
import { t } from '@/i18n'
import { PanelIcon } from './PanelIcon'

const TONE = { family: 'bg-success/10 text-success', clinic: 'bg-secondary text-primary', employer: 'bg-secondary text-primary', agency: 'bg-amber-100 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300', admin: 'bg-navy/10 text-navy dark:bg-white/10 dark:text-white' } as const

/** SRS 3.13 / FR-ACC-06: who uses Tika Tracker, each group with its own sign-in; shows who is signed in where. */
export function PanelChooser() {
  const { d, lang, go } = useApp()
  const { account } = useAuth()
  const l = d.landS
  return <section id="panels" aria-labelledby="who-title" className="scroll-mt-24">
    <div className="mb-6 max-w-2xl"><div className="eyebrow">{l.whoEyebrow}</div>
      <h2 id="who-title" className="mt-2 text-2xl font-extrabold tracking-tight sm:text-3xl">{l.whoTitle}</h2>
      <p className="mt-2 leading-relaxed text-muted-foreground">{l.whoSub}</p></div>
    <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {PANELS.map(p => { const me = account(p), w = l.who[p]; return <li key={p} className={p === 'family' ? 'sm:col-span-2 lg:col-span-1' : ''}>
        <button type="button" onClick={() => go(panelHome[p])}
          className="group flex h-full w-full flex-col gap-3 rounded-2xl border bg-card p-5 text-left text-card-foreground shadow-sm transition hover:-translate-y-0.5 hover:shadow-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
          <span className={`grid size-10 place-items-center rounded-xl ${TONE[p]}`}><PanelIcon panel={p} size={19}/></span>
          <span className="text-lg font-bold">{w.title}</span>
          <span className="flex-1 text-sm leading-relaxed text-muted-foreground">{w.text}</span>
          {me && <Badge variant="secondary" className="w-fit gap-1 font-medium"><CheckCircle2 className="size-3"/>{t(l.signedIn, { name: me.display_name }, lang)}</Badge>}
          <span className="flex items-center gap-1 text-sm font-semibold text-primary">{w.cta}<ArrowRight className="size-4 transition group-hover:translate-x-0.5"/></span>
        </button></li> })}
    </ul>
  </section>
}
