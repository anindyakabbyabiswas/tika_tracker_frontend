/** Mirrors the backend's Pydantic schemas (tika_tracker_backend/app/schemas). */
export type DoseStatus = 'given' | 'upcoming' | 'due_soon' | 'due' | 'overdue' | 'missed'
export type PersonStatus = 'up_to_date' | 'due_soon' | 'due' | 'overdue'
export type DoseSource = 'clinic' | 'scan' | 'self_report'
export type AccessLevel = 'self' | 'manage' | 'view' | 'clinic'
export type Role = 'family' | 'clinic' | 'employer' | 'agency' | 'admin'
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
  other_doses?: OtherDose[]
}
export interface OtherDose { vaccine_code: string; vaccine: LocalisedName; dose_no: number; date: string; source: string; product: string | null; batch: string | null }
export type FamilyMember = PersonOut & {
  relation: Relation; is_caregiver_of_me: boolean; i_am_caregiver: boolean; access: AccessLevel
  generation: number; parents: string[]; spouse: string | null; status: PersonStatus; next: NextDose | null
}
export type FamilyOut = { today: string; me: string; members: FamilyMember[]; up_to_date: number; total: number }
export type MeOut = { role: Role; display_name: string; tika_id: string | null; name_en: string | null; name_bn: string | null; clinic_id: string | null; agency_id: string | null }
export type TokenOut = { token: string; role: Role }
/** GET /auth/me (SRS 3.13). */
export type MeAccount = {
  display_name: string; role: Role; phone_masked: string | null; phone_verified: boolean; tika_id: string | null
  clinic_id: string | null; agency_id: string | null; admin_role: AdminRole | null
  org: { id: string; type: 'clinic' | 'employer' | 'agency'; name: string; status: OrgStatus } | null; created_at: string
}
export type DemoAccounts = { password: string; accounts: { phone: string; display_name: string; role: Role; detail: string | null }[] }

export type NewRelation = 'self' | 'child' | 'spouse' | 'parent' | 'sibling' | 'cared_for'
export type RegisterIn = {
  name_en: string; name_bn: string; dob: string; sex: 'F' | 'M' | 'X'; id_type: 'nid' | 'brn' | 'none'; id_number: string | null
  relation: NewRelation; phone: string | null; consent_family_share: boolean; consent_clinic_share: boolean
  their_consent: boolean; confirm_new: boolean; clinic_ids?: string[]
}
export type DuplicateCandidate = {
  tika_id: string | null; name: LocalisedName; birth_year: number; area: string | null; score: number; reason: 'id' | 'name_dob'; in_my_family: boolean
}
export type RegisterOut = { status: 'created' | 'claimed' | 'possible_duplicate'; person: PersonOut | null; candidates: DuplicateCandidate[] }
export type LinkOut = { status: 'already_linked' | 'pending' | 'invited'; message: string }
export type ConsentOut = { id: string; scope: 'family_share' | 'clinic_share' | 'agency_status' | 'employer_status' | 'manage' | 'view'; granted_to: string; granted_at: string; withdrawn_at: string | null; grantee_name?: string | null }
export type Vaccine = { code: string; name: LocalisedName; min_dose: number; max_dose: number }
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

// Admin panel, plans and manual payments (UC-6). Amounts are in Taka.
export type AdminRole = 'super_admin' | 'verification_officer' | 'finance_officer' | 'content_reviewer'
export type PlanCode = 'family_plus' | 'clinic' | 'employer' | 'pilgrimage'
export type GrantReason = 'pilot' | 'demo' | 'ngo_sponsor' | 'telco_sponsor' | 'hardship' | 'partner'
export type PayMethod = 'bank_draft' | 'bank_transfer' | 'cheque' | 'mobile_wallet'
export type SubState = 'trial' | 'pending_payment' | 'active' | 'past_due' | 'suspended' | 'cancelled'
export type OrgStatus = 'pending' | 'info_requested' | 'approved' | 'rejected' | 'suspended'
export type PlanOut = { code: PlanCode; version: number; name: string; price: number; unit: 'month' | 'worker_month' | 'traveller'; owner_type: string; active: boolean }
export type SubscriptionOut = {
  id: string; owner_kind: 'person' | 'org'; owner_name: string; owner_ref: string; plan_code: PlanCode; plan_name: string
  state: SubState; source: 'payment' | 'invoice' | 'admin_grant' | 'trial'; period_start: string | null; period_end: string | null
  grant_reason: GrantReason | null; grant_ends_at: string | null
}
export type PaymentBrief = { id: string; method: PayMethod; reference_id: string; amount: number; paid_on: string; status: 'submitted' | 'verified' | 'rejected'; reason: string | null; has_proof: boolean; created_at: string }
export type PaymentRow = PaymentBrief & { invoice_id: string; invoice_number: string; invoice_amount: number; owner_name: string; plan_name: string }
export type InvoiceOut = { id: string; number: string; owner_name: string; plan_code: PlanCode; plan_name: string; quantity: number; amount: number; status: 'open' | 'pending_verification' | 'paid' | 'void'; created_at: string; paid_at: string | null; payments: PaymentBrief[] }
export type BillingMe = { owner_kind: 'person' | 'org'; owner_name: string; org_status: string | null; plan: SubscriptionOut | null; invoices: InvoiceOut[]; plans: PlanOut[] }
export type OrgDoc = { id: string; kind: string; file_name: string | null; mime: string | null; size_bytes: number | null; uploaded_at: string }
export type OrgOut = {
  id: string; type: 'clinic' | 'employer' | 'agency'; name: string; address: string | null; contact_name: string; contact_phone_masked: string | null
  licence_no: string | null; status: OrgStatus; created_at: string; plan: SubscriptionOut | null; documents: OrgDoc[]
  decisions: { decision: string; reason: string | null; at: string }[]
}
export type AdminOverview = {
  pending_orgs: number; info_requested_orgs: number; active_orgs: Record<string, number>; paying: number; granted: number; trials: number
  mrr: number; payments_waiting: number; payments_rejected: number; sms_sent_30d: number; sms_cost_30d: number; open_handoffs: number; grants_ending_7d: number
}
export type PersonFound = { tika_id: string; name: LocalisedName; birth_year: number; has_account: boolean; family_links: number; consents: number; plan: SubscriptionOut | null }

// ---------- Pilgrimage agency portal (FR-REC-02) ----------
export type HajjStatus = 'ready' | 'missing' | 'expired' | 'late'
export type AgencyGroup = { id: string; label: string; departs: string; size: number; deadline: string; days_left: number; on_record: number; shared: number }
export type HajjRule = { rules_version: string; conjugate_years: number; polysaccharide_years: number; min_days_before_arrival: number }
export type AgencyOverview = { agency: { id: string; name: string; licence: string | null; today: string }; rule: HajjRule; groups: AgencyGroup[] }
export type TravellerRow = {
  tika_id: string; name: LocalisedName; age_years: number; status: HajjStatus
  acwy_given: string | null; acwy_product: 'conjugate' | 'polysaccharide' | null; valid_until: string | null; flu_recent: boolean
}
export type GroupDetail = { group: AgencyGroup; ready: number; not_ready: number; not_shared: number; rows: TravellerRow[] }
export type TravelNudgeOut = { people: number; sms: number; no_contact: number; skipped: number }

// ---------- Campaigns (FR-NEW-02) ----------
export type CampaignStatus = 'scheduled' | 'running' | 'ended' | 'cancelled'
export type CampaignOut = {
  id: string; vaccine_code: string; vaccine: LocalisedName; title: LocalisedName; area: string; age_min_days: number; age_max_days: number
  sex: 'F' | 'M' | null; start_date: string; end_date: string; status: CampaignStatus; flagged: number; notified: number
  created_at: string; cancel_reason: string | null
}
export type CampaignCreated = CampaignOut & { sms_sent: number; queued_for_morning: boolean }
export type CampaignArea = { area: string; people: number }
export type CampaignPreview = { eligible: number; reachable: number }

// ---------- organisation rosters (SRS 3.14, FR-ORG-01..09) ----------
export type Sharing = 'waiting' | 'shared' | 'declined' | 'stopped'
export type OrgInfo = { id: string; name: string; today: string }
export type EmployeeRow = {
  id: string; name: string; staff_no: string | null; department: string | null; phone_masked: string | null; sharing: Sharing; added_at: string
  tika_id: string | null; status: PersonStatus | null; next: NextDose | null
}
export type Department = { name: string; total: number; shared: number; up_to_date: number }
export type EmployeesOut = { org: OrgInfo; total: number; shared: number; waiting: number; up_to_date: number; need_action: number; departments: Department[]; rows: EmployeeRow[] }
export type ClientRow = { id: string; name: string; booking_ref: string | null; group_id: string; group_label: string; phone_masked: string | null; sharing: Sharing; added_at: string; tika_id: string | null }
export type ClientsOut = { total: number; shared: number; waiting: number; rows: ClientRow[] }
export type PatientRow = {
  tika_id: string; name: LocalisedName; age_years: number; sex: 'F' | 'M' | 'X'; area: string | null; guardian_name: string | null
  phone_masked: string | null; has_account: boolean; status: PersonStatus; next: NextDose | null
}
export type PatientRequest = { id: string; name: string; phone_masked: string | null; sharing: Sharing; added_at: string }
export type PatientsOut = { clinic: OrgInfo; total: number; rows: PatientRow[]; requests: PatientRequest[] }
export type PatientCreated = { status: 'created' | 'possible_duplicate'; patient: PatientRow | null; candidates: DuplicateCandidate[] }
export type ShareChoice = { tika_id: string; name: LocalisedName; is_me: boolean }
export type ShareRequest = {
  id: string; org_name: string; org_type: 'clinic' | 'employer' | 'agency'; kind: 'employee' | 'client' | 'patient'; name_given: string
  group_label: string | null; departs: string | null; created_at: string; choices: ShareChoice[]
}

// ---------- reference vaccine prices (SRS 3.15.6, FR-PRC-01..04) ----------
export type PriceType = 'govt_funded' | 'govt_procurement' | 'private_retail' | 'hospital' | 'clinic' | 'wholesale' | 'manufacturer_listed' | 'unclassified'
export type PriceVerification = 'unverified' | 'verified' | 'disputed' | 'withdrawn'
export type PriceAvailability = 'available' | 'unavailable' | 'unknown'
export type ManualResearchStatus = 'not_researched' | 'not_found_bd' | 'not_marketed_bd' | 'govt_programme_only' | 'specialised_channel'
export type ResearchStatus = 'verified' | 'observed_unverified' | ManualResearchStatus
export type PriceSourceOut = { id: string; name: string; url: string | null; kind: string }
export type PriceObservation = {
  id: string; vaccine_code: string; product_id: string | null; brand_label: string; formulation_note: string | null
  mapping_status: 'confirmed' | 'to_verify'; price_type: PriceType; currency: 'BDT'; price_min: number; price_max: number
  unit: 'dose' | 'pack' | 'unknown'; pack_size: number | null; includes_admin_fee: 'yes' | 'no' | 'unknown'
  source: PriceSourceOut | null; source_url: string | null; source_note: string | null; observed_on: string
  availability: PriceAvailability; verification: PriceVerification; verified_at: string | null; verification_note: string | null
  valid_from: string | null; valid_until: string | null
}
export type VaccinePrices = { vaccine_code: string; vaccine: LocalisedName; research_status: ResearchStatus; research_note: string | null; observations: PriceObservation[]; disclaimer: string }
export type PricingOverviewRow = { vaccine_code: string; vaccine: LocalisedName; catalogue_status: 'draft' | 'approved' | 'archived'; research_status: ResearchStatus; research_note: string | null; observations: number; verified: number; unverified: number; disputed: number; mapping_to_verify: number }
export type PricingOverview = { vaccines: number; with_observations: number; without_observations: number; observations: number; verified: number; rows: PricingOverviewRow[] }

// Clinic > Vaccines (FR-CVM-01/02, FR-PRC-05/06). Money in BDT.
export type OfferAvailability = 'available' | 'out_of_stock' | 'paused'
export interface ClinicOffer { availability: OfferAvailability; price: number | null; admin_fee: number | null; consultation_fee: number | null; package_price: number | null; discount: number | null; epi_free: boolean; active: boolean; updated_at: string | null }
export interface ClinicVaccineRow { code: string; name: LocalisedName; category: string; catalogue_status: string; reference: { status: string; observations: number; verified: number; min: number | null; max: number | null }; offer: ClinicOffer | null }
export interface ClinicVaccinesOut { clinic_id: string; disclaimer: string; rows: ClinicVaccineRow[] }
export interface ClinicPriceHistoryOut { rows: { price: number | null; admin_fee: number | null; consultation_fee: number | null; package_price: number | null; discount: number | null; epi_free: boolean; changed_at: string }[] }

// Clinic > Stock (FR-INV-01..04) and giving from stock (FR-CVM-05).
export type LotState = 'ok' | 'expiring' | 'expired' | 'recalled' | 'quarantined' | 'empty'
export interface StockLotRow { id: string; vaccine_code: string; vaccine: LocalisedName; brand: string; lot_no: string; expires_on: string; supplier: string | null; status: string; balance: number; state: LotState }
export interface StockOut { today: string; lots: StockLotRow[]; vaccines: { vaccine_code: string; vaccine: LocalisedName; usable: number; threshold: number; low: boolean }[]; expiring_soon: number; expired_with_stock: number }
export interface StockProduct { id: string; vaccine_code: string; vaccine: LocalisedName; brand: string }
export interface GiveLot { id: string; brand: string; lot_no: string; expires_on: string; balance: number }

// In-app notifications (FR-NTF-01..04).
export interface NotificationOut {
  id: string; kind: string; title: LocalisedName; body: LocalisedName
  link: string | null; person_id: string | null; read_at: string | null; created_at: string
}
export interface NotificationsOut { unread: number; items: NotificationOut[] }

// Admin > Catalogue review (FR-CAT) and the shared vaccine detail.
export type CatalogueStatus = 'draft' | 'approved' | 'archived'
export interface CatalogueReviewRow { code: string; name: LocalisedName; category: string; status: CatalogueStatus; has_facts: boolean; sources: number; oldest_source_check: string | null; recheck_due: boolean; reviewed_at: string | null; can_approve: boolean }
export interface CatalogueReviewList { rows: CatalogueReviewRow[]; drafts: number; approved: number; archived: number; recheck_due: number }
export interface CatalogueChangeRow { action: string; before_status: string | null; after_status: string | null; reason: string | null; decided_at: string | null }
export interface CatalogueSourceOut { organisation: string; title: string; url: string | null; published_on: string | null; guideline_version: string | null; country: string | null; field_group: string }
export interface VaccineDetail {
  code: string; name: LocalisedName; generic_name: string | null; abbreviation: string | null; category: string; bd_class: string; route: string | null
  purpose_en: string | null; purpose_bn: string | null; recommended_age_en: string | null; contraindications_en: string | null; precautions_en: string | null
  common_side_effects_en: string | null; serious_reactions_en: string | null; pregnancy_note_en: string | null; breastfeeding_note_en: string | null
  storage_en: string | null; eligibility_en: string | null; country_notes_en: string | null; schedule_series: string[]; reviewed_at: string | null
  antigens: { disease_code: string; disease: LocalisedName; antigen_label: string | null }[]
  products: { id: string; brand: string; manufacturer: string | null; formulation: string | null; presentation: string | null; dose_volume: string | null; licensed_bd: string }[]
  sources: CatalogueSourceOut[]
}
export interface CatalogueList { total: number; vaccines: { code: string; name: LocalisedName; abbreviation: string | null; category: string; bd_class: string; diseases: LocalisedName[] }[] }

export interface PlanItemOut { vaccine_code: string; vaccine: LocalisedName; status: 'interested' | 'planned' | 'deferred' | 'declined' | 'contraindicated'; note: string | null; updated_at: string }

export interface ClinicChoice { id: string; name: string; ward: string; hours: string | null }

// ---------- Find a clinic, booking, clinic sessions (FR-MYV-06, FR-APT-01, FR-CVM-04) ----------
export interface ClinicOfferRow {
  clinic_id: string; name: string; ward: string; phone: string | null; hours: string | null
  availability: 'available' | 'out_of_stock' | 'paused'; in_stock: boolean | null
  price: number | null; admin_fee: number | null; epi_free: boolean; next_free_slot: string | null
}
export interface FindClinicOut { vaccine_code: string; vaccine: LocalisedName; clinics: ClinicOfferRow[]; notice_en: string; notice_bn: string }
export interface SlotRow { start: string; end: string; free: number }
export type ApptStatus = 'booked' | 'cancelled' | 'attended' | 'no_show'
export interface AppointmentRow {
  id: string; tika_id: string; person: LocalisedName; clinic_id: string; clinic_name: string; clinic_phone: string | null
  vaccine_code: string; vaccine: LocalisedName; slot_start: string; slot_end: string; status: ApptStatus; reason: string | null; can_cancel: boolean
}
export interface SessionRow {
  id?: string; vaccine_code: string | null; date: string | null; weekday: number | null
  opens: string; closes: string; slot_minutes: number; capacity: number
}
export interface ClinicApptRow {
  id: string; slot_start: string; slot_end: string; status: ApptStatus; vaccine_code: string; vaccine: LocalisedName
  tika_id: string | null; person: LocalisedName | null; reason: string | null
}
export interface ClinicApptsOut { today: string; rows: ClinicApptRow[] }
