/**
 * Every visible string, in English and Bangla (NFR-USE-01). `bn` is typed against `en`, so a missing Bangla
 * string is a build error. Bangla text needs a review by a native speaker before the demo (SRS 12.1).
 */
const en = {
  // Shell and navigation (Round 1 keys)
  home: 'Home', family: 'Family', scan: 'Scan', alerts: 'Alerts', profile: 'Profile', upNext: 'Up next', allCaught: 'All caught up',
  familyTitle: 'Your family', rabies: 'Animal bite', title: 'Every dose, together', dueToday: 'Due today', dueSoon: 'Due soon',
  overdue: 'Overdue', seeAll: 'See all', quickActions: 'Quick actions', scanCard: 'Scan old EPI card', reminders: 'Reminder preview',
  clinicView: 'Partner portals', familyApp: 'Family app',

  offlineSample: 'Offline: showing sample data',
  status: { up_to_date: 'Up to date', due_soon: 'Due soon', due: 'Due today', overdue: 'Needs attention' },
  doseStatus: { given: 'Completed', upcoming: 'Upcoming', due_soon: 'Due soon', due: 'Due now', overdue: 'Overdue', missed: 'Missed' },
  source: { clinic: 'clinic', scan: 'scan', self_report: 'self-reported' },
  relation: {
    self: 'You', husband: 'Husband', wife: 'Wife', spouse: 'Spouse', son: 'Son', daughter: 'Daughter', child: 'Child',
    father: 'Father', mother: 'Mother', parent: 'Parent', father_in_law: 'Father-in-law', mother_in_law: 'Mother-in-law',
    parent_in_law: 'Parent-in-law', brother: 'Brother', sister: 'Sister', sibling: 'Sibling', cared_for: 'In your care',
    caregiver: 'Caregiver', linked: 'Linked',
  },
  accountOwner: 'account owner',
  mainCaregiver: 'Main caregiver',
  you: '(you)',
  when: { today: 'today', tomorrow: 'tomorrow', inDays: 'in {n} days', daysAgo: '{n} days ago', yesterday: 'yesterday' },
  age: { days: '{n} days', months: '{n} months', years: '{n}' },
  ageYearsSuffix: 'years',

  greeting: { morning: 'Good morning', afternoon: 'Good afternoon', evening: 'Good evening' },
  homeS: {
    checkIn: 'Here’s your family’s vaccination check-in.', household: 'YOUR HOUSEHOLD', tapAnyone: 'Tap anyone to see their vaccines',
    legendGood: 'Up to date', legendToday: 'Due today', legendSoon: 'Coming up', legendLate: 'Needs attention',
    viewAll: 'View all', familyHealth: 'Family health', updatedNow: 'Last updated just now', ofUpToDate: 'of {n}\nup to date',
    needAttention: '{n} members need attention. You’ve got this.', allGood: 'Everyone is up to date. Well done.',
    oneNeedsAttention: 'One member needs attention. You’ve got this.',
    familyOverview: 'View family overview', addFromCard: 'Add a dose from a paper card', seeWhatFamilyGets: 'See what your family receives',
    animalBite: 'Animal bite?', firstAidGuide: 'First aid and urgent care guide', tip: 'A little tip',
    tipText: 'Take a photo of old cards to keep a backup in one place.', nothingNext: 'Nothing is due right now.', openAlerts: 'Open alerts',
  },
  familyS: {
    eyebrow: 'HOUSEHOLD', subtitle: '{n} people, one shared view. Tap anyone to see their vaccine card.', openRecord: 'Open record',
    add: 'Add a family member', addSub: 'Invite them or add a child', privacyTitle: 'Family access stays in your hands',
    privacyText: 'Choose who can see each person’s record, and change it anytime.', manageAccess: 'Manage access',
  },
  profileS: {
    ageEyebrow: 'AGE', subtitle: 'Vaccination record and upcoming doses.', next: 'Next', showQr: 'Show the QR code below at the clinic.',
    openRabies: 'Open rabies guide', seeReminder: 'See the reminder', caughtUp: 'All caught up',
    caughtUpText: 'Nothing is due right now. You will get a reminder before the next dose.', tikaId: 'TIKA ID',
    verified: 'Verified record', digitalCard: 'Digital card', timeline: 'Vaccine timeline', addFromCard: 'Add dose from a card',
    whoGetsAlerts: 'Who gets alerts', firstReminder: 'First reminder', ifMissed: 'Only if a dose is missed',
    manageAlerts: 'Manage alert access', needHelp: 'Need help?', clinicCanScan: 'Your clinic can scan this QR to confirm a dose.',
    loading: 'Loading record…', noDoses: 'No doses recorded yet.',
  },
  cardS: {
    eyebrow: 'PERSONAL VACCINE RECORD', title: 'Digital vaccine card', subtitle: 'A portable copy of the doses on file.',
    verified: 'VERIFIED', recordFor: 'VACCINE RECORD FOR', recorded: 'Recorded doses', none: 'No completed doses have been added yet.',
    disclaimer: 'This card is a demo record using sample data. Confirm doses with your health worker.', print: 'Download / print card',
  },
}

export type Dictionary = typeof en
type DeepString<T> = { [K in keyof T]: T[K] extends string ? string : DeepString<T[K]> }

const bn: DeepString<Dictionary> = {
  home: 'হোম', family: 'পরিবার', scan: 'স্ক্যান', alerts: 'সতর্কতা', profile: 'প্রোফাইল', upNext: 'পরবর্তী টিকা', allCaught: 'সব টিকা সম্পন্ন',
  familyTitle: 'আপনার পরিবার', rabies: 'পশুর কামড়', title: 'পরিবারের সবার টিকা, একসাথে', dueToday: 'আজ টিকা', dueSoon: 'শীঘ্রই টিকা',
  overdue: 'বাকি আছে', seeAll: 'সব দেখুন', quickActions: 'দ্রুত কাজ', scanCard: 'পুরনো ইপিআই কার্ড স্ক্যান', reminders: 'রিমাইন্ডার দেখুন',
  clinicView: 'পার্টনার পোর্টাল', familyApp: 'পরিবার অ্যাপ',

  offlineSample: 'অফলাইন: নমুনা তথ্য দেখানো হচ্ছে',
  status: { up_to_date: 'হালনাগাদ', due_soon: 'শীঘ্রই', due: 'আজ দিতে হবে', overdue: 'মনোযোগ দরকার' },
  doseStatus: { given: 'সম্পন্ন', upcoming: 'আসছে', due_soon: 'শীঘ্রই', due: 'এখন দিন', overdue: 'সময় পেরিয়েছে', missed: 'বাদ পড়েছে' },
  source: { clinic: 'ক্লিনিক', scan: 'স্ক্যান', self_report: 'নিজে জানানো' },
  relation: {
    self: 'আপনি', husband: 'স্বামী', wife: 'স্ত্রী', spouse: 'জীবনসঙ্গী', son: 'ছেলে', daughter: 'মেয়ে', child: 'সন্তান',
    father: 'বাবা', mother: 'মা', parent: 'অভিভাবক', father_in_law: 'শ্বশুর', mother_in_law: 'শাশুড়ি',
    parent_in_law: 'শ্বশুরবাড়ির অভিভাবক', brother: 'ভাই', sister: 'বোন', sibling: 'ভাইবোন', cared_for: 'আপনার যত্নে',
    caregiver: 'যত্নকারী', linked: 'যুক্ত',
  },
  accountOwner: 'অ্যাকাউন্টের মালিক',
  mainCaregiver: 'প্রধান যত্নকারী',
  you: '(আপনি)',
  when: { today: 'আজ', tomorrow: 'আগামীকাল', inDays: '{n} দিন পর', daysAgo: '{n} দিন আগে', yesterday: 'গতকাল' },
  age: { days: '{n} দিন', months: '{n} মাস', years: '{n}' },
  ageYearsSuffix: 'বছর',

  greeting: { morning: 'শুভ সকাল', afternoon: 'শুভ অপরাহ্ন', evening: 'শুভ সন্ধ্যা' },
  homeS: {
    checkIn: 'আপনার পরিবারের টিকার খোঁজখবর।', household: 'আপনার পরিবার', tapAnyone: 'টিকা দেখতে যে কারও ওপর চাপুন',
    legendGood: 'হালনাগাদ', legendToday: 'আজ দিতে হবে', legendSoon: 'শীঘ্রই', legendLate: 'মনোযোগ দরকার',
    viewAll: 'সব দেখুন', familyHealth: 'পরিবারের স্বাস্থ্য', updatedNow: 'এইমাত্র হালনাগাদ', ofUpToDate: '{n} জনের মধ্যে\nহালনাগাদ',
    needAttention: '{n} জনের দিকে মনোযোগ দরকার। আপনি পারবেন।', allGood: 'সবাই হালনাগাদ। খুব ভালো।',
    oneNeedsAttention: 'একজনের দিকে মনোযোগ দরকার। আপনি পারবেন।',
    familyOverview: 'পরিবারের সারসংক্ষেপ দেখুন', addFromCard: 'কাগজের কার্ড থেকে ডোজ যোগ করুন', seeWhatFamilyGets: 'পরিবার কী বার্তা পায় দেখুন',
    animalBite: 'পশু কামড়েছে?', firstAidGuide: 'প্রাথমিক চিকিৎসা ও জরুরি নির্দেশনা', tip: 'ছোট্ট পরামর্শ',
    tipText: 'পুরনো কার্ডের ছবি তুলে এক জায়গায় রেখে দিন।', nothingNext: 'এখন কোনো টিকা বাকি নেই।', openAlerts: 'সতর্কতা খুলুন',
  },
  familyS: {
    eyebrow: 'পরিবার', subtitle: '{n} জন, এক জায়গায়। টিকা কার্ড দেখতে যে কারও ওপর চাপুন।', openRecord: 'রেকর্ড খুলুন',
    add: 'পরিবারের সদস্য যোগ করুন', addSub: 'আমন্ত্রণ পাঠান বা শিশু যোগ করুন', privacyTitle: 'পরিবারের অ্যাক্সেস আপনার হাতে',
    privacyText: 'কে কার রেকর্ড দেখবে তা আপনি ঠিক করুন, যেকোনো সময় বদলান।', manageAccess: 'অ্যাক্সেস পরিচালনা',
  },
  profileS: {
    ageEyebrow: 'বয়স', subtitle: 'টিকার রেকর্ড ও পরবর্তী ডোজ।', next: 'পরবর্তী', showQr: 'ক্লিনিকে নিচের কিউআর কোড দেখান।',
    openRabies: 'জলাতঙ্ক নির্দেশনা খুলুন', seeReminder: 'রিমাইন্ডার দেখুন', caughtUp: 'সব টিকা সম্পন্ন',
    caughtUpText: 'এখন কিছু বাকি নেই। পরের ডোজের আগে রিমাইন্ডার পাবেন।', tikaId: 'টিকা আইডি',
    verified: 'যাচাই করা রেকর্ড', digitalCard: 'ডিজিটাল কার্ড', timeline: 'টিকার সময়রেখা', addFromCard: 'কার্ড থেকে ডোজ যোগ করুন',
    whoGetsAlerts: 'কে সতর্কবার্তা পায়', firstReminder: 'প্রথম রিমাইন্ডার', ifMissed: 'শুধু ডোজ বাদ পড়লে',
    manageAlerts: 'সতর্কবার্তার অ্যাক্সেস', needHelp: 'সাহায্য দরকার?', clinicCanScan: 'ডোজ নিশ্চিত করতে ক্লিনিক এই কিউআর স্ক্যান করবে।',
    loading: 'রেকর্ড লোড হচ্ছে…', noDoses: 'এখনো কোনো ডোজ যোগ হয়নি।',
  },
  cardS: {
    eyebrow: 'ব্যক্তিগত টিকা রেকর্ড', title: 'ডিজিটাল টিকা কার্ড', subtitle: 'রেকর্ডে থাকা ডোজের বহনযোগ্য কপি।',
    verified: 'যাচাইকৃত', recordFor: 'টিকা রেকর্ড', recorded: 'দেওয়া ডোজ', none: 'এখনো কোনো সম্পন্ন ডোজ যোগ হয়নি।',
    disclaimer: 'এটি নমুনা তথ্যের ডেমো কার্ড। ডোজ সম্পর্কে স্বাস্থ্যকর্মীর সঙ্গে নিশ্চিত হোন।', print: 'কার্ড ডাউনলোড / প্রিন্ট',
  },
}

export const dictionary = { en, bn: bn as Dictionary }
export type Language = keyof typeof dictionary

/** Fill {n}-style placeholders. Numbers are written in the language's own digits. */
export function t(template: string, vars: Record<string, string | number>, lang: Language): string {
  return template.replace(/\{(\w+)\}/g, (_, k) => typeof vars[k] === 'number' ? num(vars[k] as number, lang) : String(vars[k] ?? ''))
}

export const num = (n: number, lang: Language) => n.toLocaleString(lang === 'bn' ? 'bn-BD' : 'en-IN')

export const fmtDate = (iso: string, lang: Language) =>
  new Date(iso + 'T00:00:00').toLocaleDateString(lang === 'bn' ? 'bn-BD' : 'en-GB', { day: '2-digit', month: 'short', year: 'numeric' })

export const fmtLongDay = (iso: string, lang: Language) =>
  new Date(iso + 'T00:00:00').toLocaleDateString(lang === 'bn' ? 'bn-BD' : 'en-GB', { weekday: 'long', day: 'numeric', month: 'long' })

const LABEL_BN: [RegExp, string][] = [
  [/Birth dose/g, 'জন্মের ডোজ'], [/Single dose/g, 'একক ডোজ'], [/Annual/g, 'বার্ষিক'], [/Before travel/g, 'ভ্রমণের আগে'],
  [/Dose/g, 'ডোজ'], [/Day/g, 'দিন'],
]
/** Dose labels come from the rules file in English ("Dose 3 · Day 7"); translate the few words they use. */
export function doseLabel(label: string, lang: Language): string {
  if (lang === 'en') return label
  return LABEL_BN.reduce((s, [re, bnWord]) => s.replace(re, bnWord), label).replace(/\d+/g, m => num(Number(m), 'bn'))
}
