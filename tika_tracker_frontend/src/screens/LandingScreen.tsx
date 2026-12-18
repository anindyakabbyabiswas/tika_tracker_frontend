import { ArrowRight, Bell, BookOpenCheck, Bot, Check, Dog, Eye, HeartPulse, KeyRound, Lock, MessageCircle, QrCode, ScanLine, ShieldCheck, Smartphone, UserRound, UsersRound } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { PanelChooser } from '../components/panels/PanelChooser'
import { useApp } from '../app/AppContext'
import { num } from '../i18n'

const STEP_ICONS = [UserRound, UsersRound, Bell, QrCode]
const FEAT_ICONS = [Dog, ScanLine, Bot, Smartphone]
const PRIV_ICONS = [Lock, Eye, KeyRound]
const TRUST_ICONS = [MessageCircle, Smartphone, ShieldCheck]

/** The public landing page (SRS 6.1): what Tika Tracker does, how it works, who uses it, and how privacy works.
 *  The example household is the synthetic demo family and is labelled as an example. */
export function LandingScreen() {
  const { d, go, lang } = useApp()
  const l = d.landS
  const toPanels = () => document.getElementById('panels')?.scrollIntoView({ behavior: 'smooth' })

  return <main className="landing-v2 mx-auto w-full max-w-[1210px] px-4 pb-10 pt-8 sm:px-8 sm:pt-14">
    {/* Hero */}
    <section className="grid items-center gap-10 lg:grid-cols-[1.1fr_0.9fr]" aria-labelledby="hero-title">
      <div>
        <div className="eyebrow">{l.eyebrow}</div>
        <h1 id="hero-title" className="mt-3 text-[2rem] font-extrabold leading-[1.15] tracking-tight sm:text-5xl">{l.title}<br className="hidden sm:block"/> <span className="text-primary">{l.titleAccent}</span></h1>
        <p className="mt-5 max-w-xl text-base leading-relaxed text-muted-foreground sm:text-lg">{l.lead}</p>
        <div className="mt-7 flex flex-col gap-3 sm:flex-row">
          <Button size="lg" className="h-12 px-6" onClick={() => go('home')}>{l.ctaFamily}<ArrowRight className="ml-2 size-4"/></Button>
          <Button size="lg" variant="outline" className="h-12 bg-card px-6" onClick={toPanels}>{l.ctaOrgs}</Button>
        </div>
        <ul className="mt-7 grid gap-2.5 text-sm text-muted-foreground sm:grid-cols-3 sm:gap-4">
          {l.trust.map((x, i) => { const Icon = TRUST_ICONS[i]; return <li key={x} className="flex items-center gap-2"><Icon className="size-4 shrink-0 text-success"/>{x}</li> })}
        </ul>
      </div>
      <div className="relative mx-auto w-full max-w-md" aria-label={l.example}>
        <div aria-hidden="true" className="absolute -inset-4 -z-0 rounded-[2rem] bg-gradient-to-br from-[#A9D3F5]/50 via-transparent to-[#1FA971]/15 dark:from-[#1B6FD1]/20 dark:to-[#1FA971]/10"/>
        <div className="relative rounded-2xl border bg-card p-5 text-card-foreground shadow-xl">
          <div className="flex items-center gap-3"><span className="brand-mark"><HeartPulse size={18}/></span>
            <div className="grid"><b>{l.exampleFamily}</b><small className="text-muted-foreground">{l.exampleSub}</small></div>
            <span className="ml-auto rounded-full bg-secondary px-2.5 py-1 text-[11px] font-bold tracking-wide text-primary">{l.example}</span></div>
          <div className="mt-5 flex items-center gap-3 rounded-xl bg-success/10 p-3"><span className="grid size-10 place-items-center rounded-full bg-success text-white"><Check className="size-5"/></span>
            <b className="text-sm">{l.upToDate}</b></div>
          <ul className="mt-3 grid gap-2">
            <li className="flex items-center gap-3 rounded-xl border p-3"><span className="grid size-9 place-items-center rounded-full bg-secondary text-primary"><Dog className="size-4"/></span>
              <span className="grid flex-1"><b className="text-sm">{l.exRabies}</b><small className="text-muted-foreground">{l.exRabiesWhen}</small></span><span className="status-tag today">{l.soon}</span></li>
            <li className="flex items-center gap-3 rounded-xl border p-3"><span className="grid size-9 place-items-center rounded-full bg-amber-100 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300"><UserRound className="size-4"/></span>
              <span className="grid flex-1"><b className="text-sm">{l.exBaby}</b><small className="text-muted-foreground">{l.exBabyWhen}</small></span><span className="status-tag soon">{l.now}</span></li>
          </ul>
          <p className="mt-3 flex items-center gap-2 rounded-xl bg-secondary/60 px-3 py-2 text-xs font-semibold text-primary"><MessageCircle className="size-4"/>{l.exSms}</p>
        </div>
      </div>
    </section>

    {/* How it works */}
    <section className="mt-20" aria-labelledby="how-title">
      <div className="eyebrow">{l.howEyebrow}</div>
      <h2 id="how-title" className="mt-2 max-w-2xl text-2xl font-extrabold tracking-tight sm:text-3xl">{l.howTitle}</h2>
      <ol className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {l.steps.map((x, i) => { const Icon = STEP_ICONS[i]; return <li key={x.title} className="rounded-2xl border bg-card p-5 text-card-foreground shadow-sm">
          <div className="flex items-center justify-between"><span className="text-sm font-extrabold text-primary">{num(0, lang)}{num(i + 1, lang)}</span><Icon className="size-5 text-muted-foreground"/></div>
          <h3 className="mt-3 font-bold">{x.title}</h3><p className="mt-1.5 text-sm leading-relaxed text-muted-foreground">{x.text}</p></li> })}
      </ol>
    </section>

    {/* Features */}
    <section className="mt-20" aria-labelledby="feat-title">
      <div className="eyebrow">{l.featEyebrow}</div>
      <h2 id="feat-title" className="mt-2 text-2xl font-extrabold tracking-tight sm:text-3xl">{l.featTitle}</h2>
      <ul className="mt-6 grid gap-4 sm:grid-cols-2">
        {l.feats.map((x, i) => { const Icon = FEAT_ICONS[i]; return <li key={x.title} className="flex gap-4 rounded-2xl border bg-card p-5 text-card-foreground shadow-sm">
          <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-secondary text-primary"><Icon className="size-5"/></span>
          <div><h3 className="font-bold">{x.title}</h3><p className="mt-1 text-sm leading-relaxed text-muted-foreground">{x.text}</p></div></li> })}
      </ul>
    </section>

    {/* Who it is for: each group's sign-in */}
    <div className="mt-20"><PanelChooser/></div>

    {/* Privacy */}
    <section className="mt-20 rounded-3xl bg-navy px-6 py-10 text-white sm:px-10" aria-labelledby="priv-title">
      <div className="eyebrow !text-[#A9D3F5]">{l.privEyebrow}</div>
      <h2 id="priv-title" className="mt-2 text-2xl font-extrabold tracking-tight sm:text-3xl">{l.privTitle}</h2>
      <ul className="mt-6 grid gap-6 md:grid-cols-3">
        {l.priv.map((x, i) => { const Icon = PRIV_ICONS[i]; return <li key={x.title} className="flex gap-3">
          <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-white/10 text-[#A9D3F5]"><Icon className="size-5"/></span>
          <div><h3 className="font-bold">{x.title}</h3><p className="mt-1 text-sm leading-relaxed text-white/75">{x.text}</p></div></li> })}
      </ul>
    </section>

    {/* Closing call to action */}
    <section className="mt-16 flex flex-col items-start justify-between gap-5 rounded-3xl border bg-card p-6 text-card-foreground shadow-sm sm:flex-row sm:items-center sm:p-8">
      <div><h2 className="text-xl font-extrabold tracking-tight sm:text-2xl">{l.endTitle}</h2><p className="mt-1 text-muted-foreground">{l.endText}</p></div>
      <Button size="lg" className="h-12 shrink-0 px-6" onClick={() => go('register')}><BookOpenCheck className="mr-2 size-4"/>{l.endCta}</Button>
    </section>
  </main>
}
