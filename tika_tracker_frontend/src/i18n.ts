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
  scanS: {
    eyebrow: 'ADD A RECORD', title: 'Scan an old EPI card', subtitle: 'Keep paper records together with your family’s digital cards.',
    steps: ['1 · Person', '2 · Mark', '3 · Check'], whose: 'Whose card is this?', upload: 'Upload a photo of {name}’s card',
    uploadText: 'Choose a clear photo of the vaccine card. You will mark which part is read.', choose: 'Choose an image',
    stays: 'The photo is not stored. Only the parts you mark are read.',
    tableTitle: 'Draw a box around the dose table', tableText: 'Only this part goes to the AI reader. Leave the child’s name out.',
    nameTitle: 'Now mark the child’s name (optional)', nameText: 'Read on this computer only. It is never sent to an AI service.',
    drag: 'Drag on the photo to draw the box.', redraw: 'Draw again', next: 'Next', readName: 'Read name and continue',
    skipName: 'Skip', reading: 'Reading card…', readingSub: 'Checking vaccine names and dates', usually: 'Usually takes a few seconds',
    check: 'Check the details', readN: 'We read {n} doses from {name}’s card. Fix anything that looks wrong, then confirm each one.',
    youReview: 'You review every dose before it is saved.', vaccine: 'Vaccine', pick: 'Pick a vaccine', dose: 'Dose',
    date: 'Date given', place: 'Place', sure: '{n}% sure', pleaseCheck: 'Please check', confirm: 'Confirm', confirmed: 'Confirmed',
    remove: 'Remove', save: 'Save to {name}’s record', confirmMore: 'Confirm {n} more to save.',
    sample: 'The AI reader is not available, so this is a sample card result.', cardName: 'Name on the card',
    cardNameNote: 'Read on this computer, never sent to an AI service.',
    nameDiffers: 'This name doesn’t look like {name}. Check you picked the right person.', startOver: 'Start over with a different photo',
    saved: '{n} doses saved to {name}’s record.', keptClinic: '{n} kept as the clinic recorded them.',
    none: 'No doses found. Try a clearer photo, or mark the table again.', incomplete: 'Fill in vaccine, dose and date for every row.',
  },
  accessS: {
    eyebrow: 'PRIVACY & CONSENT', title: 'Who can see this record', subtitle: 'Turn off any line to withdraw consent. It takes effect at once.',
    growing: 'Growing up', turns18: 'Turns 18 in {n} years', at18: 'At 18, they’re in control',
    at18Text: 'Parents’ access ends automatically at 18. They then choose who keeps access.',
    current: 'Current consents', family: 'Linked family members', clinic: 'Clinic: {name}', agency: 'Pilgrimage agency: {name}',
    manages: '{name} manages this record', views: '{name} can view this record', since: 'Since {date}',
    withdrawn: 'Withdrawn {date}', allowAgain: 'Allow again', withdrawOk: 'Consent withdrawn.', grantOk: 'Consent given.',
    none: 'No consents recorded.', person: 'Record', needManage: 'Only the person, or whoever manages their record, can change this.',
  },
  rabiesS: {
    eyebrow: 'URGENT CARE GUIDE', subtitle: 'Rabies is preventable. Act quickly and complete every dose.',
    doFirst: 'DO THIS FIRST', wash: 'Wash the wound for 15 minutes', washText: 'Use soap and running water right away. Then go to a hospital for care, even if the wound looks small.',
    min: 'MIN', everyMinute: 'Every minute matters', everyMinuteText: 'Wash thoroughly, then seek medical care.',
    nearby: 'Nearby hospitals with rabies vaccine', location: 'Mugda, Dhaka', away: '{km} km away', callPlace: 'Call {name}', noPhone: 'No phone number listed for this hospital.',
    course: '{name}’S COURSE', vaccine: 'Rabies vaccine', courseText: 'Post-exposure course · {n} doses',
    noCourse: 'No rabies course is running for {name}. Start it after a bite or scratch; reminders and family alerts follow every dose.',
    start: 'Start rabies course today', started: 'Rabies course started for {name}.', running: 'A rabies course is already running for {name}.',
    done: 'Done', ifMissed: 'If dose {n} is missed', smsTo: '{first} is reminded at once; SMS to {names} after 12 hours',
    noEscalation: 'No relative is set up for escalation yet.', smsLog: 'Open the SMS log',
    demoEyebrow: 'DEMO CLOCK', demoText: 'Move the shared demo clock to show what happens when a dose is missed. Messages appear in the SMS log.',
    skipMissed: 'Skip to: dose missed', plus12: '+12 hours', resetClock: 'Reset clock', clockMoved: 'Clock moved. {n} SMS sent.', clockReset: 'Demo clock back to today.',
    note: 'This guide is for emergencies. A health worker will advise on treatment.',
  },
  remindersS: {
    eyebrow: 'AHEAD OF EVERY DOSE', title: 'A reminder that reaches everyone', subtitle: 'Your family gets a friendly nudge before a dose, with a clear next step.',
    smsLog: 'SMS log', empty: 'No messages yet. Reminders arrive 3 days and 1 day before each dose.', to: 'To {name}', failed: 'not delivered',
    kind: { pre3: '3 days before', pre1: '1 day before', due: 'due today', missed: 'missed dose', escalation: 'family alert', emergency: 'emergency', campaign: 'campaign' },
    voice: 'Voice call version', voiceText: '“Rafi’s vaccine is due tomorrow…”', voiceDemo: 'Voice call preview · demo only',
    timingEyebrow: 'THOUGHTFUL TIMING', timingTitle: 'The right reminder, at the right time.', timingText: 'Simple messages in Bangla and English. A second family member is notified if a dose gets missed.',
    threeDays: '3 days before', threeDaysText: 'A heads-up so you can plan ahead.', oneDay: '1 day before', oneDayText: 'A friendly reminder with clinic details.',
    afterMissed: 'After a missed dose', afterMissedText: 'A relative gets an alert to help follow up (rabies: after 12 hours).', back: 'Back to family home',
  },
  askS: {
    eyebrow: 'ASK TIKA', title: 'Ask Tika', subtitle: 'Vaccine questions in Bangla or English. Answers come only from reviewed sources, with citations.',
    quick: 'Ask Tika', quickSub: 'Vaccine questions in Bangla or English',
    about: 'Who is the question about?', intro: 'Ask about vaccine schedules, side effects, missed doses, rabies after a bite or travel vaccines.',
    examples: ['What vaccine is due next?', 'What should I do after a dog bite?', 'Can a missed dose still be given?'],
    placeholder: 'Ask a vaccine question about {name}…', send: 'Ask', thinking: 'Checking reviewed sources…',
    sources: 'Sources', record: 'This person’s Tika Tracker record', cached: 'Saved answer: the assistant is offline',
    handoff: 'Send my question to a health worker', sending: 'Sending…', handoffSent: 'Sent to {clinic}. A health worker will reply.',
    handoffNone: 'No clinic is linked to this record yet. Please visit your nearest clinic.',
    emergencyTitle: 'Get help now', call: 'Call {n}', helpline: 'Health helpline {n}', rabiesGuide: 'Open the animal-bite guide',
    alertIn: 'Alerting {name} by SMS in {s} seconds', alertNow: 'Alert now', cancel: 'Cancel', alertSending: 'Sending the SMS…',
    alerted: '{name} has been alerted by SMS.', alreadyAlerted: '{name} was already alerted in the last few minutes.',
    noAlert: 'No family member is set up to receive alerts for this record.', alertCancelled: 'Family alert cancelled.',
    alertManual: 'Alert {name}', alertFailed: 'Could not send the family alert',
    disclaimer: 'Tika gives vaccine information, not medical advice or diagnosis. In an emergency call 999.',
  },
  regS: {
    eyebrow: 'GET STARTED', title: 'Add a person', subtitle: 'Just the essentials. You can add more people anytime.',
    who: 'Who are you registering?', adult: 'Adult', child: 'Child', noDoc: 'No document', nidShort: 'NID',
    brnShort: 'Birth registration', qrShort: 'Get a QR card', relationLabel: 'This person is',
    rel: { self: 'Me (new account)', spouse: 'My husband / wife', parent: 'My father / mother', sibling: 'My brother / sister',
      cared_for: 'Someone I care for', child: 'My child' },
    nameEn: 'Full name (English)', nameBn: 'Full name (Bangla)', dob: 'Date of birth', sex: 'Sex',
    sexes: { F: 'Female', M: 'Male', X: 'Other' }, nid: 'National ID number', brn: 'Birth registration number',
    nidPh: 'Enter the NID number', brnPh: 'Enter the 17-digit birth registration number', phone: 'Mobile number',
    otp: 'Demo OTP', otpPh: '6 digit code', getCode: 'Get code', codeSent: 'Demo OTP: {code}', verified: 'Phone verified',
    verify: 'Verify', consentTitle: 'Your record, your choice', shareFamily: 'Share this record with linked family members',
    shareClinic: 'Let the registering clinic (Mugda Ward 7) see this record', theyAgreed: 'They agreed, in person, that I manage their record',
    withdraw: 'You can withdraw consent anytime under Manage access.', qrNote: 'A health worker can issue a QR card during your clinic visit.',
    cont: 'Continue', saving: 'Checking…', privacy: 'ID numbers are stored only as a one-way code. Only synthetic data in this demo.',
    created: 'Record created. Tika ID {id}', offline: 'Cannot reach the server. Try again when the API is running.',
    verifyFirst: 'Verify the phone number first', theirPhone: 'Their mobile number (optional)',
    selfHint: 'Already added by a relative? Sign up with the mobile number registered to your NID, and the record becomes yours.',
    theirPhoneHint: 'With this number and their NID, they can take over their own record later.', claimed: 'This record is yours now. Tika ID {id}', idInvalid: 'An NID has 10, 13 or 17 digits; a birth registration number has 17.',
    dupEyebrow: 'POSSIBLE MATCH', dupTitle: 'Is this the same person?',
    dupText: 'We found a record with a matching name and birth date. We never merge records on our own: you decide.',
    dupIdText: 'This ID number is already registered. It cannot be registered twice.', born: 'Born {y}',
    sameId: 'Same ID', possible: 'Possible match', inFamily: 'Already in your family', linkExisting: 'Yes, link this record',
    createNew: 'No, create a new record', cancel: 'Cancel', registered: 'Already registered',
    askHolder: 'If this is the same person, ask them (or their clinic) to link you from their Tika Tracker.',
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
  scanS: {
    eyebrow: 'রেকর্ড যোগ করুন', title: 'পুরনো ইপিআই কার্ড স্ক্যান', subtitle: 'কাগজের রেকর্ড পরিবারের ডিজিটাল কার্ডের সঙ্গে এক জায়গায় রাখুন।',
    steps: ['১ · ব্যক্তি', '২ · চিহ্নিত', '৩ · যাচাই'], whose: 'কার কার্ড?', upload: '{name}-এর কার্ডের ছবি দিন',
    uploadText: 'টিকা কার্ডের একটি পরিষ্কার ছবি বেছে নিন। কোন অংশ পড়া হবে তা আপনি চিহ্নিত করবেন।', choose: 'ছবি বেছে নিন',
    stays: 'ছবি সংরক্ষণ করা হয় না। শুধু চিহ্নিত অংশ পড়া হয়।',
    tableTitle: 'ডোজের ঘরগুলোর চারপাশে বাক্স আঁকুন', tableText: 'শুধু এই অংশ এআই রিডারে যায়। শিশুর নাম বাদ রাখুন।',
    nameTitle: 'এবার শিশুর নাম চিহ্নিত করুন (ঐচ্ছিক)', nameText: 'শুধু এই কম্পিউটারে পড়া হয়। কখনো এআই সেবায় পাঠানো হয় না।',
    drag: 'ছবির ওপর টেনে বাক্স আঁকুন।', redraw: 'আবার আঁকুন', next: 'পরবর্তী', readName: 'নাম পড়ে এগিয়ে যান',
    skipName: 'বাদ দিন', reading: 'কার্ড পড়া হচ্ছে…', readingSub: 'টিকার নাম ও তারিখ দেখা হচ্ছে', usually: 'সাধারণত কয়েক সেকেন্ড লাগে',
    check: 'তথ্য যাচাই করুন', readN: '{name}-এর কার্ড থেকে {n}টি ডোজ পড়া হয়েছে। ভুল থাকলে ঠিক করুন, তারপর প্রতিটি নিশ্চিত করুন।',
    youReview: 'সংরক্ষণের আগে প্রতিটি ডোজ আপনি যাচাই করবেন।', vaccine: 'টিকা', pick: 'টিকা বেছে নিন', dose: 'ডোজ',
    date: 'দেওয়ার তারিখ', place: 'স্থান', sure: '{n}% নিশ্চিত', pleaseCheck: 'যাচাই করুন', confirm: 'নিশ্চিত করুন', confirmed: 'নিশ্চিত',
    remove: 'সরান', save: '{name}-এর রেকর্ডে সংরক্ষণ করুন', confirmMore: 'সংরক্ষণ করতে আরও {n}টি নিশ্চিত করুন।',
    sample: 'এআই রিডার এখন পাওয়া যাচ্ছে না, তাই এটি নমুনা কার্ডের ফল।', cardName: 'কার্ডে লেখা নাম',
    cardNameNote: 'এই কম্পিউটারে পড়া হয়েছে, কখনো এআই সেবায় পাঠানো হয় না।',
    nameDiffers: 'এই নাম {name}-এর মতো মনে হচ্ছে না। সঠিক ব্যক্তি বেছেছেন কি না দেখুন।', startOver: 'অন্য ছবি দিয়ে আবার শুরু করুন',
    saved: '{name}-এর রেকর্ডে {n}টি ডোজ সংরক্ষিত হয়েছে।', keptClinic: '{n}টি ক্লিনিকের রেকর্ড অনুযায়ী রাখা হয়েছে।',
    none: 'কোনো ডোজ পাওয়া যায়নি। আরও পরিষ্কার ছবি দিন বা ঘরগুলো আবার চিহ্নিত করুন।', incomplete: 'প্রতিটি সারিতে টিকা, ডোজ ও তারিখ দিন।',
  },
  accessS: {
    eyebrow: 'গোপনীয়তা ও সম্মতি', title: 'কে এই রেকর্ড দেখতে পারবে', subtitle: 'সম্মতি তুলে নিতে যেকোনো লাইন বন্ধ করুন। সঙ্গে সঙ্গে কার্যকর হবে।',
    growing: 'বড় হচ্ছে', turns18: '{n} বছর পর ১৮ হবে', at18: '১৮ বছরে নিয়ন্ত্রণ তার হাতে',
    at18Text: '১৮ বছর হলে মা-বাবার অ্যাক্সেস নিজে থেকেই শেষ হয়। তখন সে ঠিক করবে কে অ্যাক্সেস রাখবে।',
    current: 'বর্তমান সম্মতি', family: 'সংযুক্ত পরিবারের সদস্যরা', clinic: 'ক্লিনিক: {name}', agency: 'হজ এজেন্সি: {name}',
    manages: '{name} এই রেকর্ড দেখাশোনা করেন', views: '{name} এই রেকর্ড দেখতে পারেন', since: '{date} থেকে',
    withdrawn: '{date} তারিখে তুলে নেওয়া হয়েছে', allowAgain: 'আবার অনুমতি দিন', withdrawOk: 'সম্মতি তুলে নেওয়া হয়েছে।', grantOk: 'সম্মতি দেওয়া হয়েছে।',
    none: 'কোনো সম্মতি নেই।', person: 'রেকর্ড', needManage: 'শুধু ব্যক্তি নিজে বা যিনি রেকর্ড দেখাশোনা করেন তিনিই এটি বদলাতে পারেন।',
  },
  rabiesS: {
    eyebrow: 'জরুরি সেবা নির্দেশিকা', subtitle: 'জলাতঙ্ক প্রতিরোধযোগ্য। দ্রুত ব্যবস্থা নিন এবং প্রতিটি ডোজ সম্পূর্ণ করুন।',
    doFirst: 'প্রথমে এটি করুন', wash: 'ক্ষত ১৫ মিনিট ধুয়ে ফেলুন', washText: 'এখনই সাবান ও চলমান পানি দিয়ে ধুয়ে ফেলুন। ক্ষত ছোট মনে হলেও এরপর হাসপাতালে যান।',
    min: 'মিনিট', everyMinute: 'প্রতিটি মিনিট গুরুত্বপূর্ণ', everyMinuteText: 'ভালো করে ধুয়ে চিকিৎসা নিন।',
    nearby: 'কাছাকাছি জলাতঙ্ক টিকা দেওয়া হাসপাতাল', location: 'মুগদা, ঢাকা', away: '{km} কিমি দূরে', callPlace: '{name}-এ ফোন করুন', noPhone: 'এই হাসপাতালের ফোন নম্বর দেওয়া নেই।',
    course: '{name}-এর কোর্স', vaccine: 'জলাতঙ্ক টিকা', courseText: 'কামড়-পরবর্তী কোর্স · {n}টি ডোজ',
    noCourse: '{name}-এর কোনো জলাতঙ্ক কোর্স চলছে না। কামড় বা আঁচড়ের পর শুরু করুন; প্রতিটি ডোজে রিমাইন্ডার ও পরিবারকে সতর্কবার্তা যাবে।',
    start: 'আজ জলাতঙ্ক কোর্স শুরু করুন', started: '{name}-এর জলাতঙ্ক কোর্স শুরু হয়েছে।', running: '{name}-এর জলাতঙ্ক কোর্স আগে থেকেই চলছে।',
    done: 'সম্পন্ন', ifMissed: '{n} নম্বর ডোজ বাদ পড়লে', smsTo: '{first} সাথে সাথে রিমাইন্ডার পাবেন; ১২ ঘণ্টা পর {names} এসএমএস পাবেন',
    noEscalation: 'সতর্কবার্তার জন্য এখনও কোনো আত্মীয় যুক্ত নেই।', smsLog: 'এসএমএস লগ খুলুন',
    demoEyebrow: 'ডেমো ঘড়ি', demoText: 'ডোজ বাদ পড়লে কী হয় দেখাতে ডেমো ঘড়ি এগিয়ে দিন। বার্তাগুলো এসএমএস লগে দেখা যাবে।',
    skipMissed: 'এগিয়ে যান: ডোজ বাদ', plus12: '+১২ ঘণ্টা', resetClock: 'ঘড়ি রিসেট', clockMoved: 'ঘড়ি এগোনো হয়েছে। {n}টি এসএমএস পাঠানো হয়েছে।', clockReset: 'ডেমো ঘড়ি আজকের দিনে ফিরেছে।',
    note: 'এই নির্দেশিকা জরুরি অবস্থার জন্য। চিকিৎসার পরামর্শ দেবেন একজন স্বাস্থ্যকর্মী।',
  },
  remindersS: {
    eyebrow: 'প্রতিটি ডোজের আগে', title: 'সবার কাছে পৌঁছানো রিমাইন্ডার', subtitle: 'ডোজের আগে আপনার পরিবার পাবে একটি সহজ বার্তা, পরের করণীয়সহ।',
    smsLog: 'এসএমএস লগ', empty: 'এখনও কোনো বার্তা নেই। প্রতিটি ডোজের ৩ দিন ও ১ দিন আগে রিমাইন্ডার আসে।', to: 'প্রাপক {name}', failed: 'পৌঁছায়নি',
    kind: { pre3: '৩ দিন আগে', pre1: '১ দিন আগে', due: 'আজ ডোজ', missed: 'ডোজ বাদ', escalation: 'পরিবারকে সতর্কবার্তা', emergency: 'জরুরি', campaign: 'ক্যাম্পেইন' },
    voice: 'ভয়েস কল সংস্করণ', voiceText: '“রাফির টিকা আগামীকাল…”', voiceDemo: 'ভয়েস কল প্রিভিউ · শুধু ডেমো',
    timingEyebrow: 'সঠিক সময়ে', timingTitle: 'সঠিক সময়ে সঠিক রিমাইন্ডার।', timingText: 'বাংলা ও ইংরেজিতে সহজ বার্তা। ডোজ বাদ পড়লে পরিবারের আরেকজনকে জানানো হয়।',
    threeDays: '৩ দিন আগে', threeDaysText: 'আগে থেকে পরিকল্পনার জন্য একটি বার্তা।', oneDay: '১ দিন আগে', oneDayText: 'ক্লিনিকের তথ্যসহ একটি রিমাইন্ডার।',
    afterMissed: 'ডোজ বাদ পড়লে', afterMissedText: 'ফলো-আপে সাহায্যের জন্য একজন আত্মীয় সতর্কবার্তা পান (জলাতঙ্ক: ১২ ঘণ্টা পর)।', back: 'পরিবারের হোমে ফিরুন',
  },
  askS: {
    eyebrow: 'টিকাকে জিজ্ঞেস করুন', title: 'টিকাকে জিজ্ঞেস করুন', subtitle: 'বাংলা বা ইংরেজিতে টিকা নিয়ে প্রশ্ন করুন। উত্তর আসে শুধু যাচাই করা উৎস থেকে, উৎসসহ।',
    quick: 'টিকাকে জিজ্ঞেস করুন', quickSub: 'বাংলা বা ইংরেজিতে টিকার প্রশ্ন',
    about: 'প্রশ্নটি কার বিষয়ে?', intro: 'টিকার সময়সূচি, পার্শ্বপ্রতিক্রিয়া, বাদ পড়া ডোজ, কামড়ের পর জলাতঙ্ক বা ভ্রমণের টিকা নিয়ে জিজ্ঞেস করুন।',
    examples: ['পরের টিকা কোনটি?', 'কুকুর কামড়ালে কী করব?', 'বাদ পড়া ডোজ কি এখনও দেওয়া যায়?'],
    placeholder: '{name}-এর টিকা নিয়ে প্রশ্ন লিখুন…', send: 'জিজ্ঞেস করুন', thinking: 'যাচাই করা উৎস দেখা হচ্ছে…',
    sources: 'উৎস', record: 'এই ব্যক্তির টিকা ট্র্যাকার রেকর্ড', cached: 'সংরক্ষিত উত্তর: সহকারী এখন অফলাইন',
    handoff: 'প্রশ্নটি স্বাস্থ্যকর্মীর কাছে পাঠান', sending: 'পাঠানো হচ্ছে…', handoffSent: '{clinic}-এ পাঠানো হয়েছে। একজন স্বাস্থ্যকর্মী উত্তর দেবেন।',
    handoffNone: 'এই রেকর্ডের সাথে এখনও কোনো ক্লিনিক যুক্ত নেই। অনুগ্রহ করে নিকটস্থ ক্লিনিকে যান।',
    emergencyTitle: 'এখনই সাহায্য নিন', call: '{n}-এ ফোন করুন', helpline: 'স্বাস্থ্য বাতায়ন {n}', rabiesGuide: 'প্রাণীর কামড়ের নির্দেশিকা খুলুন',
    alertIn: '{s} সেকেন্ডের মধ্যে {name}-কে এসএমএস পাঠানো হবে', alertNow: 'এখনই জানান', cancel: 'বাতিল', alertSending: 'এসএমএস পাঠানো হচ্ছে…',
    alerted: '{name}-কে এসএমএসে জানানো হয়েছে।', alreadyAlerted: 'গত কয়েক মিনিটে {name}-কে আগেই জানানো হয়েছে।',
    noAlert: 'এই রেকর্ডের সতর্কবার্তা পাওয়ার জন্য পরিবারের কেউ যুক্ত নেই।', alertCancelled: 'পরিবারকে জানানো বাতিল করা হয়েছে।',
    alertManual: '{name}-কে জানান', alertFailed: 'পরিবারকে সতর্কবার্তা পাঠানো যায়নি',
    disclaimer: 'টিকা টিকার তথ্য দেয়, চিকিৎসা পরামর্শ বা রোগনির্ণয় নয়। জরুরি অবস্থায় 999-এ ফোন করুন।',
  },
  regS: {
    eyebrow: 'শুরু করুন', title: 'নতুন সদস্য যোগ করুন', subtitle: 'শুধু জরুরি তথ্য। পরে আরও সদস্য যোগ করতে পারবেন।',
    who: 'কাকে নিবন্ধন করছেন?', adult: 'প্রাপ্তবয়স্ক', child: 'শিশু', noDoc: 'কাগজপত্র নেই', nidShort: 'এনআইডি',
    brnShort: 'জন্ম নিবন্ধন', qrShort: 'কিউআর কার্ড নিন', relationLabel: 'এই ব্যক্তি',
    rel: { self: 'আমি নিজে (নতুন অ্যাকাউন্ট)', spouse: 'আমার স্বামী / স্ত্রী', parent: 'আমার বাবা / মা', sibling: 'আমার ভাই / বোন',
      cared_for: 'যার দেখাশোনা আমি করি', child: 'আমার সন্তান' },
    nameEn: 'পূর্ণ নাম (ইংরেজিতে)', nameBn: 'পূর্ণ নাম (বাংলায়)', dob: 'জন্ম তারিখ', sex: 'লিঙ্গ',
    sexes: { F: 'নারী', M: 'পুরুষ', X: 'অন্যান্য' }, nid: 'জাতীয় পরিচয়পত্র নম্বর', brn: 'জন্ম নিবন্ধন নম্বর',
    nidPh: 'এনআইডি নম্বর লিখুন', brnPh: '১৭ সংখ্যার জন্ম নিবন্ধন নম্বর লিখুন', phone: 'মোবাইল নম্বর',
    otp: 'ডেমো ওটিপি', otpPh: '৬ সংখ্যার কোড', getCode: 'কোড নিন', codeSent: 'ডেমো ওটিপি: {code}', verified: 'ফোন যাচাই হয়েছে',
    verify: 'যাচাই করুন', consentTitle: 'আপনার রেকর্ড, আপনার সিদ্ধান্ত', shareFamily: 'সংযুক্ত পরিবারের সদস্যদের সঙ্গে এই রেকর্ড শেয়ার করুন',
    shareClinic: 'নিবন্ধনকারী ক্লিনিক (মুগদা ওয়ার্ড ৭) এই রেকর্ড দেখতে পারবে', theyAgreed: 'তিনি সামনাসামনি সম্মতি দিয়েছেন যে আমি তার রেকর্ড দেখাশোনা করব',
    withdraw: '“অ্যাক্সেস পরিচালনা” থেকে যেকোনো সময় সম্মতি তুলে নিতে পারবেন।', qrNote: 'ক্লিনিকে গেলে স্বাস্থ্যকর্মী একটি কিউআর কার্ড দিতে পারবেন।',
    cont: 'এগিয়ে যান', saving: 'যাচাই হচ্ছে…', privacy: 'পরিচয়পত্র নম্বর শুধু একমুখী কোড হিসেবে রাখা হয়। এই ডেমোতে শুধু কাল্পনিক তথ্য।',
    created: 'রেকর্ড তৈরি হয়েছে। টিকা আইডি {id}', offline: 'সার্ভারে পৌঁছানো যাচ্ছে না। এপিআই চালু হলে আবার চেষ্টা করুন।',
    verifyFirst: 'আগে ফোন নম্বর যাচাই করুন', theirPhone: 'তার মোবাইল নম্বর (ঐচ্ছিক)',
    selfHint: 'কোনো আত্মীয় আগেই যোগ করেছেন? আপনার এনআইডি-তে নিবন্ধিত মোবাইল নম্বর দিয়ে সাইন আপ করুন, রেকর্ডটি আপনার হয়ে যাবে।',
    theirPhoneHint: 'এই নম্বর ও তার এনআইডি দিয়ে পরে তিনি নিজের রেকর্ডের দায়িত্ব নিতে পারবেন।', claimed: 'এই রেকর্ড এখন আপনার। টিকা আইডি {id}', idInvalid: 'এনআইডি ১০, ১৩ বা ১৭ সংখ্যার হয়; জন্ম নিবন্ধন নম্বর ১৭ সংখ্যার।',
    dupEyebrow: 'সম্ভাব্য মিল', dupTitle: 'এটি কি একই ব্যক্তি?',
    dupText: 'একই রকম নাম ও জন্ম তারিখের একটি রেকর্ড পাওয়া গেছে। আমরা নিজে থেকে কখনো রেকর্ড মেলাই না: সিদ্ধান্ত আপনার।',
    dupIdText: 'এই পরিচয়পত্র নম্বর আগেই নিবন্ধিত। এটি দ্বিতীয়বার নিবন্ধন করা যাবে না।', born: 'জন্ম {y}',
    sameId: 'একই আইডি', possible: 'সম্ভাব্য মিল', inFamily: 'ইতিমধ্যে আপনার পরিবারে আছেন', linkExisting: 'হ্যাঁ, এই রেকর্ড যুক্ত করুন',
    createNew: 'না, নতুন রেকর্ড তৈরি করুন', cancel: 'বাতিল', registered: 'আগেই নিবন্ধিত',
    askHolder: 'একই ব্যক্তি হলে, তাকে (বা তার ক্লিনিককে) তার টিকা ট্র্যাকার থেকে আপনাকে যুক্ত করতে বলুন।',
  },
}

export const dictionary = { en, bn: bn as Dictionary }
export type Language = keyof typeof dictionary

/** Fill {n}-style placeholders. Numbers are written in the language's own digits. */
export function t(template: string, vars: Record<string, string | number>, lang: Language): string {
  return template.replace(/\{(\w+)\}/g, (_, k) => typeof vars[k] === 'number' ? num(vars[k] as number, lang) : String(vars[k] ?? ''))
}

/** Digits only, no grouping (years, codes): 2017 -> ২০১৭ in Bangla. */
export const digits = (v: string | number, lang: Language) => lang === 'bn' ? String(v).replace(/\d/g, x => '০১২৩৪৫৬৭৮৯'[+x]) : String(v)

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
