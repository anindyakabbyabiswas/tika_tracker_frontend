import { ArrowRight, CheckCircle2 } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { PANELS } from '@/api/client'
import { useApp } from '@/app/AppContext'
import { useAuth } from '@/app/AuthContext'
import { panelHome } from '@/app/ui'
import { t } from '@/i18n'
import { PanelIcon } from './PanelIcon'

const TONE = { family: 'bg-success/10 text-success', clinic: 'bg-secondary text-primary', employer: 'bg-secondary text-primary', agency: 'bg-amber-100 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300', admin: 'bg-navy/10 text-navy dark:bg-white/10 dark:text-white' } as const

/** SRS 3.13 / FR-ACC-06: the five panels, each with its own sign-in; shows who is signed in to each. */
export function PanelChooser() {
  const { d, lang, go } = useApp()
  const { account } = useAuth()
  const a = d.authS
  return <section id="panels" className="w-full scroll-mt-24">
    <div className="section-heading"><div><div className="eyebrow">{a.panelSwitch.toUpperCase()}</div><h2>{a.choose}</h2><p className="text-muted-foreground">{a.chooseSub}</p></div></div>
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
      {PANELS.map(p => { const me = account(p); return <button key={p} type="button" onClick={() => go(panelHome[p])}
        className="group rounded-2xl text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
        <Card className="h-full rounded-2xl shadow-sm transition group-hover:-translate-y-0.5 group-hover:shadow-md">
          <CardHeader className="space-y-3 pb-3">
            <span className={`grid size-10 place-items-center rounded-xl ${TONE[p]}`}><PanelIcon panel={p} size={19}/></span>
            <CardTitle className="text-lg">{a.panels[p]}</CardTitle>
            <CardDescription className="leading-relaxed">{a.panelDesc[p]}</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap items-center justify-between gap-2 pt-0">
            {me ? <Badge variant="secondary" className="gap-1 font-medium"><CheckCircle2 className="size-3"/>{t(a.signedInAs, { name: me.display_name }, lang)}</Badge>
              : <span className="text-xs text-muted-foreground">{a.notSignedIn}</span>}
            <span className="flex items-center gap-1 text-sm font-semibold text-primary">{a.open}<ArrowRight className="size-4"/></span>
          </CardContent>
        </Card>
      </button> })}
    </div>
  </section>
}
