/** Shared pieces of the organisation roster screens (SRS 3.14): sharing and status badges, a two-press remove
 *  button, a labelled field, a form dialog and the load-error banner. */
import { useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { Loader2, Trash2, WifiOff } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Label } from '@/components/ui/label'
import { useApp } from '@/app/AppContext'
import { statusClass } from '@/app/ui'
import type { NextDose, PersonStatus, Sharing } from '@/api/types'
import { fmtDate, t } from '@/i18n'

const SHARING_TONE: Record<Sharing, string> = { shared: 'good', waiting: 'today', declined: 'muted', stopped: 'muted' }

export function SharingBadge({ sharing }: { sharing: Sharing }) {
  const { d } = useApp()
  return <span className={`status-tag ${SHARING_TONE[sharing]}`}>{d.orgS.sharing[sharing]}</span>
}

export function StatusBadge({ status }: { status: PersonStatus }) {
  const { d } = useApp()
  return <span className={`status-tag ${statusClass[status]}`}>{d.orgS.status[status]}</span>
}

export function NextDoseText({ next }: { next: NextDose | null }) {
  const { d, lang } = useApp()
  if (!next) return <small className="text-muted-foreground">{d.orgS.nothingDue}</small>
  return <small className="text-muted-foreground">{t(d.orgS.next, { vaccine: lang === 'bn' ? next.vaccine.bn : next.vaccine.en, date: fmtDate(next.due_date, lang) }, lang)}</small>
}

/** The first press arms the button, the second removes; it disarms itself after a few seconds. */
export function RemoveButton({ onRemove, label }: { onRemove: () => Promise<void>; label: string }) {
  const { d } = useApp()
  const [armed, setArmed] = useState(false)
  const [busy, setBusy] = useState(false)
  useEffect(() => { if (!armed) return; const id = window.setTimeout(() => setArmed(false), 4000); return () => clearTimeout(id) }, [armed])
  return <Button type="button" size="sm" variant={armed ? 'destructive' : 'ghost'} disabled={busy} aria-label={armed ? d.orgS.confirmRemove : `${d.orgS.remove}: ${label}`}
    onClick={async () => { if (!armed) { setArmed(true); return } setBusy(true); try { await onRemove() } finally { setBusy(false); setArmed(false) } }}>
    {busy ? <Loader2 className="size-4 animate-spin"/> : <Trash2 className="size-4"/>}{armed && <span className="ml-1">{d.orgS.confirmRemove}</span>}
  </Button>
}

export function Field({ id, label, hint, children }: { id: string; label: string; hint?: string; children: ReactNode }) {
  return <div className="grid gap-1.5">
    <Label htmlFor={id}>{label}</Label>
    {children}
    {hint && <p id={`${id}-hint`} className="text-xs leading-relaxed text-muted-foreground">{hint}</p>}
  </div>
}

/** Native select styled like the shadcn Input. */
export const selectClass = 'flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm shadow-sm focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring disabled:opacity-50'

export function FormDialog({ open, onOpenChange, title, description, error, busy, submitLabel, onSubmit, children }: {
  open: boolean; onOpenChange: (v: boolean) => void; title: string; description?: string; error?: string; busy: boolean
  submitLabel: string; onSubmit: () => void; children: ReactNode
}) {
  const { d } = useApp()
  const submit = (e: FormEvent) => { e.preventDefault(); if (!busy) onSubmit() }
  return <Dialog open={open} onOpenChange={onOpenChange}>
    <DialogContent className="max-h-[90vh] overflow-y-auto rounded-2xl sm:max-w-lg">
      <form onSubmit={submit} className="grid gap-4">
        <DialogHeader><DialogTitle>{title}</DialogTitle>{description && <DialogDescription>{description}</DialogDescription>}</DialogHeader>
        {children}
        {error && <p role="alert" className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p>}
        <DialogFooter className="gap-2 sm:gap-0">
          <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>{d.orgS.cancel}</Button>
          <Button type="submit" disabled={busy}>{busy && <Loader2 className="mr-2 size-4 animate-spin"/>}{busy ? d.orgS.saving : submitLabel}</Button>
        </DialogFooter>
      </form>
    </DialogContent>
  </Dialog>
}

export function LoadError({ onRetry }: { onRetry: () => void }) {
  const { d } = useApp()
  return <div className="review-warning offline" role="status"><WifiOff size={16}/> {d.orgS.loadFailed} <button className="link-button" onClick={onRetry}>{d.orgS.retry}</button></div>
}

/** A message for a failed save: the API's own words when it answered, otherwise "could not reach". */
export const errorText = (e: unknown, fallback: string) => (e && typeof e === 'object' && 'status' in e && (e as { status: number }).status && e instanceof Error) ? e.message : fallback
