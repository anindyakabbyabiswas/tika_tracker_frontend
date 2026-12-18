/** Mirrors the backend's Pydantic schemas (tika_tracker_backend/app/schemas). */
export type DoseStatus = 'given' | 'upcoming' | 'due_soon' | 'due' | 'overdue' | 'missed'
export type PersonStatus = 'up_to_date' | 'due_soon' | 'due' | 'overdue'
export type DoseSource = 'clinic' | 'scan' | 'self_report'
export type AccessLevel = 'self' | 'manage' | 'view' | 'clinic'
export type Role = 'family' | 'clinic' | 'agency' | 'admin'
export type Relation = 'self' | 'husband' | 'wife' | 'spouse' | 'son' | 'daughter' | 'child' | 'father' | 'mother' | 'parent'
  | 'father_in_law' | 'mother_in_law' | 'parent_in_law' | 'brother' | 'sister' | 'sibling' | 'cared_for' | 'caregiver' | 'linked'

export type LocalisedName = { en: string; bn: string }
export type GivenDose = { date: string; place: string | null; source: DoseSource; product: string | null }
export type ScheduleItem = {
  vaccine_code: string; vaccine: LocalisedName; dose_no: number; label: string; due_date: string | null
  status: DoseStatus; days_overdue: number; given: GivenDose | null
}
export type NextDose = { vaccine_code: string; vaccine: LocalisedName; dose_no: number; label: string; due_date: string; status: DoseStatus }

export type PersonOut = {
  tika_id: string; name_en: string; name_bn: string; dob: string; age_years: number; age_days: number
  sex: 'F' | 'M' | 'X'; area: string | null
}
export type AlertRecipient = { tika_id: string | null; name_en: string | null; name_bn: string | null; role: 'first' | 'escalation' }
export type ProfileOut = PersonOut & {
  status: PersonStatus; next: NextDose | null; doses: ScheduleItem[]; alert_recipients: AlertRecipient[]; access: AccessLevel; today: string
}
export type FamilyMember = PersonOut & {
  relation: Relation; is_caregiver_of_me: boolean; i_am_caregiver: boolean; access: AccessLevel
  generation: number; parents: string[]; spouse: string | null; status: PersonStatus; next: NextDose | null
}
export type FamilyOut = { today: string; me: string; members: FamilyMember[]; up_to_date: number; total: number }
export type MeOut = { role: Role; display_name: string; tika_id: string | null; name_en: string | null; name_bn: string | null; clinic_id: string | null; agency_id: string | null }
export type TokenOut = { token: string; role: Role; new_account: boolean; tika_id: string | null; clinic_id: string | null; agency_id: string | null }

export type NewRelation = 'self' | 'child' | 'spouse' | 'parent' | 'sibling' | 'cared_for'
export type RegisterIn = {
  name_en: string; name_bn: string; dob: string; sex: 'F' | 'M' | 'X'; id_type: 'nid' | 'brn' | 'none'; id_number: string | null
  relation: NewRelation; phone: string | null; consent_family_share: boolean; consent_clinic_share: boolean
  their_consent: boolean; confirm_new: boolean
}
export type DuplicateCandidate = {
  tika_id: string | null; name: LocalisedName; birth_year: number; area: string | null; score: number; reason: 'id' | 'name_dob'; in_my_family: boolean
}
export type RegisterOut = { status: 'created' | 'claimed' | 'possible_duplicate'; person: PersonOut | null; candidates: DuplicateCandidate[] }
export type LinkOut = { status: 'already_linked' | 'pending' | 'invited'; message: string }
export type ConsentOut = { id: string; scope: 'family_share' | 'clinic_share' | 'agency_status' | 'manage' | 'view'; granted_to: string; granted_at: string; withdrawn_at: string | null }
export type Vaccine = { code: string; name: LocalisedName; max_dose: number }
export type ScanRow = {
  vaccine_text: string; vaccine_code: string | null; dose_no: number | null; date: string | null; place: string
  confidence: { vaccine: number; dose: number; date: number }; low: ('vaccine' | 'dose' | 'date')[]
}
export type ScanOut = { rows: ScanRow[]; provider: 'gemini' | 'openrouter' | 'sample'; name_guess: string | null; name_reader: 'ollama' | 'tesseract' | 'none'; low_confidence: number }
export type DosesOut = { results: { vaccine_code: string; dose_no: number; outcome: string }[]; saved: number; kept_clinic: number }

// Ask Tika (UC-4)
export type Citation = { n: string; title: string; publisher: string | null; url: string | null; version_date: string | null }
export type AlertCandidate = { name_en: string; name_bn: string; role: 'first' | 'escalation' }
export type AskOut = {
  kind: 'answer' | 'emergency' | 'off_topic' | 'no_info' | 'unavailable' | 'referral'
  text: string; language: 'bn' | 'en'; citations: Citation[]; handoff_offered: boolean; cached: boolean; log_id: string | null
  emergency: { kind: 'emergency' | 'bite'; number: string; helpline: string; notify: AlertCandidate | null; countdown_seconds: number } | null
}
export type EmergencyAlertOut = { status: 'sent' | 'already_sent' | 'no_recipient'; notified: AlertCandidate | null }
export type HandoffOut = { id: string; clinic: string }

// Rabies mode, SMS log, demo clock (UC-3)
export type Facility = { id: string; name: string; ward: string; services: string[]; hours: string | null; phone: string | null; distance_km: number | null }
export type PepCourseOut = { tika_id: string; start_date: string; facility: Facility | null; doses: ScheduleItem[]; created: boolean }
export type SmsOut = { id: string; kind: string; to_name: { en: string; bn: string }; about_name: { en: string; bn: string }; body_en: string; body_bn: string; send_at: string; status: string; channel: string }
export type ClockOut = { now: string; today: string; offset_minutes: number; sent: number }

// Clinic dashboard and hand-off queue (UC-5)
export type OverdueRow = {
  tika_id: string; name: LocalisedName; age_years: number; vaccine_code: string; vaccine: LocalisedName; dose_no: number
  label: string; due_date: string; days_overdue: number; phone_masked: string | null; linked_family: boolean
}
export type ClinicOverview = {
  clinic: { id: string; name: string; ward: string; today: string }
  overdue_children: number; overdue_adults: number; adults_due_week: number; confirmed_today: number; open_handoffs: number
  rows: OverdueRow[]
}
export type NudgeOut = { people: number; sms: number; no_contact: number; skipped: number }
export type HandoffRow = { id: string; tika_id: string | null; name: LocalisedName | null; question: string; status: string; answer: string | null; created_at: string }
export type HandoffAnswerOut = { id: string; status: string; sms: number }
