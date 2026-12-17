"use client"

import { useRouter } from "next/navigation"
import { Gate } from "@/components/states"
import { ParentContext } from "@/components/glass/parent-context"
import { useLoad } from "@/hooks/use-load"
import { api, send, setCsrf } from "@/lib/api"

export default function ParentLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter()
  const me = useLoad(async () => {
    const m = await api<{ id: number; email: string; role: string; csrf_token: string }>("/api/auth/me")
    setCsrf(m.csrf_token)
    return m
  }, [])

  async function logout() {
    try {
      await send("/api/auth/logout", "POST")
    } finally {
      setCsrf(null)
      router.replace("/login")
    }
  }

  return <Gate state={me}>{(m) => <ParentContext.Provider value={{ id: m.id, email: m.email, logout }}>{children}</ParentContext.Provider>}</Gate>
}
