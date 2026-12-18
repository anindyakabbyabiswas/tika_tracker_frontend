import { useEffect, useState, type FormEvent } from 'react'
import { KeyRound, LogIn, UserPlus } from 'lucide-react'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Separator } from '@/components/ui/separator'
import { ApiError, createAccount, demoAccounts, signIn, type Panel } from '@/api/client'
import type { DemoAccounts } from '@/api/types'
import { useApp } from '@/app/AppContext'
import { t } from '@/i18n'
import { PanelIcon } from './PanelIcon'

/** FR-ACC-01/02/06: the sign-in page of one panel. Every sign-in is a real phone + password check against the API;
 *  in demo mode the seeded synthetic accounts are listed, and picking one fills the form. */
export function SignInPanel({ panel }: { panel: Panel }) {
  const { d, lang, notify } = useApp()
  const a = d.authS
  const panelName = a.panels[panel]
  const [mode, setMode] = useState<'signin' | 'create'>('signin')
  const [phone, setPhone] = useState('')
  const [password, setPassword] = useState('')
  const [name, setName] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [demo, setDemo] = useState<DemoAccounts | null>(null)

  useEffect(() => { let live = true; demoAccounts(panel).then(r => { if (live) setDemo(r) }); return () => { live = false } }, [panel])
  useEffect(() => { setError(''); setMode('signin') }, [panel])

  const canCreate = panel !== 'admin'   // admin accounts are never self-made (FR-ACC-01)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      if (mode === 'signin') await signIn(panel, phone, password)
      else if (panel !== 'admin') await createAccount(panel, phone, password, name)
    } catch (err) {
      setError(err instanceof ApiError && err.status !== 0 ? err.message : a.offline)
    } finally { setBusy(false) }
  }

  const pick = (p: string) => {
    if (!demo) return
    setMode('signin'); setPhone(p); setPassword(demo.password); setError(''); notify(a.demoFilled)
  }

  return <main className="content mx-auto grid w-full max-w-5xl gap-6 py-8 md:grid-cols-[minmax(0,1fr)_minmax(0,22rem)]">
    <Card className="rounded-2xl shadow-sm">
      <CardHeader className="space-y-3">
        <div className="flex items-center gap-3">
          <span className="grid size-11 place-items-center rounded-xl bg-secondary text-primary"><PanelIcon panel={panel}/></span>
          <Badge variant="secondary" className="text-xs">{panelName}</Badge>
        </div>
        <CardTitle className="text-2xl">{t(mode === 'signin' ? a.signInTitle : a.createTitle, { panel: panelName }, lang)}</CardTitle>
        <CardDescription>{mode === 'signin' ? a.signInSub : panel === 'family' ? a.createSub : a.createOrgSub}</CardDescription>
      </CardHeader>
      <CardContent>
        <form className="grid gap-4" onSubmit={submit} noValidate>
          {mode === 'create' && <div className="grid gap-2">
            <Label htmlFor="acc-name">{a.name}</Label>
            <Input id="acc-name" className="h-11" autoComplete="name" value={name} onChange={e => setName(e.target.value)} required minLength={2}/>
          </div>}
          <div className="grid gap-2">
            <Label htmlFor="acc-phone">{a.phone}</Label>
            <Input id="acc-phone" className="h-11" inputMode="tel" autoComplete="tel" placeholder={a.phonePh} value={phone} onChange={e => setPhone(e.target.value)} required/>
          </div>
          <div className="grid gap-2">
            <Label htmlFor="acc-password">{mode === 'signin' ? a.password : a.newPassword}</Label>
            <Input id="acc-password" className="h-11" type="password" autoComplete={mode === 'signin' ? 'current-password' : 'new-password'} value={password} onChange={e => setPassword(e.target.value)} required aria-describedby={mode === 'create' ? 'acc-password-hint' : undefined}/>
            {mode === 'create' && <p id="acc-password-hint" className="text-xs text-muted-foreground">{a.passwordHint}</p>}
          </div>
          {error && <Alert variant="destructive" role="alert"><AlertDescription>{error}</AlertDescription></Alert>}
          <Button type="submit" className="h-11 text-sm" disabled={busy || !phone || !password || (mode === 'create' && name.trim().length < 2)} aria-busy={busy}>
            {mode === 'signin' ? <LogIn/> : <UserPlus/>}
            {busy ? (mode === 'signin' ? a.signingIn : a.creating) : (mode === 'signin' ? a.signIn : a.create)}
          </Button>
        </form>
        {canCreate && <>
          <Separator className="my-5"/>
          <p className="text-sm text-muted-foreground">
            {mode === 'signin' ? a.noAccount : a.haveAccount}{' '}
            <Button variant="link" className="h-auto p-0 text-sm" onClick={() => { setMode(mode === 'signin' ? 'create' : 'signin'); setError('') }}>
              {mode === 'signin' ? a.createAccount : a.signIn}
            </Button>
          </p>
        </>}
      </CardContent>
    </Card>

    {demo && demo.accounts.length > 0 && <Card className="h-fit rounded-2xl border-dashed shadow-none">
      <CardHeader className="pb-3">
        <CardTitle className="flex items-center gap-2 text-base"><KeyRound className="size-4"/>{a.demoTitle}</CardTitle>
        <CardDescription>{t(a.demoSub, { password: demo.password }, lang)}</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-2">
        {demo.accounts.map(acc => <button key={acc.phone} type="button" onClick={() => pick(acc.phone)}
          className="flex min-h-11 w-full items-center justify-between gap-3 rounded-lg border bg-card px-3 py-2 text-left text-sm transition-colors hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
          <span className="grid">
            <b className="font-semibold">{acc.display_name}</b>
            <small className="text-xs text-muted-foreground">{acc.detail ? `${panel === 'admin' ? d.adminS.roles[acc.detail as keyof typeof d.adminS.roles] ?? acc.detail : acc.detail} · ` : ''}{acc.phone}</small>
          </span>
          <span className="text-xs font-semibold text-primary">{a.use}</span>
        </button>)}
      </CardContent>
    </Card>}
  </main>
}
