"use client"

import Link from "next/link"
import { useRouter } from "next/navigation"
import { LogOut } from "lucide-react"
import { Brand } from "@/components/brand"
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
      <header className="sticky top-0 z-40 border-b bg-background/85 backdrop-blur-md">
        <div className="mx-auto flex max-w-5xl items-center justify-between gap-2 px-4 py-2">
          <Link href="/" className="flex min-h-11 items-center rounded-lg focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none">
            <Brand />
          </Link>
          <div className="flex items-center gap-1">
            <span className="hidden max-w-56 truncate text-sm text-muted-foreground sm:inline">{me.data?.email}</span>
            <Button variant="ghost" onClick={logout} className="min-h-11 px-3">
              <LogOut aria-hidden /> Đăng xuất
            </Button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-5xl px-4 py-8 sm:py-10">
        <Gate state={me}>{() => children}</Gate>
      </main>
    </div>
  )
}
