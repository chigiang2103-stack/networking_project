"use client"

import { useEffect } from "react"
import { usePathname, useRouter } from "next/navigation"
import { Gate } from "@/components/states"
import { ParentContext } from "@/components/shell/parent-context"
import { useLoad } from "@/hooks/use-load"
import { api, send, setCsrf } from "@/lib/api"

export default function ParentLayout({
  children,
}: {
  children: React.ReactNode
}) {
  const router = useRouter()
  const pathname = usePathname()
  const me = useLoad(async () => {
    const m = await api<{
      id: number
      email: string
      role: string
      csrf_token: string
    }>("/api/auth/me")
    setCsrf(m.csrf_token)
    return m
  }, [])

  // each role has its own pages; the server refuses the other role's API anyway (403)
  const home = me.data?.role === "admin" ? "/admin" : "/"
  const wrong = !!me.data && (home === "/admin") !== (pathname === "/admin")
  useEffect(() => {
    if (wrong) router.replace(home)
  }, [wrong, home, router])

  async function logout() {
    try {
      await send("/api/auth/logout", "POST")
    } finally {
      setCsrf(null)
      router.replace("/login")
    }
  }

  return (
    <Gate state={me}>
      {(m) =>
        wrong ? null : (
          <ParentContext.Provider value={{ id: m.id, email: m.email, logout }}>
            {children}
          </ParentContext.Provider>
        )
      }
    </Gate>
  )
}
