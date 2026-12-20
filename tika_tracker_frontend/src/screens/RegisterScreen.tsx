import { useEffect, useState, type FormEvent } from 'react'
import { ArrowRight, Baby, ShieldCheck, QrCode, UserRound, UsersRound, X, AlertTriangle, CheckCircle2 } from 'lucide-react'
import { Card, PageTitle } from '../components/Shell'
import { useApp } from '../app/AppContext'
import { useFamily } from '../app/FamilyData'
import { initials } from '../app/ui'
import { api, ApiError, requestOtp, verifyPhone } from '../api/client'
import { useAuth } from '../app/AuthContext'
import type { ClinicChoice, DuplicateCandidate, LinkOut, NewRelation, RegisterIn, RegisterOut } from '../api/types'
import { digits, t } from '../i18n'

type Kind = 'adult' | 'child' | 'none'
const ADULT_RELATIONS: NewRelation[] = ['spouse', 'parent', 'sibling', 'cared_for', 'self']

/** UC-1 (FR-REG-01..06, FR-FAM-01/03): register a person, run the duplicate check, record consent. */
export function RegisterScreen() {
  const { back, go, d, lang, notify } = useApp()
  const { reload } = useFamily()
  const { account, refresh } = useAuth()
  const me = account('family')
  // A first-time account registers itself; a takeover needs the signed-in phone verified by OTP (SRS 3.13).
  const firstRecord = !me?.tika_id
  const r = d.regS
  const [kind, setKind] = useState<Kind>(firstRecord ? 'adult' : 'child')
  const [relation, setRelation] = useState<NewRelation>(firstRecord ? 'self' : 'spouse')
  const [form, setForm] = useState({ nameEn: '', nameBn: '', dob: '', sex: 'F' as 'F' | 'M' | 'X', idNumber: '', phone: '', otp: '' })
  const [shareFamily, setShareFamily] = useState(true)
  const [shareClinic, setShareClinic] = useState(true)
  const [clinics, setClinics] = useState<ClinicChoice[]>([])
  const [chosen, setChosen] = useState<string[]>([])
  useEffect(() => { api<ClinicChoice[]>('family', '/clinics').then(setClinics).catch(() => setClinics([])) }, [])
  const toggleClinic = (id: string) => setChosen(c => c.includes(id) ? c.filter(x => x !== id) : [...c, id])
  const [theyAgreed, setTheyAgreed] = useState(false)
  const phoneOk = !!me?.phone_verified
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [matches, setMatches] = useState<DuplicateCandidate[] | null>(null)

  const rel: NewRelation = kind === 'child' ? 'child' : relation
  const isSelf = rel === 'self'
  const set = (k: keyof typeof form) => (e: { target: { value: string } }) => setForm(f => ({ ...f, [k]: e.target.value }))
  const fail = (e: unknown) => setError(e instanceof ApiError && e.status !== 0 ? e.message : r.offline)

  const body = (confirmNew: boolean): RegisterIn => ({
    name_en: form.nameEn, name_bn: form.nameBn, dob: form.dob, sex: form.sex,
    id_type: kind === 'none' ? 'none' : kind === 'child' ? 'brn' : 'nid', id_number: kind === 'none' ? null : form.idNumber,
    relation: rel, phone: isSelf || (rel !== 'child' && form.phone) ? form.phone : null, consent_family_share: shareFamily, consent_clinic_share: shareClinic, clinic_ids: chosen,
    their_consent: theyAgreed, confirm_new: confirmNew,
  })

  async function getCode() {
    setError('')
    try { const o = await requestOtp(); notify(t(r.codeSent, { code: o.demo_code ?? '' }, lang)) } catch (e) { fail(e) }
  }
  async function verify() {
    setError('')
    try { await verifyPhone(form.otp); await refresh('family') } catch (e) { fail(e) }
  }

  async function submit(confirmNew = false) {
    setError('')
    // Same rule as the API, checked here too so the message is in the user's language.
    const idDigits = form.idNumber.replace(/[০-৯]/g, x => String('০১২৩৪৫৬৭৮৯'.indexOf(x))).replace(/\D/g, '')
    if (kind !== 'none' && !(kind === 'child' ? idDigits.length === 17 : [10, 13, 17].includes(idDigits.length))) { setError(r.idInvalid); return }
    setBusy(true)
    try {
      const out = await api<RegisterOut>('family', '/persons', { method: 'POST', body: JSON.stringify(body(confirmNew)) })
      if (out.status === 'possible_duplicate') { setMatches(out.candidates); return }
      setMatches(null)
      reload()
      if (isSelf) await refresh('family')
      notify(t(out.status === 'claimed' ? r.claimed : r.created, { id: out.person!.tika_id }, lang))
      go('family')
    } catch (e) { fail(e) } finally { setBusy(false) }
  }

  async function linkExisting(c: DuplicateCandidate) {
    setMatches(null)
    if (c.in_my_family) { notify(r.inFamily); go('family'); return }
    try {
      if (!c.tika_id) return
      const out = await api<LinkOut>('family', '/relationships', { method: 'POST', body: JSON.stringify({ tika_id: c.tika_id, relation: rel === 'self' ? 'sibling' : rel }) })
      notify(out.message)
      go('family')
    } catch (e) { fail(e) }
  }

  const onSubmit = (e: FormEvent) => { e.preventDefault(); void submit(false) }
  const idMatch = matches?.some(c => c.reason === 'id') ?? false

  return <main className="content narrow">
    <PageTitle eyebrow={r.eyebrow} title={r.title} subtitle={r.subtitle} back={back('family')}/>
    <Card className="register-card"><form onSubmit={onSubmit}>
      <label className="field-label">{r.who}</label>
      <div className="choice-grid">
        <button type="button" className={`choice ${kind === 'adult' ? 'selected' : ''}`} aria-pressed={kind === 'adult'} onClick={() => setKind('adult')}><UserRound/><b>{r.adult}</b><small>{r.nidShort}</small></button>
        <button type="button" className={`choice ${kind === 'child' ? 'selected' : ''}`} aria-pressed={kind === 'child'} onClick={() => setKind('child')}><Baby/><b>{r.child}</b><small>{r.brnShort}</small></button>
        <button type="button" className={`choice ${kind === 'none' ? 'selected' : ''}`} aria-pressed={kind === 'none'} onClick={() => setKind('none')}><QrCode/><b>{r.noDoc}</b><small>{r.qrShort}</small></button>
      </div>

      {kind !== 'child' && <><label className="field-label" htmlFor="relation">{r.relationLabel}</label>
        <select id="relation" className="input" value={relation} onChange={e => setRelation(e.target.value as NewRelation)}>{(kind === 'none' ? [...ADULT_RELATIONS, 'child' as const] : ADULT_RELATIONS).map(x => <option key={x} value={x}>{r.rel[x]}</option>)}</select></>}

      <label className="field-label" htmlFor="name-en">{r.nameEn}</label>
      <input id="name-en" className="input" required minLength={2} autoComplete="off" value={form.nameEn} onChange={set('nameEn')}/>
      <label className="field-label" htmlFor="name-bn">{r.nameBn}</label>
      <input id="name-bn" className="input" required minLength={2} lang="bn" autoComplete="off" value={form.nameBn} onChange={set('nameBn')}/>
      <div style={{ display: 'grid', gridTemplateColumns: '1.3fr 1fr', gap: 10 }}>
        <div><label className="field-label" htmlFor="dob">{r.dob}</label><input id="dob" className="input" type="date" required max={new Date().toISOString().slice(0, 10)} value={form.dob} onChange={set('dob')}/></div>
        <div><label className="field-label" htmlFor="sex">{r.sex}</label><select id="sex" className="input" value={form.sex} onChange={set('sex')}>{(['F', 'M', 'X'] as const).map(x => <option key={x} value={x}>{r.sexes[x]}</option>)}</select></div>
      </div>

      {kind !== 'none' && <><label className="field-label" htmlFor="idnumber">{kind === 'adult' ? r.nid : r.brn}</label>
        <input id="idnumber" className="input" required inputMode="numeric" autoComplete="off" placeholder={kind === 'adult' ? r.nidPh : r.brnPh} value={form.idNumber} onChange={set('idNumber')}/></>}

      {isSelf && <><small className="muted-copy">{r.selfHint}</small><label className="field-label" htmlFor="phone">{r.phone}</label>
        <div className="input-prefix"><span>+880</span><input id="phone" inputMode="tel" placeholder="1XXX-XXXXXX" value={form.phone} onChange={set('phone')}/></div>
        {phoneOk ? <div className="privacy-note"><CheckCircle2 size={15}/> {r.verified}</div>
          : <div className="otp-line"><div style={{ flex: 1 }}><label className="field-label" htmlFor="otp">{r.otp}</label><input id="otp" className="input otp-input" inputMode="numeric" maxLength={6} placeholder={r.otpPh} value={form.otp} onChange={set('otp')}/></div><button type="button" className="text-button" onClick={getCode}>{r.getCode}</button><button type="button" className="btn soft" disabled={form.otp.length !== 6} onClick={verify}>{r.verify}</button></div>}</>}

      {!isSelf && rel !== 'child' && <><label className="field-label" htmlFor="their-phone">{r.theirPhone}</label>
        <div className="input-prefix"><span>+880</span><input id="their-phone" inputMode="tel" placeholder="1XXX-XXXXXX" value={form.phone} onChange={set('phone')}/></div>
        <small className="muted-copy">{r.theirPhoneHint}</small></>}

      <div className="consent-box"><b>{r.consentTitle}</b>
        <label><input type="checkbox" checked={shareFamily} onChange={e => setShareFamily(e.target.checked)}/> {r.shareFamily}</label>
        {clinics.length > 0 && <fieldset className="clinic-pick"><legend>{r.clinicsTitle}</legend>
          {clinics.map(c => <label key={c.id}><input type="checkbox" checked={chosen.includes(c.id)} onChange={() => toggleClinic(c.id)}/> {c.name} <small>· {c.ward}</small></label>)}
          <small className="muted-copy">{r.clinicsHint}</small></fieldset>}
        {chosen.length > 0 && <label><input type="checkbox" checked={shareClinic} onChange={e => setShareClinic(e.target.checked)}/> {r.shareClinic}</label>}
        {kind !== 'child' && rel !== 'self' && rel !== 'child' && <label><input type="checkbox" required checked={theyAgreed} onChange={e => setTheyAgreed(e.target.checked)}/> {r.theyAgreed}</label>}
        <small className="muted-copy">{r.withdraw}</small>
      </div>
      {kind === 'none' && <div className="privacy-note"><QrCode size={15}/> {r.qrNote}</div>}
      {error && <div className="review-warning error" role="alert"><AlertTriangle size={16}/> {error}</div>}
      <button className="btn primary full" type="submit" disabled={busy}>{busy ? r.saving : r.cont} <ArrowRight size={17}/></button>
    </form></Card>
    <div className="privacy-note"><ShieldCheck size={16}/> {r.privacy}</div>

    {matches && <div className="modal-backdrop" onMouseDown={e => { if (e.target === e.currentTarget) setMatches(null) }}><div className="modal" role="dialog" aria-modal="true" aria-labelledby="dup-title">
      <button className="modal-close" onClick={() => setMatches(null)} aria-label={r.cancel}><X size={18}/></button>
      <div className="modal-icon amber-bg"><UsersRound size={21}/></div><div className="eyebrow">{r.dupEyebrow}</div>
      <h2 id="dup-title">{r.dupTitle}</h2><p>{idMatch ? r.dupIdText : r.dupText}</p>
      {matches.map((c, i) => <div className="duplicate-match" key={c.tika_id ?? i}><span className="person-avatar">{c.name[lang] ? initials(c.name[lang]).replace(/\./g, '') : '?'}</span><span><b>{c.name[lang] || r.registered}</b><small>{c.birth_year ? t(r.born, { y: digits(c.birth_year, lang) }, lang) : ''}{c.area ? ` · ${c.area}` : ''}{c.in_my_family ? ` · ${r.inFamily}` : ''}</small></span><span className="match-score">{c.reason === 'id' ? r.sameId : r.possible}</span></div>)}
      {/* Only someone already in my family can be linked from here; anyone else must link me from their side. */}
      {matches[0].in_my_family ? <button className="btn primary full" onClick={() => linkExisting(matches[0])}>{r.linkExisting}</button>
        : <p className="muted-copy">{r.askHolder}</p>}
      {!idMatch && <button className="btn text-only full" onClick={() => submit(true)}>{r.createNew}</button>}
      {!matches[0].in_my_family && idMatch && <button className="btn outline full" onClick={() => setMatches(null)}>{r.cancel}</button>}
    </div></div>}
  </main>
}
