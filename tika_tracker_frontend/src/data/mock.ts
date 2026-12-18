import type { DoseStatus, PersonStatus } from '../api/types'
/** status: Round 1 timeline state; apiStatus: the schedule engine's status when the record came from the API. */
export type Dose = { vaccine: string; dose: string; date: string; place: string; source: string; status: 'done' | 'due' | 'overdue' | 'missed'; apiStatus?: DoseStatus }
export type Person = { name: string; age: string; relation: string; id: string; status: PersonStatus; next: string; doses: Dose[]; gen: number; parents?: string[]; spouse?: string; ageYears?: number; rawRelation?: string }
export const household: Person[] = [
  { name: 'Rina Akter', age: '32', relation: 'You · account owner', id: 'TT-2048-0312', gen: 1, spouse: 'TT-1082-4951', status: 'up_to_date', next: 'All caught up', doses: [{ vaccine: 'Td', dose: 'Dose 3', date: '12 Aug 2025', place: 'Mugda Ward 7 Clinic', source: 'clinic', status: 'done' }] },
  { name: 'Karim Akter', age: '38', relation: 'Husband · in Dubai', id: 'TT-1082-4951', gen: 1, spouse: 'TT-2048-0312', parents: ['TT-7701-6204'], status: 'up_to_date', next: 'All caught up', doses: [{ vaccine: 'Td', dose: 'Dose 2', date: '04 Jun 2025', place: 'Mugda Ward 7 Clinic', source: 'clinic', status: 'done' }] },
  { name: 'Abdul Karim', age: '67', relation: 'Father-in-law', id: 'TT-7701-6204', gen: 0, status: 'due_soon', next: 'Flu shot · in 5 days', doses: [{ vaccine: 'Influenza', dose: 'Annual', date: '10 Dec 2026', place: 'Mugda Ward 7 Clinic', source: 'self-reported', status: 'due' }] },
  { name: 'Rafi Akter', age: '9', relation: 'Son', id: 'TT-2017-0834', gen: 2, parents: ['TT-2048-0312', 'TT-1082-4951'], status: 'due_soon', next: 'Rabies dose 3 · tomorrow', doses: [{ vaccine: 'Rabies PEP', dose: 'Dose 1', date: '28 Nov 2026', place: 'Mugda Medical College Hospital', source: 'clinic', status: 'done' }, { vaccine: 'Rabies PEP', dose: 'Dose 2', date: '01 Dec 2026', place: 'Mugda Medical College Hospital', source: 'clinic', status: 'done' }, { vaccine: 'Rabies PEP', dose: 'Dose 3', date: 'Tomorrow · 06 Dec', place: 'Mugda Medical College Hospital', source: 'clinic', status: 'due' }] },
  { name: 'Nusrat Akter', age: '14', relation: 'Daughter', id: 'TT-2012-7716', gen: 2, parents: ['TT-2048-0312', 'TT-1082-4951'], status: 'up_to_date', next: 'All caught up', doses: [{ vaccine: 'HPV', dose: 'Dose 1', date: '03 Sep 2026', place: 'Mugda Ward 7 Clinic', source: 'clinic', status: 'done' }] },
  { name: 'Baby Akter', age: '6 days', relation: 'Newborn daughter', id: 'TT-2026-1201', gen: 2, parents: ['TT-2048-0312', 'TT-1082-4951'], status: 'due', next: 'BCG + OPV-0 · due now', doses: [{ vaccine: 'BCG', dose: 'Birth dose', date: 'Due now', place: 'Mugda Ward 7 Clinic', source: 'self-reported', status: 'overdue' }, { vaccine: 'OPV', dose: 'Dose 0', date: 'Due now', place: 'Mugda Ward 7 Clinic', source: 'self-reported', status: 'overdue' }] }
]
export const clinicRows = [
  { name: 'Sadia Rahman', age: 2, vaccine: 'MR · Dose 1', days: 12, phone: '017XX-XXX-482' },
  { name: 'Mahir Hossain', age: 1, vaccine: 'Pentavalent · Dose 3', days: 9, phone: '018XX-XXX-216' },
  { name: 'Baby Akter', age: 0, vaccine: 'BCG + OPV-0', days: 6, phone: '017XX-XXX-482' },
  { name: 'Sumaiya Islam', age: 4, vaccine: 'MR · Dose 2', days: 5, phone: '019XX-XXX-904' },
  { name: 'Rafi Akter', age: 9, vaccine: 'Rabies · Dose 3', days: 1, phone: '017XX-XXX-482' },
  { name: 'Nabil Ahmed', age: 3, vaccine: 'DPT booster', days: 1, phone: '016XX-XXX-771' },
  { name: 'Ayesha Begum', age: 7, vaccine: 'Td · Dose 2', days: 3, phone: '018XX-XXX-033' },
  { name: 'Tanim Chowdhury', age: 1, vaccine: 'OPV · Dose 2', days: 2, phone: '015XX-XXX-140' },
  { name: 'Farhan Kabir', age: 5, vaccine: 'MR · Dose 1', days: 2, phone: '017XX-XXX-554' },
  { name: 'Jannat Akter', age: 2, vaccine: 'Pentavalent · Dose 2', days: 1, phone: '019XX-XXX-687' }
]
export const hospitals = [{ name: 'Mugda Medical College Hospital', distance: '1.2 km', open: 'Open 24 hours' }, { name: 'Mugda General Hospital', distance: '2.4 km', open: 'Open until 8:00 PM' }, { name: 'Dhaka Shishu Hospital', distance: '7.8 km', open: 'Open 24 hours' }]
export const scannedCardFields = [{ label: 'Vaccine', value: 'Pentavalent', confidence: '96%' }, { label: 'Dose', value: 'Dose 2', confidence: '91%' }, { label: 'Date given', value: '14 March 2025', confidence: '84%' }]

