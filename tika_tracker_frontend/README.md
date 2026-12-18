# Tika Tracker

Tika Tracker is a family vaccination record and reminder service concept for Bangladesh. This frontend-only prototype shows how families can keep vaccine records together, receive Bangla and English reminders, and let a clinic confirm a dose with a QR code. It is designed as a lightweight, mobile-first family app with a desktop clinic view.

**Final-round build: runs on the Tika Tracker API (`tika_tracker_backend`). All data is synthetic.**

## Screens

- Landing page and three-minute demo guide
- Register and consent with a sample duplicate check
- Family home with a generation-based household tree (connector lines are measured, so they stay aligned on any screen) and urgency list
- Family member list, person profile, vaccine timeline and QR
- Rabies animal-bite first aid, hospital list and dose schedule
- Mock vaccine card scan and editable review screen
- Bangla SMS and voice-call reminder preview
- Age-18 privacy and family access demo
- Clinic dashboard with sample KPIs, overdue table, weekly chart and static ward coverage map
- Employer portal: workforce compliance, department coverage, worker reminders, on-site camp booking and plan pricing (status only, with worker consent)
- Pilgrimage agency portal: travel groups, a rules engine for the Saudi meningococcal ACWY requirement, certificates and plan pricing
- Light and dark mode (header toggle, remembered per device, follows the system setting by default)
- Printable digital vaccine card
- Alerts and account/profile settings

## Dark mode

`src/theme-dark.css` is generated from `src/styles.css` by `scripts/gen-dark.mjs`. It runs automatically before `npm run dev` and `npm run build`, or on its own with `npm run theme`. Put hand-tuned dark fixes in `src/theme-dark-overrides.css`.

## Local development

```bash
npm install
npm run dev
```

For Vercel, run:

```bash
npm install
npm run build
npx vercel --prod
```

The Vercel project is configured to publish `dist/`. For Netlify, run `npm run build` and publish `dist/`; `netlify.toml` includes the static-site fallback. For GitHub Pages, publish the contents of `dist/`. The app uses hash-based screen navigation, so screen refreshes work on static hosting.

## Data and privacy

The app talks only to the Tika Tracker API (`tika_tracker_backend`, set with `VITE_API_URL`); it holds no keys. All data is synthetic. If the API is down, screens fall back to the sample household in `src/data/mock.ts` with an "offline" notice. Card scan: the user marks the dose table (the only part that may go to an AI service) and the name header (read on the API's own machine). The QR code contains only the Tika ID.

## Tools and libraries used

- AI tools used to write code: OpenAI ChatGPT (Codex) for the Round 1 UI; Anthropic Claude Code (Claude Opus 5.5) for the final-round build
- AI models used by the running app (through the backend): see the [AI disclosure](../README.md#ai-disclosure)
- React and React DOM
- Vite
- TypeScript
- Tailwind CSS, PostCSS and Autoprefixer
- lucide-react for icons
- qrcode.react for sample Tika ID QR codes
- Google Fonts: Montserrat and Noto Sans Bengali

## License

MIT. See `LICENSE`.
