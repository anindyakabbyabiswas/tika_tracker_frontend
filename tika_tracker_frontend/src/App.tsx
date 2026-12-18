import { Building2, CheckCircle2, CreditCard, Plane, ShieldCheck, Stethoscope } from 'lucide-react'
import { BottomNav, Header } from './components/Shell'
import { EmployerPortal } from './screens/Partners'
import { AgencyScreen } from './screens/AgencyScreen'
import { AppProvider, useApp } from './app/AppContext'
import { FamilyProvider } from './app/FamilyData'
import { Modals } from './app/Modals'
import { ALERT_COUNT } from './app/ui'
import { LandingScreen } from './screens/LandingScreen'
import { RegisterScreen } from './screens/RegisterScreen'
import { HomeScreen } from './screens/HomeScreen'
import { FamilyScreen } from './screens/FamilyScreen'
import { PersonProfileScreen } from './screens/PersonProfileScreen'
import { RabiesScreen } from './screens/RabiesScreen'
import { ScanScreen } from './screens/ScanScreen'
import { AskScreen } from './screens/AskScreen'
import { RemindersScreen } from './screens/RemindersScreen'
import { AdultScreen } from './screens/AdultScreen'
import { ClinicScreen } from './screens/ClinicScreen'
import { BillingScreen } from './screens/BillingScreen'
import { AdminScreen } from './screens/AdminScreen'
import { DigitalCardScreen } from './screens/DigitalCardScreen'
import { AlertsScreen } from './screens/AlertsScreen'
import { AccountScreen } from './screens/AccountScreen'

const familyScreens = ['home', 'family', 'profile-person', 'rabies', 'scan', 'ask', 'reminders', 'adult', 'alerts', 'profile', 'digital']

export default function App() {
  return <AppProvider><FamilyProvider><Shell/></FamilyProvider></AppProvider>
}

function Shell() {
  const { d, screen, go, lang, setLang, theme, setTheme, notify, toast, setModal } = useApp()
  const partnerScreen = screen === 'clinic' || screen === 'employer' || screen === 'agency' || screen === 'billing' || screen === 'admin'
  const familyScreen = familyScreens.includes(screen)

  return <div className="app-shell">
    <Header theme={theme} toggleTheme={() => setTheme(t => t === 'dark' ? 'light' : 'dark')} lang={lang} setLang={setLang} onHome={() => go('landing')} mode={partnerScreen ? 'clinic' : familyScreen ? 'family' : 'landing'} page={screen} navigate={go} alertCount={ALERT_COUNT} />
    {screen === 'landing' && <LandingScreen/>}
    {screen === 'register' && <RegisterScreen/>}
    {screen === 'home' && <HomeScreen/>}
    {screen === 'family' && <FamilyScreen/>}
    {screen === 'profile-person' && <PersonProfileScreen/>}
    {screen === 'rabies' && <RabiesScreen/>}
    {screen === 'scan' && <ScanScreen/>}
    {screen === 'ask' && <AskScreen/>}
    {screen === 'reminders' && <RemindersScreen/>}
    {screen === 'adult' && <AdultScreen/>}
    {partnerScreen && <div className="portal-tabs-wrap"><nav className="portal-tabs" aria-label="Partner portals">{([['clinic',Stethoscope],['employer',Building2],['agency',Plane],['billing',CreditCard],['admin',ShieldCheck]] as const).map(([id,Icon]) => <button key={id} className={screen===id?'active':''} aria-current={screen===id?'page':undefined} onClick={() => go(id)}><Icon size={16}/>{d.portalS[id]}</button>)}</nav></div>}
    {screen === 'employer' && <EmployerPortal notify={notify}/>}
    {screen === 'agency' && <AgencyScreen/>}
    {screen === 'clinic' && <ClinicScreen/>}
    {screen === 'billing' && <BillingScreen/>}
    {screen === 'admin' && <AdminScreen/>}
    {screen === 'digital' && <DigitalCardScreen/>}
    {screen === 'alerts' && <AlertsScreen/>}
    {screen === 'profile' && <AccountScreen/>}

    {familyScreen && screen!=='clinic' && <BottomNav lang={lang} page={screen} navigate={go} alertCount={ALERT_COUNT}/>}
    <footer className={`site-footer ${familyScreen?'with-nav':''}`}><span>© 2026 Tika Tracker · A demo for healthier families</span><button onClick={() => setModal('guide')}>Demo guide</button></footer>
    {toast && <div className="toast"><CheckCircle2 size={17}/>{toast}</div>}
    <Modals/>
  </div>
}
