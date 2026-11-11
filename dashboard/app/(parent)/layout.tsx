"use client"

import Link from "next/link"
import { useRouter } from "next/navigation"
import { LogOut, ShieldCheck } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Gate } from "@/components/states"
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

  return (
    <div className="min-h-svh">
      <header className="border-b bg-card">
        <div className="mx-auto flex max-w-5xl items-center justify-between gap-2 px-4 py-2">
          <Link href="/" className="flex min-h-11 items-center gap-2 font-semibold">
            <ShieldCheck className="size-5" aria-hidden /> OGK
          </Link>
          <div className="flex items-center gap-2">
            <span className="hidden max-w-48 truncate text-sm text-muted-foreground sm:inline">{me.data?.email}</span>
            <Button variant="outline" onClick={logout} className="min-h-11">
              <LogOut aria-hidden /> Đăng xuất
            </Button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-5xl px-4 py-6">
        <Gate state={me}>{() => children}</Gate>
      </main>
    </div>
  )
}
