import { useEffect, useRef, useState, type ChangeEvent, type PointerEvent as RPointerEvent } from 'react'
import { AlertTriangle, ArrowRight, Check, ShieldCheck, Sparkles, Trash2, Upload, WifiOff } from 'lucide-react'
import { useFamily } from '../app/FamilyData'
import { Card, PageTitle } from '../components/Shell'
import { statusClass, initials, ScanSteps } from '../app/ui'
import { useApp } from '../app/AppContext'
import { api, ApiError } from '../api/client'
import type { DosesOut, ScanOut, Vaccine } from '../api/types'
import { t } from '../i18n'

/** UC-2 (FR-OCR-01..03, NFR-PRV-02). The user marks two parts of the photo: the dose table, which may go to the AI
 *  reader, and the name header, which the API reads on its own machine only. Every row is reviewed before saving. */
type Rect = { x: number; y: number; w: number; h: number } // fractions of the image, 0..1
type Stage = 'pick' | 'table' | 'name' | 'loading' | 'review'
type Row = { code: string; dose: string; date: string; place: string; conf: number; low: string[]; ok: boolean }

const MAX_SIDE = 1600

function cropToBlob(img: HTMLImageElement, r: Rect): Promise<Blob> {
  const sx = r.x * img.naturalWidth, sy = r.y * img.naturalHeight, sw = r.w * img.naturalWidth, sh = r.h * img.naturalHeight
  const scale = Math.min(1, MAX_SIDE / Math.max(sw, sh))
  const c = document.createElement('canvas')
  c.width = Math.max(1, Math.round(sw * scale)); c.height = Math.max(1, Math.round(sh * scale))
  c.getContext('2d')!.drawImage(img, sx, sy, sw, sh, 0, 0, c.width, c.height)
  // Re-encoding through a canvas also drops the photo's EXIF data (location, device).
  return new Promise((ok, fail) => c.toBlob(b => b ? ok(b) : fail(new Error('crop failed')), 'image/jpeg', 0.9))
}

function Cropper({ src, rect, setRect, kind, imgRef }: { src: string; rect: Rect | null; setRect: (r: Rect | null) => void; kind: 'table' | 'name'; imgRef: React.RefObject<HTMLImageElement> }) {
  const start = useRef<{ x: number; y: number } | null>(null)
  const at = (e: RPointerEvent<HTMLDivElement>) => {
    const b = e.currentTarget.getBoundingClientRect()
    return { x: Math.min(1, Math.max(0, (e.clientX - b.left) / b.width)), y: Math.min(1, Math.max(0, (e.clientY - b.top) / b.height)) }
  }
  const move = (e: RPointerEvent<HTMLDivElement>) => {
    if (!start.current) return
    const p = at(e), s = start.current
    setRect({ x: Math.min(s.x, p.x), y: Math.min(s.y, p.y), w: Math.abs(p.x - s.x), h: Math.abs(p.y - s.y) })
  }
  return <div className="crop-area" onPointerDown={e => { e.currentTarget.setPointerCapture(e.pointerId); start.current = at(e); setRect(null) }}
    onPointerMove={move} onPointerUp={e => { move(e); start.current = null }}>
    <img ref={imgRef} src={src} alt=""/>
    {rect && <div className={`crop-box ${kind === 'name' ? 'name' : ''}`} style={{ left: `${rect.x * 100}%`, top: `${rect.y * 100}%`, width: `${rect.w * 100}%`, height: `${rect.h * 100}%` }}/>}
  </div>
}

export function ScanScreen() {
  const { go, back, d, lang, notify, setSelected, scanFor, setScanFor } = useApp()
  const { people, raw, reload } = useFamily()
  const s = d.scanS
  const [stage, setStage] = useState<Stage>('pick')
  const [src, setSrc] = useState('')
  const [tableRect, setTableRect] = useState<Rect | null>(null)
  const [nameRect, setNameRect] = useState<Rect | null>(null)
  const [scan, setScan] = useState<ScanOut | null>(null)
  const [rows, setRows] = useState<Row[]>([])
  const [cardName, setCardName] = useState('')
  const [vaccines, setVaccines] = useState<Vaccine[]>([])
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const imgRef = useRef<HTMLImageElement>(null)
  const first = (people.find(p => p.id === scanFor.id) ?? scanFor).name.split(' ')[0]

  useEffect(() => { api<Vaccine[]>('family', '/vaccines').then(setVaccines).catch(() => setVaccines([])) }, [])
  useEffect(() => () => { if (src) URL.revokeObjectURL(src) }, [src])

  const reset = () => { setStage('pick'); setSrc(''); setTableRect(null); setNameRect(null); setScan(null); setRows([]); setCardName(''); setError('') }
  const fail = (e: unknown) => setError(e instanceof ApiError && e.status ? e.message : d.regS.offline)
  const big = (r: Rect | null) => !!r && r.w > 0.05 && r.h > 0.03

  function choose(e: ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0]
    if (!f) return
    setSrc(URL.createObjectURL(f)); setStage('table'); setError('')
  }

  async function read(withName: boolean) {
    const img = imgRef.current
    if (!img || !tableRect) return
    setError('')
    try {
      // Crop while the photo is still on screen; the loading view unmounts it.
      const form = new FormData()
      form.append('tika_id', scanFor.id)
      form.append('dose_table', await cropToBlob(img, tableRect), 'dose-table.jpg')
      if (withName && nameRect) form.append('header', await cropToBlob(img, nameRect), 'header.jpg')
      setStage('loading')
      const out = await api<ScanOut>('family', '/scans', { method: 'POST', body: form })
      setScan(out); setCardName(out.name_guess ?? '')
      setRows(out.rows.map(r => ({ code: r.vaccine_code ?? '', dose: r.dose_no != null ? String(r.dose_no) : '', date: r.date ?? '', place: r.place,
        conf: Math.min(r.confidence.vaccine, r.confidence.dose, r.confidence.date), low: r.low, ok: false })))
      setStage('review')
    } catch (e) { fail(e); setStage('name') }
  }

  const setRow = (i: number, patch: Partial<Row>) => setRows(rs => rs.map((r, j) => j === i ? { ...r, ...patch } : r))
  // The rules file sets each vaccine's lowest dose number (OPV has a birth dose 0).
  const minDose = (code: string) => vaccines.find(v => v.code === code)?.min_dose ?? 1
  const complete = (r: Row) => r.code && r.dose !== '' && Number(r.dose) >= minDose(r.code) && r.date
  const left = rows.filter(r => !r.ok).length
  // The card may be in Bangla or English: warn only if neither first name appears in the name read from it.
  const member = raw?.members.find(m => m.tika_id === scanFor.id)
  const firstNames = (member ? [member.name_en, member.name_bn] : [scanFor.name]).map(n => n.split(' ')[0].toLowerCase())
  const nameWarn = !!cardName && !firstNames.some(n => cardName.toLowerCase().includes(n))

  async function save() {
    if (!rows.every(complete)) { setError(s.incomplete); return }
    setSaving(true); setError('')
    try {
      const out = await api<DosesOut>('family', '/doses', { method: 'POST', body: JSON.stringify({ tika_id: scanFor.id, source: 'scan',
        doses: rows.map(r => ({ vaccine_code: r.code, dose_no: Number(r.dose), date: r.date, place: r.place || null })) }) })
      notify([t(s.saved, { n: out.saved, name: first }, lang), out.kept_clinic ? t(s.keptClinic, { n: out.kept_clinic }, lang) : ''].join(' ').trim())
      reload(); setSelected(scanFor); go('profile-person', false)
    } catch (e) { fail(e) } finally { setSaving(false) }
  }

  const err = error && <div className="review-warning error" role="alert"><AlertTriangle size={16}/> {error}</div>

  return <main className="content narrow"><PageTitle eyebrow={s.eyebrow} title={s.title} subtitle={s.subtitle} back={back('home')}/>
    {stage === 'pick' && <Card className="scan-upload"><ScanSteps at={0} labels={s.steps}/><label className="field-label" style={{ marginTop: 0 }}>{s.whose}</label>
      <div className="who-picker">{people.map(p => <button key={p.id} className={scanFor.id === p.id ? 'selected' : ''} aria-pressed={scanFor.id === p.id} onClick={() => setScanFor(p)}><span className={`person-avatar ${statusClass[p.status]}`}>{initials(p.name)}</span>{p.name.split(' ')[0]}</button>)}</div>
      <div className="upload-illustration"><div><Upload size={25}/></div><span className="scan-spark">✦</span></div>
      <h2>{t(s.upload, { name: first }, lang)}</h2><p>{s.uploadText}</p>
      <label className="btn primary file-button">{s.choose}<input type="file" accept="image/jpeg,image/png,image/webp" onChange={choose}/></label>
      <div className="upload-foot"><ShieldCheck size={14}/> {s.stays}</div></Card>}

    {(stage === 'table' || stage === 'name') && <Card className="review-card"><ScanSteps at={1} labels={s.steps}/>
      <h2>{stage === 'table' ? s.tableTitle : s.nameTitle}</h2><p className="muted-copy">{stage === 'table' ? s.tableText : s.nameText} {s.drag}</p>
      <Cropper src={src} imgRef={imgRef} kind={stage} rect={stage === 'table' ? tableRect : nameRect} setRect={stage === 'table' ? setTableRect : setNameRect}/>
      {err}
      {stage === 'table'
        ? <button className="btn primary full" disabled={!big(tableRect)} onClick={() => setStage('name')}>{s.next} <ArrowRight size={15}/></button>
        : <div className="modal-actions"><button className="btn outline" onClick={() => read(false)}>{s.skipName}</button><button className="btn primary" disabled={!big(nameRect)} onClick={() => read(true)}>{s.readName} <ArrowRight size={15}/></button></div>}
      <div className="scan-reset"><button className="text-button" onClick={reset}>{s.startOver}</button></div></Card>}

    {stage === 'loading' && <Card className="scan-loading"><ScanSteps at={2} labels={s.steps}/><div className="spinner"/><h2>{s.reading}</h2><p>{s.readingSub}</p><div className="loading-line"><i/></div><span>{s.usually}</span></Card>}

    {stage === 'review' && scan && <><Card className="review-card"><ScanSteps at={2} labels={s.steps}/>
      <div className="review-title"><span className="review-check"><Sparkles size={17}/></span><div><h2>{s.check}</h2><p>{t(s.readN, { n: rows.length, name: first }, lang)}</p></div></div>
      {scan.provider === 'sample' && <div className="review-warning offline"><WifiOff size={16}/> {s.sample}</div>}
      <div className="review-warning"><ShieldCheck size={16}/> {s.youReview}</div>
      <label className="field-label" htmlFor="card-name">{s.cardName}</label>
      <input id="card-name" className="input" value={cardName} onChange={e => setCardName(e.target.value)}/>
      <small className="muted-copy">{s.cardNameNote}</small>
      {nameWarn && <div className="review-warning offline"><AlertTriangle size={16}/> {t(s.nameDiffers, { name: scanFor.name }, lang)}</div>}
      {rows.length === 0 && <p className="muted-copy">{s.none}</p>}
      {rows.map((r, i) => <div className={`review-field ${r.low.length ? 'low' : ''}`} key={i}>
        <div className="review-label"><label htmlFor={`v-${i}`}>{s.vaccine}</label><span className={`confidence ${r.low.length ? 'low' : ''}`}>{r.low.length ? s.pleaseCheck : t(s.sure, { n: Math.round(r.conf * 100) }, lang)}</span></div>
        <button className="text-button" style={{ justifySelf: 'end' }} onClick={() => setRows(rs => rs.filter((_, j) => j !== i))} aria-label={s.remove} title={s.remove}><Trash2 size={14}/></button>
        <div className="scan-row-grid">
          <select id={`v-${i}`} className="input" value={r.code} onChange={e => setRow(i, { code: e.target.value, ok: false })}><option value="">{s.pick}</option>{vaccines.map(v => <option key={v.code} value={v.code}>{v.name[lang]}</option>)}</select>
          <input className="input" type="number" min={minDose(r.code)} aria-label={s.dose} placeholder={s.dose} value={r.dose} onChange={e => setRow(i, { dose: e.target.value, ok: false })}/>
          <input className="input" type="date" aria-label={s.date} max={new Date().toISOString().slice(0, 10)} value={r.date} onChange={e => setRow(i, { date: e.target.value, ok: false })}/>
          <input className="input" aria-label={s.place} placeholder={s.place} value={r.place} onChange={e => setRow(i, { place: e.target.value, ok: false })}/>
        </div>
        <button className={`confirm-row ${r.ok ? 'confirmed' : ''}`} style={{ gridColumn: '1/-1', justifySelf: 'start', height: 30 }} disabled={!complete(r)} onClick={() => setRow(i, { ok: !r.ok })}><Check size={14}/> {r.ok ? s.confirmed : s.confirm}</button>
      </div>)}
      {err}
      <button className="btn primary full" disabled={saving || rows.length === 0 || left > 0} onClick={save}>{t(s.save, { name: first }, lang)} <ArrowRight size={15}/></button>
      {left > 0 && <p className="muted-copy" style={{ textAlign: 'center', margin: '10px 0 0' }}>{t(s.confirmMore, { n: left }, lang)}</p>}
    </Card><div className="scan-reset"><button className="text-button" onClick={reset}>{s.startOver}</button></div></>}
  </main>
}

