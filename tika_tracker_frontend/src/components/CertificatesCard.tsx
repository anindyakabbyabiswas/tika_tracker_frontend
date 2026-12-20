import { useCallback, useEffect, useRef, useState } from 'react'
import { FileText, Image as ImageIcon, Paperclip, Trash2, Upload } from 'lucide-react'
import { Card } from './Shell'
import { useApp } from '../app/AppContext'
import { api, apiBlob, ApiError } from '../api/client'
import type { AccessLevel, ScheduleItem } from '../api/types'

type Doc = { id: string; kind: 'certificate' | 'card'; file_name: string; mime: string; size_bytes: number; uploaded_at: string
  vaccine_code: string | null; dose_no: number | null; can_delete: boolean }

const MAX = 5 * 1024 * 1024

/** FR-MYV-05: certificates and card photos kept with a record. Adding one never makes a dose verified: only a clinic does. */
export function CertificatesCard({ tikaId, access, doses }: { tikaId: string; access: AccessLevel | undefined; doses: ScheduleItem[] }) {
  const { d, lang, notify } = useApp()
  const s = d.certS
  const [docs, setDocs] = useState<Doc[] | null>(null)
  const [dose, setDose] = useState('')
  const [kind, setKind] = useState<'certificate' | 'card'>('certificate')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const file = useRef<HTMLInputElement>(null)
  const canAdd = access === 'self' || access === 'manage'
  const given = doses.filter(x => x.given)
  const load = useCallback(() => { api<Doc[]>('family', `/persons/${tikaId}/documents`).then(setDocs).catch(() => setDocs([])) }, [tikaId])
  useEffect(load, [load])

  async function upload() {
    const f = file.current?.files?.[0]
    if (!f) { setErr(s.pick); return }
    if (f.size > MAX) { setErr(s.tooBig); return }
    setBusy(true); setErr('')
    try {
      const body = new FormData()
      body.append('file', f); body.append('kind', kind)
      if (dose) { const [code, no] = dose.split('|'); body.append('vaccine_code', code); body.append('dose_no', no) }
      await api('family', `/persons/${tikaId}/documents`, { method: 'POST', body })
      if (file.current) file.current.value = ''
      setDose(''); notify(s.added); load()
    } catch (e) { setErr(e instanceof ApiError && e.status ? e.message : d.regS.offline) } finally { setBusy(false) }
  }
  async function open(doc: Doc) {
    const url = URL.createObjectURL(await apiBlob('family', `/persons/${tikaId}/documents/${doc.id}/file`))
    window.open(url, '_blank', 'noopener')
    setTimeout(() => URL.revokeObjectURL(url), 60_000)
  }
  async function remove(doc: Doc) {
    try { await api('family', `/persons/${tikaId}/documents/${doc.id}`, { method: 'DELETE' }); notify(s.removed); load() }
    catch (e) { setErr(e instanceof ApiError && e.status ? e.message : d.regS.offline) }
  }
  const dname = (x: ScheduleItem) => `${lang === 'bn' ? x.vaccine.bn : x.vaccine.en} · ${d.profileS.doseN.replace('{n}', String(x.dose_no))}`

  return <Card className="certificates-card">
    <div className="side-card-title"><span className="quick-icon blue-bg"><Paperclip size={16}/></span><b>{s.title}</b></div>
    <p className="muted-copy">{s.note}</p>
    {docs && docs.length === 0 && <p className="muted-copy">{s.none}</p>}
    {docs?.map(x => <div className="cert-row" key={x.id}>
      <span className="cert-icon">{x.mime === 'application/pdf' ? <FileText size={16}/> : <ImageIcon size={16}/>}</span>
      <button className="link-button cert-name" onClick={() => open(x)} aria-label={`${s.view}: ${x.file_name}`}>{x.file_name}</button>
      <small>{s.kinds[x.kind]}{x.vaccine_code ? ` · ${x.vaccine_code} ${x.dose_no}` : ''} · {x.uploaded_at.slice(0, 10)}</small>
      {x.can_delete && <button className="icon-button" aria-label={`${s.remove}: ${x.file_name}`} onClick={() => remove(x)}><Trash2 size={15}/></button>}
    </div>)}
    {canAdd && <div className="cert-form">
      <label className="field-label" htmlFor="cert-file">{s.file}</label>
      <input id="cert-file" ref={file} type="file" accept="application/pdf,image/jpeg,image/png"/>
      <label className="field-label" htmlFor="cert-kind">{s.kind}</label>
      <select id="cert-kind" className="input" value={kind} onChange={e => setKind(e.target.value as 'certificate' | 'card')}>
        <option value="certificate">{s.kinds.certificate}</option><option value="card">{s.kinds.card}</option></select>
      <label className="field-label" htmlFor="cert-dose">{s.dose}</label>
      <select id="cert-dose" className="input" value={dose} onChange={e => setDose(e.target.value)}>
        <option value="">{s.noDose}</option>{given.map(x => <option key={`${x.vaccine_code}|${x.dose_no}`} value={`${x.vaccine_code}|${x.dose_no}`}>{dname(x)}</option>)}</select>
      {err && <div className="review-warning error" role="alert">{err}</div>}
      <button className="btn primary" disabled={busy} onClick={upload}><Upload size={15}/> {s.add}</button>
    </div>}
  </Card>
}
