import { useState, type FormEvent, type ReactNode } from 'react'
import { Building2, Clock3, FileUp, RefreshCw, ShieldAlert } from 'lucide-react'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { api, ApiError, type Panel } from '@/api/client'
import type { MeAccount } from '@/api/types'
import { useApp } from '@/app/AppContext'
import { useAuth } from '@/app/AuthContext'

type OrgPanel = Extract<Panel, 'clinic' | 'employer' | 'agency'>
const KINDS = { clinic: ['facility_licence', 'trade_licence', 'other'], employer: ['trade_licence', 'other'], agency: ['hajj_licence', 'trade_licence', 'other'] } as const

/** FR-ACC-05 / FR-ADM-02: an organisation panel account first applies; it sees only its application until an admin
 *  approves it (FR-ADM-03). A rejected application can be sent again. */
export function OrgGate({ panel, me }: { panel: OrgPanel; me: MeAccount }) {
  const org = me.org
  if (!org || org.status === 'rejected') return <ApplyForm panel={panel} me={me}/>
  return <OrgStatus panel={panel} me={me}/>
}

function OrgStatus({ panel, me }: { panel: OrgPanel; me: MeAccount }) {
  const { d } = useApp()
  const { refresh } = useAuth()
  const a = d.authS
  const org = me.org!
  const [checking, setChecking] = useState(false)
  const tone = org.status === 'suspended' ? 'destructive' : 'secondary'
  return <main className="content mx-auto w-full max-w-2xl py-8">
    <Card className="rounded-2xl shadow-sm">
      <CardHeader className="space-y-3">
        <span className="grid size-11 place-items-center rounded-xl bg-secondary text-primary">{org.status === 'suspended' ? <ShieldAlert size={20}/> : <Clock3 size={20}/>}</span>
        <CardDescription>{a.statusTitle} · {a.panels[panel]}</CardDescription>
        <CardTitle className="text-2xl">{org.name}</CardTitle>
        <div><Badge variant={tone}>{a.status[org.status]}</Badge></div>
      </CardHeader>
      <CardContent className="grid gap-4">
        <p className="text-sm text-muted-foreground">{a.statusText[org.status]}</p>
        <Button variant="outline" className="h-11 w-fit" disabled={checking} onClick={async () => { setChecking(true); await refresh(panel); setChecking(false) }}>
          <RefreshCw className={checking ? 'animate-spin' : ''}/>{a.check}
        </Button>
      </CardContent>
    </Card>
  </main>
}

function ApplyForm({ panel, me }: { panel: OrgPanel; me: MeAccount }) {
  const { d, notify } = useApp()
  const { refresh } = useAuth()
  const a = d.authS
  const [form, setForm] = useState({ name: '', address: '', contactPhone: '', licenceNo: '', kind: KINDS[panel][0] as string })
  const [file, setFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const set = (k: keyof typeof form) => (e: { target: { value: string } }) => setForm(f => ({ ...f, [k]: e.target.value }))
  const rejected = me.org?.status === 'rejected'

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (!file) return
    setBusy(true); setError('')
    const body = new FormData()
    body.append('type', panel); body.append('name', form.name); body.append('address', form.address)
    body.append('contact_name', me.display_name); body.append('contact_phone', form.contactPhone)
    body.append('licence_no', form.licenceNo); body.append('licence_kind', form.kind); body.append('licence', file)
    try {
      await api(panel, '/orgs/apply', { method: 'POST', body })
      notify(a.submitted)
      await refresh(panel)
    } catch (err) { setError(err instanceof ApiError && err.status !== 0 ? err.message : a.offline) } finally { setBusy(false) }
  }

  const ready = form.name.trim().length >= 3 && form.address.trim().length >= 3 && form.contactPhone && form.licenceNo.trim().length >= 3 && file
  return <main className="content mx-auto w-full max-w-2xl py-8">
    <Card className="rounded-2xl shadow-sm">
      <CardHeader className="space-y-3">
        <span className="grid size-11 place-items-center rounded-xl bg-secondary text-primary"><Building2 size={20}/></span>
        <CardTitle className="text-2xl">{a.applyTitle}</CardTitle>
        <CardDescription>{a.applySub}</CardDescription>
        {rejected && <Alert><AlertDescription>{a.statusText.rejected}</AlertDescription></Alert>}
      </CardHeader>
      <CardContent>
        <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit}>
          <Field id="org-name" label={a.orgName} className="sm:col-span-2"><Input id="org-name" className="h-11" value={form.name} onChange={set('name')} required minLength={3}/></Field>
          <Field id="org-address" label={a.address} className="sm:col-span-2"><Input id="org-address" className="h-11" autoComplete="street-address" value={form.address} onChange={set('address')} required/></Field>
          <Field id="org-phone" label={a.contactPhone}><Input id="org-phone" className="h-11" inputMode="tel" placeholder={a.phonePh} value={form.contactPhone} onChange={set('contactPhone')} required/></Field>
          <Field id="org-licence" label={a.licenceNo}><Input id="org-licence" className="h-11" value={form.licenceNo} onChange={set('licenceNo')} required/></Field>
          <Field id="org-kind" label={a.licenceKind}>
            <select id="org-kind" className="h-11 rounded-md border border-input bg-background px-3 text-sm" value={form.kind} onChange={set('kind')}>
              {KINDS[panel].map(k => <option key={k} value={k}>{a.licenceKinds[k]}</option>)}
            </select>
          </Field>
          <Field id="org-file" label={a.licenceFile}>
            <Input id="org-file" className="h-11 py-2" type="file" accept="application/pdf,image/jpeg,image/png" onChange={e => setFile(e.target.files?.[0] ?? null)} required/>
          </Field>
          {error && <Alert variant="destructive" role="alert" className="sm:col-span-2"><AlertDescription>{error}</AlertDescription></Alert>}
          <Button type="submit" className="h-11 sm:col-span-2" disabled={busy || !ready} aria-busy={busy}><FileUp/>{busy ? a.submitting : a.submit}</Button>
        </form>
      </CardContent>
    </Card>
  </main>
}

function Field({ id, label, className = '', children }: { id: string; label: string; className?: string; children: ReactNode }) {
  return <div className={`grid gap-2 ${className}`}><Label htmlFor={id}>{label}</Label>{children}</div>
}
