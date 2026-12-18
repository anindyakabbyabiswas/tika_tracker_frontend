import { useState, type FormEvent } from 'react'
import { Check, ChevronDown, KeyRound, LayoutGrid, LogOut, Repeat, ShieldCheck } from 'lucide-react'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Avatar, AvatarFallback } from '@/components/ui/avatar'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { ApiError, changePassword, PANELS, type Panel } from '@/api/client'
import { useApp } from '@/app/AppContext'
import { useAuth } from '@/app/AuthContext'
import { panelHome } from '@/app/ui'
import { t } from '@/i18n'
import { PanelIcon } from './PanelIcon'

const initials = (name: string) => name.split(/\s+/).filter(Boolean).map(x => x[0]).slice(0, 2).join('').toUpperCase()

/** FR-ACC-03/04: who is signed in to this panel, change password, switch account, sign out (this panel or all). */
export function AccountMenu({ panel }: { panel: Panel }) {
  const { d, lang, notify, go } = useApp()
  const { account, signOut, signOutAll } = useAuth()
  const a = d.authS
  const me = account(panel)
  const [pwOpen, setPwOpen] = useState(false)
  if (!me) return null
  const role = me.admin_role ? d.adminS.roles[me.admin_role] : me.org?.name ?? a.panels[panel]
  const out = () => { signOut(panel); notify(a.signedOut) }
  return <>
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="ghost" className="h-11 gap-2 rounded-full px-1.5 pr-3" aria-label={t(a.signedInAs, { name: me.display_name }, lang)}>
          <Avatar className="size-8"><AvatarFallback className="bg-primary text-xs font-bold text-primary-foreground">{initials(me.display_name)}</AvatarFallback></Avatar>
          <span className="hidden max-w-[10rem] truncate text-sm font-semibold sm:inline">{me.display_name}</span>
          <ChevronDown className="size-4 opacity-60"/>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-72">
        <DropdownMenuLabel className="grid gap-0.5 py-2">
          <span className="text-sm font-semibold">{me.display_name}</span>
          <span className="text-xs font-normal text-muted-foreground">{role}</span>
          {me.phone_masked && <span className="flex items-center gap-1 text-xs font-normal text-muted-foreground">
            {me.phone_masked} · {me.phone_verified ? <><Check className="size-3"/>{a.verifiedPhone}</> : a.unverifiedPhone}</span>}
        </DropdownMenuLabel>
        <DropdownMenuSeparator/>
        <DropdownMenuItem onSelect={() => setPwOpen(true)}><KeyRound/>{a.changePassword}</DropdownMenuItem>
        <DropdownMenuItem onSelect={() => { out(); go(panelHome[panel]) }}><Repeat/>{a.switchAccount}</DropdownMenuItem>
        <DropdownMenuSeparator/>
        <DropdownMenuItem onSelect={() => { out(); go(panelHome[panel]) }}><LogOut/>{a.signOut}</DropdownMenuItem>
        <DropdownMenuItem onSelect={() => { signOutAll(); notify(a.signedOut); go('landing') }}><ShieldCheck/>{a.signOutAll}</DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
    <PasswordDialog panel={panel} open={pwOpen} onOpenChange={setPwOpen}/>
  </>
}

/** Move between the five panels; each shows who is signed in to it (SRS 3.13). */
export function PanelSwitcher({ current }: { current: Panel | null }) {
  const { d, lang, go } = useApp()
  const { account } = useAuth()
  const a = d.authS
  return <DropdownMenu>
    <DropdownMenuTrigger asChild>
      <Button variant="outline" className="h-11 gap-2 rounded-full bg-card px-3">
        {current ? <PanelIcon panel={current} size={16}/> : <LayoutGrid className="size-4"/>}
        <span className="hidden text-sm font-semibold sm:inline">{current ? a.panels[current] : a.panelSwitch}</span>
        <ChevronDown className="size-4 opacity-60"/>
      </Button>
    </DropdownMenuTrigger>
    <DropdownMenuContent align="end" className="w-72">
      <DropdownMenuLabel>{a.panelSwitch}</DropdownMenuLabel>
      <DropdownMenuSeparator/>
      {PANELS.map(p => { const me = account(p); return <DropdownMenuItem key={p} onSelect={() => go(panelHome[p])} className="items-start gap-3 py-2">
        <PanelIcon panel={p} size={16}/>
        <span className="grid">
          <span className="text-sm font-semibold">{a.panels[p]}{p === current && <Check className="ml-1 inline size-3"/>}</span>
          <span className="text-xs text-muted-foreground">{me ? t(a.signedInAs, { name: me.display_name }, lang) : a.notSignedIn}</span>
        </span>
      </DropdownMenuItem> })}
    </DropdownMenuContent>
  </DropdownMenu>
}

function PasswordDialog({ panel, open, onOpenChange }: { panel: Panel; open: boolean; onOpenChange: (v: boolean) => void }) {
  const { d, notify } = useApp()
  const a = d.authS
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const close = (v: boolean) => { if (!v) { setCurrent(''); setNext(''); setError('') } onOpenChange(v) }
  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true); setError('')
    try { await changePassword(panel, current, next); notify(a.passwordChanged); close(false) }
    catch (err) { setError(err instanceof ApiError && err.status !== 0 ? err.message : a.offline) } finally { setBusy(false) }
  }
  return <Dialog open={open} onOpenChange={close}>
    <DialogContent className="sm:max-w-md">
      <form onSubmit={submit} className="grid gap-4">
        <DialogHeader><DialogTitle>{a.changePassword}</DialogTitle><DialogDescription>{a.passwordHint}</DialogDescription></DialogHeader>
        <div className="grid gap-2"><Label htmlFor="pw-current">{a.currentPassword}</Label>
          <Input id="pw-current" className="h-11" type="password" autoComplete="current-password" value={current} onChange={e => setCurrent(e.target.value)}/></div>
        <div className="grid gap-2"><Label htmlFor="pw-new">{a.newPassword}</Label>
          <Input id="pw-new" className="h-11" type="password" autoComplete="new-password" value={next} onChange={e => setNext(e.target.value)}/></div>
        {error && <Alert variant="destructive" role="alert"><AlertDescription>{error}</AlertDescription></Alert>}
        <DialogFooter className="gap-2">
          <Button type="button" variant="outline" className="h-11" onClick={() => close(false)}>{a.cancel}</Button>
          <Button type="submit" className="h-11" disabled={busy || !current || !next}>{a.save}</Button>
        </DialogFooter>
      </form>
    </DialogContent>
  </Dialog>
}
