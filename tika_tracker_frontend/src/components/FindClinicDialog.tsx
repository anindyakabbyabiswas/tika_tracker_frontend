import { useEffect, useMemo, useState } from 'react'
import { CalendarClock, Info, MapPin, Phone, X } from 'lucide-react'
import { useApp } from '../app/AppContext'
import { useFamily } from '../app/FamilyData'
import { api, ApiError } from '../api/client'
import type { AppointmentRow, ClinicOfferRow, FindClinicOut, SlotRow } from '../api/types'
import { num, t } from '../i18n'

const tz = 'Asia/Dhaka'
const locale = (lang: string) => (lang === 'bn' ? 'bn-BD' : 'en-GB')
export const fmtWhen = (iso: string, lang: string) =>
  new Date(iso).toLocaleString(locale(lang), { timeZone: tz, weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })
const dayKey = (iso: string) => new Date(iso).toLocaleDateString('en-CA', { timeZone: tz })
const dayLabel = (iso: string, lang: string) => new Date(iso).toLocaleDateString(locale(lang), { timeZone: tz, weekday: 'long', day: 'numeric', month: 'long' })
const clock = (iso: string, lang: string) => new Date(iso).toLocaleTimeString(locale(lang), { timeZone: tz, hour: 'numeric', minute: '2-digit' })

/** Find a clinic and book (FR-MYV-06, FR-APT-01): clinics that offer the vaccine with their own price, stock yes/no and
 *  next free time; pick one, pick a time, confirm. Booking never reserves stock and never records a dose. When the
 *  record is not yet shared with that clinic the person is asked, and the booking sends the agreement with it. */
export function FindClinicDialog({ code, defaultWho, onClose, onBooked }: { code: string; defaultWho?: string; onClose: () => void; onBooked?: (a: AppointmentRow) => void }) {
  const { d, lang, notify } = useApp()
  const s = d.apptS
  const { people, raw } = useFamily()
  const mine = useMemo(() => raw ? people.filter(p => raw.members.find(m => m.tika_id === p.id)?.access && ['self', 'manage'].includes(raw.members.find(m => m.tika_id === p.id)!.access)) : people, [people, raw])
  const [who, setWho] = useState(defaultWho && mine.some(p => p.id === defaultWho) ? defaultWho : mine[0]?.id ?? '')
  const [data, setData] = useState<FindClinicOut | null>(null)
  const [clinic, setClinic] = useState<ClinicOfferRow | null>(null)
  const [slots, setSlots] = useState<SlotRow[] | null>(null)
  const [slot, setSlot] = useState<SlotRow | null>(null)
  const [needShare, setNeedShare] = useState(false)
  const [share, setShare] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const person = mine.find(p => p.id === who)
  const first = (person?.name ?? '').split(' ')[0]

  useEffect(() => { api<FindClinicOut>('family', `/catalogue/vaccines/${encodeURIComponent(code)}/clinics`).then(setData).catch(() => setError(d.regS.offline)) }, [code, d.regS.offline])
  useEffect(() => { const k = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }; window.addEventListener('keydown', k); return () => window.removeEventListener('keydown', k) }, [onClose])

  const pick = (c: ClinicOfferRow) => {
    setClinic(c); setSlots(null); setSlot(null); setNeedShare(false); setShare(false); setError('')
    api<SlotRow[]>('family', `/clinics/${c.clinic_id}/slots?vaccine_code=${encodeURIComponent(code)}`).then(setSlots).catch(() => { setSlots([]); setError(d.regS.offline) })
  }
  const days = useMemo(() => {
    const m = new Map<string, SlotRow[]>()
    for (const x of slots ?? []) { const k = dayKey(x.start); m.set(k, [...(m.get(k) ?? []), x]) }
    return [...m.entries()]
  }, [slots])

  const book = async () => {
    if (!clinic || !slot || !who) return
    setBusy(true); setError('')
    try {
      const a = await api<AppointmentRow>('family', '/appointments', { method: 'POST', body: JSON.stringify({ tika_id: who, clinic_id: clinic.clinic_id, vaccine_code: code, slot_start: slot.start, share_with_clinic: share }) })
      notify(s.booked); onBooked?.(a); onClose()
    } catch (e) {
      const key = e instanceof ApiError ? e.message : ''
      if (key === 'share_required') { setNeedShare(true); setError(s.err.share_required) }
      else if (key === 'slot_full' || key === 'slot_unavailable') {
        setError(s.err[key]); setSlot(null); if (clinic) pick(clinic)
      } else if (key === 'already_booked') setError(t(s.err.already_booked, { name: first }, lang))
      else setError(d.regS.offline)
    } finally { setBusy(false) }
  }
  const tk = (n: number) => `৳${num(n, lang)}`
  const stockText = (c: ClinicOfferRow) => c.in_stock === null ? s.stockUnknown : c.in_stock ? s.inStock : s.notInStock

  return <div className="modal-backdrop" onMouseDown={e => { if (e.target === e.currentTarget) onClose() }}>
    <div className="modal vax-modal find-clinic" role="dialog" aria-modal="true" aria-label={t(s.findTitle, { name: data?.vaccine[lang] ?? code }, lang)}>
      <button className="modal-close" onClick={onClose} aria-label="Close"><X size={18}/></button>
      <div className="eyebrow">{s.nav.toUpperCase()}</div>
      <h2>{t(s.findTitle, { name: data?.vaccine[lang] ?? code }, lang)}</h2>
      {!clinic && <p className="muted-copy">{s.findSub}</p>}
      <label className="field-label" htmlFor="fc-who">{s.forWhom}</label>
      <select id="fc-who" className="input" value={who} onChange={e => { setWho(e.target.value); setError(''); setNeedShare(false) }}>{mine.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select>
      {error && <div className="review-warning error" role="alert">{error}</div>}

      {!clinic && <>
        {!data && !error && <p className="muted-copy">{d.authS.loading}</p>}
        {data && data.clinics.length === 0 && <p className="muted-copy">{s.none}</p>}
        <ul className="clinic-offers">
          {data?.clinics.map(c => <li key={c.clinic_id} className="card">
            <div className="offer-head"><b>{c.name}</b><span className={`status-tag ${c.availability === 'available' ? 'good' : c.availability === 'paused' ? 'muted' : 'soon'}`}>{s.availability[c.availability]}</span></div>
            <small><MapPin size={12}/> {c.ward}{c.hours ? ` · ${c.hours}` : ''}</small>
            <dl className="offer-facts">
              <div><dt>{s.price}</dt><dd>{c.epi_free ? s.epiFree : c.price == null ? s.askPrice : tk(c.price)}</dd></div>
              {c.admin_fee != null && c.admin_fee > 0 && <div><dt>{s.fee}</dt><dd>{tk(c.admin_fee)}</dd></div>}
              <div><dt>{d.stockS.left}</dt><dd>{stockText(c)}</dd></div>
              <div><dt>{s.nextSlot}</dt><dd>{c.next_free_slot ? fmtWhen(c.next_free_slot, lang) : s.noSlot}</dd></div>
            </dl>
            <div className="offer-actions">
              {c.phone && <a className="btn outline" href={`tel:${c.phone}`}><Phone size={14}/> {c.phone}</a>}
              <button className="btn primary" disabled={!c.next_free_slot || c.availability === 'paused'} onClick={() => pick(c)}><CalendarClock size={14}/> {s.pickClinic}</button>
            </div>
          </li>)}
        </ul>
        {data && <p className="privacy-line"><Info size={14}/> {lang === 'bn' ? data.notice_bn : data.notice_en}</p>}
      </>}

      {clinic && !slot && <>
        <h3>{t(s.timesAt, { clinic: clinic.name }, lang)}</h3>
        {!slots && <p className="muted-copy">{d.authS.loading}</p>}
        {slots && days.length === 0 && <p className="muted-copy">{s.noTimes}</p>}
        {days.map(([k, list]) => <div key={k} className="slot-day"><b>{dayLabel(list[0].start, lang)}</b>
          <div className="slot-grid">{list.map(x => <button key={x.start} className="slot-btn" onClick={() => { setSlot(x); setError('') }}>{clock(x.start, lang)}</button>)}</div></div>)}
        <div className="modal-actions"><button className="btn outline" onClick={() => { setClinic(null); setError('') }}>{s.back}</button></div>
      </>}

      {clinic && slot && <>
        <h3>{s.confirm}</h3>
        <p>{t(s.summary, { vaccine: data?.vaccine[lang] ?? code, name: person?.name ?? '', clinic: clinic.name, when: fmtWhen(slot.start, lang) }, lang)}</p>
        {needShare && <div className="share-box"><b>{s.shareTitle}</b><p>{t(s.shareText, { name: first, clinic: clinic.name }, lang)}</p>
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={share} onChange={e => setShare(e.target.checked)}/>{t(s.shareCheck, { name: first, clinic: clinic.name }, lang)}</label></div>}
        <p className="privacy-line"><Info size={14}/> {s.note}</p>
        <div className="modal-actions"><button className="btn outline" onClick={() => { setSlot(null); setError('') }}>{s.back}</button>
          <button className="btn primary" disabled={busy || (needShare && !share)} onClick={book}>{s.book}</button></div>
      </>}
    </div>
  </div>
}
