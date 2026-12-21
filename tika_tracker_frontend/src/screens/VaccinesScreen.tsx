import { useEffect, useMemo, useState } from 'react'
import { CalendarClock, Info, Search, X } from 'lucide-react'
import { Card, PageTitle } from '../components/Shell'
import { FindClinicDialog } from '../components/FindClinicDialog'
import { useApp } from '../app/AppContext'
import { useFamily } from '../app/FamilyData'
import { api, ApiError } from '../api/client'
import type { CatalogueList, PlanItemOut, VaccineDetail, VaccinePrices } from '../api/types'
import { num, t } from '../i18n'

type PlanStatus = 'interested' | 'planned' | 'deferred' | 'declined'
const PLAN: PlanStatus[] = ['interested', 'planned', 'deferred', 'declined']
const CATEGORIES = ['childhood', 'adolescent', 'adult', 'maternal', 'travel', 'special_risk', 'combination'] as const

/** Family > Vaccines (FR-MYV-01, FR-MYV-02/03, FR-PRC-07): browse the approved catalogue, open a vaccine's detail with
 *  its reference prices (with status, source and a notice), and add it to a person's plan. Choosing never records a
 *  dose and the app never says what anyone should take: only the national schedule recommends. */
export function VaccinesScreen() {
  const { d, lang, back } = useApp()
  const s = d.vaxS
  const [list, setList] = useState<CatalogueList | null>(null)
  const [failed, setFailed] = useState(false)
  const [q, setQ] = useState('')
  const [cat, setCat] = useState<string>('all')
  const [open, setOpen] = useState<string | null>(null)
  const load = () => { setFailed(false); api<CatalogueList>('family', '/catalogue/vaccines').then(setList).catch(() => setFailed(true)) }
  useEffect(load, [])
  const needle = q.trim().toLowerCase()
  const rows = useMemo(() => (list?.vaccines ?? []).filter(v => (cat === 'all' || v.category === cat)
    && (!needle || `${v.name.en} ${v.abbreviation ?? ''} ${v.code}`.toLowerCase().includes(needle) || v.name.bn.includes(q.trim())
      || v.diseases.some(x => x.en.toLowerCase().includes(needle) || x.bn.includes(q.trim())))), [list, cat, needle, q])

  return <main className="content narrow">
    <PageTitle eyebrow={s.eyebrow} title={s.title} subtitle={s.subtitle} back={back('home')}/>
    {failed && <div className="review-warning offline" role="status">{s.loadFailed} <button className="link-button" onClick={load}>{s.retry}</button></div>}
    {!list && !failed && <p className="muted-copy">{d.authS.loading}</p>}
    {list && <>
      <label className="search-field"><Search size={14}/><input aria-label={s.search} placeholder={s.search} value={q} onChange={e => setQ(e.target.value)}/></label>
      <div className="filter-chips" role="group" aria-label={s.category}>
        {['all', ...CATEGORIES].map(c => <button key={c} className={cat === c ? 'active' : ''} aria-pressed={cat === c} onClick={() => setCat(c)}>{c === 'all' ? s.all : s.cats[c as typeof CATEGORIES[number]]}</button>)}
      </div>
      {list.total === 0 && <Card><p className="muted-copy">{s.none}</p></Card>}
      <div className="vax-grid">
        {rows.map(v => <button key={v.code} className="card vax-card" onClick={() => setOpen(v.code)} aria-label={`${s.open}: ${v.name.en}`}>
          <b>{v.name[lang]}</b>
          <span className="vax-tags">{v.diseases.slice(0, 3).map((x, i) => <i key={i}>{x[lang]}</i>)}</span>
          <small>{s.cls[v.bd_class as keyof typeof s.cls] ?? v.bd_class}</small>
        </button>)}
        {list.total > 0 && rows.length === 0 && <p className="muted-copy">{s.noMatch}</p>}
      </div>
      <p className="privacy-line"><Info size={14}/> {s.notAdvice}</p>
    </>}
    {open && <VaccineDetailDialog code={open} onClose={() => setOpen(null)}/>}
  </main>
}

function VaccineDetailDialog({ code, onClose }: { code: string; onClose: () => void }) {
  const { d, lang, notify } = useApp()
  const s = d.vaxS, p = d.adminS.price
  const { people } = useFamily()
  const [det, setDet] = useState<VaccineDetail | null>(null)
  const [prices, setPrices] = useState<VaccinePrices | null>(null)
  const [who, setWho] = useState(people[0]?.id ?? '')
  const [plan, setPlan] = useState<PlanItemOut[]>([])
  const [status, setStatus] = useState<PlanStatus>('interested')
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const [finding, setFinding] = useState(false)
  useEffect(() => {
    api<VaccineDetail>('family', `/catalogue/vaccines/${encodeURIComponent(code)}`).then(setDet).catch(() => setErr(s.loadFailed))
    api<VaccinePrices>('family', `/catalogue/vaccines/${encodeURIComponent(code)}/prices`).then(setPrices).catch(() => setPrices(null))
  }, [code, s])
  const loadPlan = () => { if (who) api<{ items: PlanItemOut[] }>('family', `/persons/${who}/vaccine-plan`).then(r => setPlan(r.items)).catch(() => setPlan([])) }
  useEffect(loadPlan, [who])   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { const k = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }; window.addEventListener('keydown', k); return () => window.removeEventListener('keydown', k) }, [onClose])
  const current = plan.find(x => x.vaccine_code === code)
  useEffect(() => { if (current && PLAN.includes(current.status as PlanStatus)) setStatus(current.status as PlanStatus) }, [current])
  const save = async (remove = false) => {
    setBusy(true); setErr('')
    try {
      await api('family', `/persons/${who}/vaccine-plan/${encodeURIComponent(code)}`, remove ? { method: 'DELETE' } : { method: 'PUT', body: JSON.stringify({ status }) })
      notify(remove ? s.planRemoved : s.planSaved); loadPlan()
    } catch (e) { setErr(e instanceof ApiError ? e.message : s.loadFailed) } finally { setBusy(false) }
  }
  const money = (o: VaccinePrices['observations'][number]) => o.price_min === o.price_max ? t(p.single, { n: num(o.price_min, lang) }, lang) : t(p.range, { lo: num(o.price_min, lang), hi: num(o.price_max, lang) }, lang)
  const facts: [string, string | null | undefined][] = det ? [[s.why, lang === 'bn' && det.purpose_bn ? det.purpose_bn : det.purpose_en], [s.age, det.recommended_age_en], [s.contra, det.contraindications_en],
    [s.precautions, det.precautions_en], [s.side, det.common_side_effects_en], [s.serious, det.serious_reactions_en], [s.preg, det.pregnancy_note_en], [s.country, det.country_notes_en]] : []
  return <div className="modal-backdrop" onMouseDown={e => { if (e.target === e.currentTarget) onClose() }}><div className="modal vax-modal" role="dialog" aria-modal="true" aria-label={det?.name.en ?? code}>
    <button className="modal-close" onClick={onClose} aria-label="Close"><X size={18}/></button>
    {!det && !err && <p className="muted-copy">{d.authS.loading}</p>}
    {err && <div className="review-warning error" role="alert">{err}</div>}
    {det && <>
      <div className="eyebrow">{s.cls[det.bd_class as keyof typeof s.cls] ?? det.bd_class}</div>
      <h2>{det.name[lang]}</h2>
      {det.antigens.length > 0 && <p className="vax-tags">{det.antigens.map(a => <i key={a.disease_code}>{a.disease[lang]}</i>)}</p>}
      {facts.filter(([, v]) => v).map(([label, text]) => <p key={label}><b>{label}</b><br/>{text}</p>)}
      {det.products.length > 0 && <p><b>{s.brands}</b><br/>{det.products.map(x => x.brand).join(', ')}</p>}

      <button className="btn primary find-clinic-btn" onClick={() => setFinding(true)}><CalendarClock size={14}/> {d.apptS.findBtn}</button>
      <h3>{s.priceTitle}</h3>
      <p className="privacy-line"><Info size={14}/> {prices?.disclaimer ?? s.priceNotice}</p>
      {prices && prices.observations.length === 0 && <p className="muted-copy">{p.research[prices.research_status]}{prices.research_note ? `: ${prices.research_note}` : ''}</p>}
      {prices && prices.observations.length > 0 && <ul className="vax-prices">{prices.observations.map(o => <li key={o.id}>
        <b>{o.brand_label}</b> <span>{money(o)}</span> <small>{p.unit[o.unit]}</small>
        <small><span className={`status-tag ${o.verification === 'verified' ? 'good' : o.verification === 'disputed' ? 'late' : 'muted'}`}>{p.verification[o.verification]}</span> {o.source ? (o.source.url ? <a href={o.source.url} target="_blank" rel="noreferrer noopener">{o.source.name}</a> : o.source.name) : p.type[o.price_type]} · {t(p.observed, { date: o.observed_on }, lang)}</small>
      </li>)}</ul>}

      <h3>{s.planTitle}</h3>
      <p className="muted-copy">{s.planNote}</p>
      <div className="vax-plan">
        <label className="field-label" htmlFor="vx-who">{s.forWhom}</label>
        <select id="vx-who" className="input" value={who} onChange={e => setWho(e.target.value)}>{people.map(x => <option key={x.id} value={x.id}>{x.name}</option>)}</select>
        <label className="field-label" htmlFor="vx-status">{s.planStatus}</label>
        <select id="vx-status" className="input" value={status} onChange={e => setStatus(e.target.value as PlanStatus)}>{PLAN.map(x => <option key={x} value={x}>{s.plan[x]}</option>)}</select>
        {current && <small className="muted-copy">{t(s.planCurrent, { status: s.plan[current.status as PlanStatus] ?? current.status }, lang)}</small>}
        <div className="modal-actions">
          {current && <button className="btn outline" disabled={busy} onClick={() => save(true)}>{s.planRemove}</button>}
          <button className="btn primary" disabled={busy || !who} onClick={() => save()}>{s.planSave}</button></div>
      </div>
      {det.sources.length > 0 && <><h3>{s.sources}</h3><ul>{det.sources.map((x, i) => <li key={i}>{x.organisation}: {x.url ? <a href={x.url} target="_blank" rel="noreferrer noopener">{x.title}</a> : x.title}{x.published_on ? ` (${x.published_on})` : ''}</li>)}</ul></>}
      <p className="privacy-line"><Info size={14}/> {s.notAdvice}</p>
    </>}
    {finding && <FindClinicDialog code={code} defaultWho={who} onClose={() => setFinding(false)}/>}
  </div></div>
}
