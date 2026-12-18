# Tika Tracker — Competitor comparison

Dec 11, 2026 · @SR\_AKB

## Summary

No existing project combines what Tika Tracker does: adult and child records, consent-based family links with caregiver escalation, Bangla reminders on basic phones, and a cited vaccine assistant. Each piece exists somewhere, though, and several competitors beat us on reach, proof and offline use.

- **Where we lead:** adults (Td, rabies, travel) and children in one record; family links that work across separate phones with consent; escalation to a relative when a dose is missed; a Bangla vaccine assistant that cites its sources.
- **Where we lag:** government systems already reach children nationwide; mTika has published proof that SMS reminders raise coverage; U-WIN works offline and lets vaccinators record doses by voice; global apps already scan cards and hold family profiles.
- **What we add:** eight features taken from those lessons, listed at the end, in the SRS as requirements FR-NEW-02 to 09. A ninth, offline-first use (FR-NEW-01), was dropped on 19 Dec as out of scope for the final round.

The pitch line follows from this: the government tracks children for the system; Tika Tracker keeps every family member on time, on any phone.

## Feature comparison

Tika Tracker is the only column with a Yes in every family-side row; government and NGO systems win the reach and evidence rows. "Not stated" means the sources we read do not say.

| Feature | Tika Tracker (with new features) | VaxEPI + DGHS e-tracker (Bangladesh) | mTika (Bangladesh) | U-WIN (India) | Maya (Bangladesh) | Global family apps |
| --- | --- | --- | --- | --- | --- | --- |
| Adults beyond pregnancy (Td, rabies, travel) | Yes | Campaigns only (HPV, Hajj meningitis) | Pregnant women only | Pregnant women only | No records | Yes |
| Linked family across phones, with consent | Yes | No | No | No | No | Profiles on one phone |
| Escalation to a relative on a missed dose | Yes | No | No | No | No | No |
| Reminders on basic phones | SMS + voice | SMS | SMS | SMS | No | App alerts only |
| Bangla first | Yes | Not stated | Not stated | No | Yes | No |
| Card scanning | AI + user review | No | No | No | No | Some apps |
| AI assistant | Vaccine-only, cited sources | No | No | Voice data entry for workers | General health, routes to experts | No |
| Health-worker tools | Clinic dashboard, CHW mode | Yes | Yes | Yes | No | No |
| Offline use | No (dropped for the final round) | Not stated | Not stated | Yes | No | Yes (on-device) |
| Rabies course tracking | Yes | Not stated | No | Not stated | No | Not stated |
| Reach today | Pilot planned | National rollout | 4,837 children | 75 million+ registered | 3.4 million downloads | Varies |
| Revenue model | Free core + B2B | Public | Project funded | Public | Freemium, consultations | In-app purchases |

## What each competitor does better

Every competitor below beats us on at least one point; the right-hand column is what we take from it.

| Competitor | What it does better than us | What we take |
| --- | --- | --- |
| [VaxEPI](https://git.dghs.gov.bd/mahfuj/chatbot-knowledge/src/commit/0221077fb6eb4e71e00ea731ffc948055d9a0861/vaxEPI.md) (DGHS, 2024) | Government authority; birth registration number verified; QR card scanned by vaccinators; linked to the national Shareable Health Record; covers campaigns such as HPV and Hajj meningitis | Partner, not rival: import child records; make our QR certificate verifiable; add campaign alerts |
| [DGHS e-tracker](https://www.gavi.org/vaccineswork/how-do-you-find-overlooked-e-tracking-system-bringing-bangladesh-closer-universal) | Unique ID per child, SMS to parents, flags delayed children; planned to cover all EPI centres by end of 2025 | Children's reminders are increasingly covered by government, so our edge must be adults, family and the assistant |
| [mTika](https://www.technet-21.org/en/resources/journal-article/use-of-mobile-phones-for-improving-vaccination-coverage-among-children-living-in-rural-hard-to-reach-areas-and-urban-streets-of-bangladesh) (mPower, icddr,b, Johns Hopkins) | Published evidence: full vaccination rose from 58.9% to 76.8% in rural intervention areas while control areas fell; health workers send bulk SMS on camp day and see colour-coded due flags ([mPower](https://www.itu.int/net4/wsis/stocktaking/Prizes/2025/Details/15440070682412445)) | Cite this evidence in the pitch; add a CHW mode with colour flags and camp-day bulk SMS |
| [U-WIN](https://mohfw.gov.in/press-info/7896) (India) | Offline data entry for vaccinators, QR e-certificates, "anywhere" access; [AI speech-to-record](https://www.undp.org/india/stories/designing-ai-equity-indias-u-win-story) piloted for health workers | Bangla voice entry for clinic staff (the offline-first app was dropped on 19 Dec) |
| [Khushi Baby](https://www.unicef.org/innovation/stories/wearables-good-design-challenge-winners) (India) | Record travels with the child on an NFC pendant, readable without internet; tested [voice-call reminders in local dialect](https://elischolar.library.yale.edu/ysphtdl/1203/) | Printable QR card works offline at the clinic; voice reminders stay in our plan |
| [Maya](https://techcrunch.com/2021/02/08/bangladesh-based-maya-a-startup-focused-on-accessible-healthcare-raises-2-2-million-seed-round) (Bangladesh) | Large Bangla health audience; AI answers simple questions and routes the rest to human experts | Our assistant gets an "ask a health worker" handoff instead of a dead end |
| [Global family apps](https://apps.apple.com/app/id6776509158) (for example Vaccine & Immunization Tracker, [Vaxnext](https://play.google.com/store/apps/details?id=vaxnext.com)) | Card scanning, many family profiles, travel vaccines by destination, data kept on the phone | Card scanning and family profiles are not unique to us, so the pitch leads with consent-based links, escalation, Bangla and basic phones |

## New features added

Eight features close the gaps above; two are Must for the final demo, the rest are Should or Could so the 18 December freeze holds. Offline-first use (FR-NEW-01) was dropped on 19 Dec as out of scope for the final round; it stays in the table for the record.

| ID | Feature | Learned from | Priority |
| --- | --- | --- | --- |
| FR-NEW-01 | ~~Offline-first app: family and clinic screens work without internet and sync later~~ | U-WIN, Khushi Baby | Dropped (19 Dec) |
| FR-NEW-02 | Campaign alerts: when DGHS runs a campaign (for example TCV, HPV, MR), every eligible family member is flagged and notified | VaxEPI | Must |
| FR-NEW-03 | Ask a health worker: the assistant hands unanswered or risky questions to the linked clinic's queue | Maya | Must |
| FR-NEW-04 | CHW mode: colour-coded due list for an area, home-visit list, camp-day bulk SMS | mTika | Should |
| FR-NEW-05 | Side-effect report: a family member reports a reaction after a dose; the clinic is alerted and it is logged for review | Gap in all competitors | Should |
| FR-NEW-06 | Verifiable QR certificate: signed, so an employer or Hajj agency can check it without logging in | VaxEPI, U-WIN | Should |
| FR-NEW-07 | Missed-call check: a basic-phone user gives a missed call and receives the family's next due doses by SMS | Our own, for basic phones | Could |
| FR-NEW-08 | Bangla voice entry for clinic staff: speak the dose, the form fills itself, staff confirm | U-WIN | Could |
| FR-NEW-09 | Standard export: records exportable as FHIR Immunization resources, ready for VaxEPI or SHR import | VaxEPI, U-WIN | Could |

## Sources

- [VaxEPI overview, DGHS knowledge repository](https://git.dghs.gov.bd/mahfuj/chatbot-knowledge/src/commit/0221077fb6eb4e71e00ea731ffc948055d9a0861/vaxEPI.md)
- [Gavi: e-tracking system in Bangladesh](https://www.gavi.org/vaccineswork/how-do-you-find-overlooked-e-tracking-system-bringing-bangladesh-closer-universal)
- [Uddin et al., Vaccine 2016: mTika study (TechNet-21 summary)](https://www.technet-21.org/en/resources/journal-article/use-of-mobile-phones-for-improving-vaccination-coverage-among-children-living-in-rural-hard-to-reach-areas-and-urban-streets-of-bangladesh)
- [mTika, WSIS Prizes project page](https://www.itu.int/net4/wsis/stocktaking/Prizes/2025/Details/15440070682412445)
- [India MoHFW press release on U-WIN](https://mohfw.gov.in/press-info/7896)
- [UNDP: U-WIN reach figures](https://www.undp.org/india/stories/bridging-islands-innovation-i-inspiring-india)
- [UNDP: AI features in U-WIN (Feb 2026)](https://www.undp.org/india/stories/designing-ai-equity-indias-u-win-story)
- [UNICEF: Khushi Baby, Wearables for Good](https://www.unicef.org/innovation/stories/wearables-good-design-challenge-winners)
- [Yale thesis: Khushi Baby voice-call reminder trial](https://elischolar.library.yale.edu/ysphtdl/1203/)
- [TechCrunch: Maya funding and AI assistant](https://techcrunch.com/2021/02/08/bangladesh-based-maya-a-startup-focused-on-accessible-healthcare-raises-2-2-million-seed-round)
- [TBS News: Maya downloads](https://www.tbsnews.net/node/314215)
- [Vaccine & Immunization Tracker, App Store](https://apps.apple.com/app/id6776509158)
- [Vaxnext Family Vaccine Tracker, Google Play](https://play.google.com/store/apps/details?id=vaxnext.com)
