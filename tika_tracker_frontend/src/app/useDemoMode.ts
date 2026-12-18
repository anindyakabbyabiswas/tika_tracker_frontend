import { useEffect, useState } from 'react'
import { demoAccounts } from '../api/client'

let cached: Promise<boolean> | null = null

/** True only when the API runs with DEMO_MODE=true (it then lists the seeded demo accounts). Demo-only links, such as
 *  the demo guide, are hidden otherwise. Asked once per page load. */
export function useDemoMode(): boolean {
  const [demo, setDemo] = useState(false)
  useEffect(() => {
    let live = true
    cached ??= demoAccounts('family').then(r => r !== null)
    cached.then(v => { if (live) setDemo(v) })
    return () => { live = false }
  }, [])
  return demo
}
