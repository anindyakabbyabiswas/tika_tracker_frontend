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

/* ---------- Partner portals (sample data) ---------- */
export type WorkerStatus = 'compliant' | 'due' | 'overdue' | 'private'
export type Worker = { name: string; empId: string; dept: string; status: WorkerStatus; next: string }
export const employer = { name: 'Meghna Knitwear Ltd', site: 'Gazipur factory', workers: 1240, pricePerWorker: 25 }
export const departments = [
  { name: 'Sewing', workers: 610, covered: 71 },
  { name: 'Cutting', workers: 214, covered: 84 },
  { name: 'Finishing', workers: 268, covered: 80 },
  { name: 'Quality & admin', workers: 96, covered: 90 },
  { name: 'Canteen', workers: 52, covered: 63 }
]
export const companyPolicy = [
  { vaccine: 'Td (tetanus-diphtheria)', who: 'All workers', note: 'Workplace injury risk' },
  { vaccine: 'Hepatitis B', who: 'Canteen and medical room staff', note: 'Food and blood exposure' },
  { vaccine: 'Typhoid', who: 'Canteen staff', note: 'Food handling' },
  { vaccine: 'Seasonal flu', who: 'Optional, offered yearly', note: 'Fewer sick days' }
]
export const workers: Worker[] = [
  { name: 'Shirin Akhter', empId: 'MK-04821', dept: 'Sewing', status: 'overdue', next: 'Td · Dose 2 (14 days late)' },
  { name: 'Rokeya Begum', empId: 'MK-03310', dept: 'Sewing', status: 'due', next: 'Td · Dose 3 · 12 Dec' },
  { name: 'Mizanur Rahman', empId: 'MK-01977', dept: 'Cutting', status: 'compliant', next: 'Td booster · 2031' },
  { name: 'Nasima Khatun', empId: 'MK-05502', dept: 'Canteen', status: 'overdue', next: 'Hepatitis B · Dose 2 (9 days late)' },
  { name: 'Jahanara Parvin', empId: 'MK-02246', dept: 'Finishing', status: 'compliant', next: 'All required doses done' },
  { name: 'Abul Hossain', empId: 'MK-00418', dept: 'Quality & admin', status: 'private', next: 'Worker has not shared details' },
  { name: 'Sumi Das', empId: 'MK-06013', dept: 'Sewing', status: 'due', next: 'Td · Dose 1 · 15 Dec' },
  { name: 'Kamal Uddin', empId: 'MK-03877', dept: 'Canteen', status: 'due', next: 'Typhoid · 18 Dec' },
  { name: 'Lovely Akter', empId: 'MK-04409', dept: 'Finishing', status: 'compliant', next: 'All required doses done' },
  { name: 'Rashed Mia', empId: 'MK-01205', dept: 'Cutting', status: 'overdue', next: 'Td · Dose 2 (5 days late)' }
]

export type Traveller = { name: string; age: number; id: string; acwy?: { date: string; type: 'conjugate' | 'polysaccharide' }; flu?: string }
export const agency = { name: 'Baitul Safar Hajj & Umrah', licence: 'Sample licence · Dhaka', pricePerTraveller: 300 }
export const travelGroups = [
  { id: 'hajj-a', label: 'Hajj 2027 · Group A', departs: '2027-05-10', travellers: 45 },
  { id: 'umrah-feb', label: 'Umrah · February', departs: '2027-02-08', travellers: 28 }
]
export const travellers: Record<string, Traveller[]> = {
  'hajj-a': [
    { name: 'Md. Abdul Karim', age: 67, id: 'TT-7701-6204', acwy: { date: '2026-11-20', type: 'conjugate' }, flu: '2026-11-20' },
    { name: 'Rahima Khatun', age: 61, id: 'TT-6512-1180', acwy: { date: '2023-02-14', type: 'polysaccharide' } },
    { name: 'Golam Mostafa', age: 58, id: 'TT-6803-2291', acwy: { date: '2024-06-02', type: 'conjugate' }, flu: '2026-10-30' },
    { name: 'Hasina Begum', age: 55, id: 'TT-7104-0057' },
    { name: 'Anwar Hossain', age: 49, id: 'TT-7709-3318', acwy: { date: '2022-01-10', type: 'conjugate' } },
    { name: 'Fatema Zohra', age: 44, id: 'TT-8202-4410', acwy: { date: '2026-09-15', type: 'conjugate' } },
    { name: 'Nurul Islam', age: 72, id: 'TT-5408-7765' }
  ],
  'umrah-feb': [
    { name: 'Shahidul Alam', age: 52, id: 'TT-7406-1123', acwy: { date: '2026-12-01', type: 'conjugate' } },
    { name: 'Morium Nesa', age: 47, id: 'TT-7911-2208', acwy: { date: '2025-12-20', type: 'conjugate' }, flu: '2026-11-02' },
    { name: 'Tariqul Islam', age: 39, id: 'TT-8705-9931' }
  ]
}
