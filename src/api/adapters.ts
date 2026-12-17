/** Map API responses onto the Round 1 `Person` / `Dose` shapes, so existing components keep their props.
 *  Text is localised here (names, relations, dose labels, dates), so screens just render strings. */
import type { Dose, Person } from '../data/mock'
import { doseLabel, fmtDate, t, type Dictionary, type Language } from '../i18n'
import type { FamilyMember, NextDose, ProfileOut, ScheduleItem } from './types'

const DAY = 86_400_000
const LOCAL_AREAS = ['Mugda Ward 7', 'Dhaka']

export function relativeDay(iso: string, today: string, d: Dictionary, lang: Language): string {
  const n = Math.round((Date.parse(iso) - Date.parse(today)) / DAY)
  if (n === 0) return d.when.today
  if (n === 1) return d.when.tomorrow
  if (n === -1) return d.when.yesterday
  return n > 1 ? t(d.when.inDays, { n }, lang) : t(d.when.daysAgo, { n: -n }, lang)
}

export function ageText(years: number, days: number, d: Dictionary, lang: Language): string {
  if (years >= 1) return t(d.age.years, { n: years }, lang)
  if (days >= 60) return t(d.age.months, { n: Math.floor(days / 30.4) }, lang)
  return t(d.age.days, { n: days }, lang)
}

/** "Due now" / "Overdue" for open doses, otherwise a relative day ("tomorrow", "in 5 days"). */
export function nextWhen(next: NextDose, today: string, d: Dictionary, lang: Language): string {
  return next.status === 'due' || next.status === 'overdue' ? d.doseStatus[next.status] : relativeDay(next.due_date, today, d, lang)
}

export const capitalise = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)

export function nextText(next: NextDose | null, today: string, d: Dictionary, lang: Language): string {
  if (!next) return d.allCaught
  const shortLabel = doseLabel(next.label.split(' · ')[0], lang)
  return `${next.vaccine[lang]} ${shortLabel} · ${nextWhen(next, today, d, lang)}`
}

export function memberToPerson(m: FamilyMember, today: string, d: Dictionary, lang: Language): Person {
  let relation = d.relation[m.relation]
  if (m.relation === 'self') relation = `${relation} · ${d.accountOwner}`
  if (m.area && !LOCAL_AREAS.includes(m.area)) relation = `${relation} · ${m.area}`
  return {
    id: m.tika_id, name: lang === 'bn' ? m.name_bn : m.name_en, age: ageText(m.age_years, m.age_days, d, lang),
    ageYears: m.age_years, relation, rawRelation: m.relation, status: m.status, next: nextText(m.next, today, d, lang),
    doses: [], gen: m.generation, parents: m.parents, spouse: m.spouse ?? undefined,
  }
}

export function itemToDose(i: ScheduleItem, d: Dictionary, lang: Language): Dose {
  const status: Dose['status'] = i.status === 'given' ? 'done' : i.status === 'overdue' ? 'overdue' : i.status === 'missed' ? 'missed' : 'due'
  const when = i.given?.date ?? i.due_date
  return {
    vaccine: i.vaccine[lang], dose: doseLabel(i.label, lang), date: when ? fmtDate(when, lang) : '',
    place: i.given?.place ?? '', source: i.given ? d.source[i.given.source] : '', status, apiStatus: i.status,
  }
}

/** Profile response merged into the family-level person (keeps relation and tree fields). */
export function profileToPerson(p: ProfileOut, base: Person | undefined, d: Dictionary, lang: Language): Person {
  return {
    ...(base ?? { relation: '', gen: 1 } as Person),
    id: p.tika_id, name: lang === 'bn' ? p.name_bn : p.name_en, age: ageText(p.age_years, p.age_days, d, lang),
    ageYears: p.age_years, status: p.status, next: nextText(p.next, p.today, d, lang),
    doses: p.doses.map(i => itemToDose(i, d, lang)),
  }
}
