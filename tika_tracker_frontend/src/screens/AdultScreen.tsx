import { useCallback, useEffect, useState } from 'react'
import { AlertTriangle, ShieldCheck } from 'lucide-react'
import { Card, PageTitle } from '../components/Shell'
import { useApp } from '../app/AppContext'
import { useFamily } from '../app/FamilyData'
import { initials } from '../app/ui'
import { api, ApiError } from '../api/client'
import type { ClinicChoice, ConsentOut } from '../api/types'
import { fmtDate, t } from '../i18n'

/** Privacy and consent (FR-REG-05, FR-FAM-02, NFR-PRV-01): what this person has agreed to share, with whom,
 *  and a switch to withdraw each one. Shows the "growing up" note for minors. */
export function AdultScreen() {
  const { back, d, lang, notify, selected } = useApp()
  const { raw, people, meId, live } = useFamily()
  const a = d.accessS
  // Manage the selected person if I may, otherwise my own record.
  const member = raw?.members.find(m => m.tika_id === selected.id)
  const target = member && (member.access === 'self' || member.access === 'manage') ? member.tika_id : meId
  const person = people.find(p => p.id === target) ?? selected
  const years = raw?.members.find(m => m.tika_id === target)?.age_years ?? person.ageYears ?? 99
  const [consents, setConsents] = useState<ConsentOut[] | null>(null)
  const [error, setError] = useState('')
  const [clinics, setClinics] = useState<ClinicChoice[]>([])
  const [pick, setPick] = useState('')
  useEffect(() => { if (live) api<ClinicChoice[]>('family', '/clinics').then(setClinics).catch(() => setClinics([])) }, [live])

  const load = useCallback(() => {
    if (!live) return
    api<ConsentOut[]>('family', `/persons/${target}/consents`).then(setConsents).catch(() => setError(a.needManage))
  }, [target, live, a.needManage])
  useEffect(load, [load])

  const label = (c: ConsentOut) => {
    const [kind, id] = c.granted_to.split(/:(.*)/s)
    if (c.scope === 'family_share') return a.family
    // The API names the clinic, agency or employer (grantee_name); the raw id is only a fallback.
    if (kind === 'clinic') return t(a.clinic, { name: c.grantee_name ?? id }, lang)
    if (kind === 'agency') return t(a.agency, { name: c.grantee_name ?? id }, lang)
    if (kind === 'employer') return t(a.employer, { name: c.grantee_name ?? a.employerUnknown }, lang)
    const name = people.find(p => p.id === id)?.name ?? id
    return t(c.scope === 'manage' ? a.manages : a.views, { name }, lang)
  }

  async function toggle(c: ConsentOut) {
    setError('')
    try {
      if (!c.withdrawn_at) {
        await api('family', `/consents/${c.id}`, { method: 'DELETE' })
        notify(a.withdrawOk)
      } else {
        await api('family', '/consents', { method: 'POST', body: JSON.stringify({ tika_id: target, scope: c.scope, granted_to: c.granted_to }) })
        notify(a.grantOk)
      }
      load()
    } catch (e) { setError(e instanceof ApiError && e.status ? e.message : d.regS.offline) }
  }

  async function addClinic() {
    if (!pick) return
    setError('')
    try {
      await api('family', '/consents', { method: 'POST', body: JSON.stringify({ tika_id: target, scope: 'clinic_share', granted_to: `clinic:${pick}` }) })
      notify(a.grantOk); setPick(''); load()
    } catch (e) { setError(e instanceof ApiError && e.status ? e.message : d.regS.offline) }
  }
  const sharedWith = new Set((consents ?? []).filter(c => c.scope === 'clinic_share' && !c.withdrawn_at).map(c => c.granted_to))
  const otherClinics = clinics.filter(c => !sharedWith.has(`clinic:${c.id}`))

  // Show each (scope, granted_to) once: the active row if there is one, else the latest withdrawn row.
  const rows = Object.values((consents ?? []).reduce<Record<string, ConsentOut>>((acc, c) => {
    const k = `${c.scope}|${c.granted_to}`
    if (!acc[k] || !c.withdrawn_at) acc[k] = c
    return acc
  }, {}))

  return <main className="content narrow"><PageTitle eyebrow={a.eyebrow} title={a.title} subtitle={a.subtitle} back={back('family')}/>
    <Card className="adult-card">
      <div className="adult-hero"><div className="person-avatar big lavender">{initials(person.name)}</div><span><b>{person.name}</b><small>{person.relation} · {person.age}{years >= 1 ? ` ${d.ageYearsSuffix}` : ''}{years < 18 ? ` · ${t(a.turns18, { n: 18 - years }, lang)}` : ''}</small></span>{years < 18 && <span className="adult-badge">{a.growing}</span>}</div>
      {years < 18 && <div className="adult-info"><ShieldCheck size={18}/><span><b>{a.at18}</b><small>{a.at18Text}</small></span></div>}
      <h3>{a.current}</h3>
      {live && consents?.length === 0 && <p className="muted-copy">{a.none}</p>}
      {rows.map(c => {
        const personScope = c.scope === 'manage' || c.scope === 'view'
        return <label className="access-toggle" key={c.id}><span><b>{label(c)}</b><small>{c.withdrawn_at ? t(a.withdrawn, { date: fmtDate(c.withdrawn_at.slice(0, 10), lang) }, lang) : t(a.since, { date: fmtDate(c.granted_at.slice(0, 10), lang) }, lang)}</small></span>
          <input type="checkbox" checked={!c.withdrawn_at} disabled={!!c.withdrawn_at && personScope} onChange={() => toggle(c)} aria-label={label(c)}/></label>
      })}
      {live && consents && otherClinics.length > 0 && <div className="add-clinic"><label className="field-label" htmlFor="add-clinic">{a.addClinic}</label>
        <div className="search-row"><select id="add-clinic" className="input" value={pick} onChange={e => setPick(e.target.value)}>
          <option value="">{a.chooseClinic}</option>{otherClinics.map(c => <option key={c.id} value={c.id}>{c.name} · {c.ward}</option>)}</select>
          <button className="btn primary" disabled={!pick} onClick={addClinic}>{a.shareBtn}</button></div></div>}
      {error && <div className="review-warning error" role="alert"><AlertTriangle size={16}/> {error}</div>}
    </Card></main>
}
