import { useEffect, useState, type ReactNode } from 'react'
import { CheckCircle2, UserPlus } from 'lucide-react'
import { Button } from './components/ui/button'
import { Card as UiCard, CardContent, CardDescription, CardHeader, CardTitle } from './components/ui/card'
import { AuthProvider, useAuth } from './app/AuthContext'
import { SignInPanel } from './components/panels/SignInPanel'
import { OrgGate } from './components/panels/OrgGate'
import type { MeAccount, NotificationsOut } from './api/types'
import { api } from './api/client'
import { BottomNav, Header } from './components/Shell'
import { EmployerScreen } from './screens/EmployerScreen'
import { AgencyClientsScreen } from './screens/AgencyClientsScreen'
import { ClinicPatientsScreen } from './screens/ClinicPatientsScreen'
import { ClinicVaccinesScreen } from './screens/ClinicVaccinesScreen'
import { ClinicStockScreen } from './screens/ClinicStockScreen'
import { ClinicAppointmentsScreen } from './screens/ClinicAppointmentsScreen'
import { MyVaccinationsScreen } from './screens/MyVaccinationsScreen'
import { AgencyScreen } from './screens/AgencyScreen'
import { AppProvider, useApp } from './app/AppContext'
import { FamilyProvider } from './app/FamilyData'
import { Modals } from './app/Modals'
import { panelOf, type PanelId } from './app/ui'
import { useDemoMode } from './app/useDemoMode'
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
import { VaccinesScreen } from './screens/VaccinesScreen'
import { AccountScreen } from './screens/AccountScreen'

const familyScreens = ['home', 'vaccines', 'my-vaccinations', 'family', 'profile-person', 'rabies', 'scan', 'ask', 'reminders', 'adult', 'alerts', 'profile', 'digital']

export default function App() {
  return <AppProvider><AuthProvider><FamilyProvider><Shell/></FamilyProvider></AuthProvider></AppProvider>
}

/** An organisation panel opens only for an approved organisation (FR-ADM-03); accounts made before org links
 *  existed are judged by their directory link. */
const orgOpen = (me: MeAccount, panel: PanelId) =>
  me.org ? me.org.status === 'approved' && me.org.type === panel : panel === 'clinic' ? !!me.clinic_id : panel === 'agency' ? !!me.agency_id : false

function Shell() {
  const { d, screen, go, lang, setLang, theme, setTheme, notify, toast, setModal } = useApp()
  const { account } = useAuth()
  const demo = useDemoMode()
  const panel = panelOf(screen)
  const me = panel ? account(panel) : null
  const isOrgPanel = panel === 'clinic' || panel === 'employer' || panel === 'agency'
  const open = !!me && (!isOrgPanel || orgOpen(me, panel))
  const hasRecord = !!me?.tika_id
  const familyScreen = panel === 'family' && familyScreens.includes(screen)
  const showFamilyNav = familyScreen && open && hasRecord
  const [unreadAlerts, setUnreadAlerts] = useState(0)

  useEffect(() => {
    if (!showFamilyNav) { setUnreadAlerts(0); return }
    if (screen === 'alerts') return   // AlertsScreen fetches the full list and calls onChanged(unread)
    let stop = false
    api<NotificationsOut>('family', '/notifications?limit=1').then(r => { if (!stop) setUnreadAlerts(r.unread) }).catch(() => { /* keep last count */ })
    return () => { stop = true }
  }, [showFamilyNav, screen, me?.tika_id])

  let body: ReactNode
  if (!panel) body = <LandingScreen/>
  else if (me === undefined) body = <main className="content py-16 text-center text-muted-foreground">{d.authS.loading}</main>
  else if (me === null) body = <SignInPanel key={panel} panel={panel}/>
  else if (isOrgPanel && !open) body = <OrgGate panel={panel} me={me}/>
  else if (panel === 'family' && !hasRecord && screen !== 'register') body = <NoRecord/>
  else body = <>
    {screen === 'register' && <RegisterScreen/>}
    {screen === 'home' && <HomeScreen/>}
    {screen === 'family' && <FamilyScreen/>}
    {screen === 'profile-person' && <PersonProfileScreen/>}
    {screen === 'rabies' && <RabiesScreen/>}
    {screen === 'scan' && <ScanScreen/>}
    {screen === 'ask' && <AskScreen/>}
    {screen === 'reminders' && <RemindersScreen/>}
    {screen === 'adult' && <AdultScreen/>}
    {screen === 'employer' && <EmployerScreen/>}
    {screen === 'agency' && <AgencyScreen/>}
    {screen === 'clinic' && <ClinicScreen/>}
    {screen === 'clinic-patients' && <ClinicPatientsScreen/>}
    {screen === 'clinic-vaccines' && <ClinicVaccinesScreen/>}
    {screen === 'clinic-stock' && <ClinicStockScreen/>}
    {screen === 'clinic-appointments' && <ClinicAppointmentsScreen/>}
    {screen === 'my-vaccinations' && <MyVaccinationsScreen/>}
    {screen === 'agency-clients' && <AgencyClientsScreen/>}
    {(screen === 'clinic-billing' || screen === 'employer-billing' || screen === 'agency-billing') && isOrgPanel && <BillingScreen key={panel} panel={panel}/>}
    {screen === 'admin' && <AdminScreen/>}
    {screen === 'digital' && <DigitalCardScreen/>}
    {screen === 'vaccines' && <VaccinesScreen/>}
    {screen === 'alerts' && <AlertsScreen onChanged={setUnreadAlerts}/>}
    {screen === 'profile' && <AccountScreen/>}
  </>

  return <div className="app-shell">
    <Header theme={theme} toggleTheme={() => setTheme(t => t === 'dark' ? 'light' : 'dark')} lang={lang} setLang={setLang} onHome={() => go('landing')}
      panel={me ? panel : null} familyNav={showFamilyNav} orgNav={isOrgPanel && open} page={screen} navigate={go} alertCount={unreadAlerts} />
    {body}
    {showFamilyNav && <BottomNav lang={lang} page={screen} navigate={go} alertCount={unreadAlerts}/>}
    <footer className={`site-footer ${showFamilyNav ? 'with-nav' : ''}`}><span>© 2026 Tika Tracker · {d.landS.footer}</span>{demo && <button onClick={() => setModal('guide')}>{d.demoGuide}</button>}</footer>
    {toast && <div className="toast"><CheckCircle2 size={17}/>{toast}</div>}
    <Modals/>
  </div>
}

/** FR-ACC-04: a new family account has no record yet; it adds its own record before anything else. */
function NoRecord() {
  const { d, go } = useApp()
  const a = d.authS
  return <main className="content mx-auto w-full max-w-xl py-10">
    <UiCard className="rounded-2xl shadow-sm">
      <CardHeader><CardTitle className="text-2xl">{a.noRecordTitle}</CardTitle><CardDescription>{a.noRecordText}</CardDescription></CardHeader>
      <CardContent><Button onClick={() => go('register')}><UserPlus className="mr-2 size-4"/>{a.addMyRecord}</Button></CardContent>
    </UiCard>
  </main>
}
