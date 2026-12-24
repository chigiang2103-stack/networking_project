"use client"

import { Suspense, useEffect, useRef, useState } from "react"
import { useRouter, useSearchParams } from "next/navigation"
import { Reopen } from "@/components/kid"
import { send } from "@/lib/api"

/** /kid?t=<one-time token>: trade it for the kid cookie, then show the stage (rendered by the layout). */
function Entry() {
  const router = useRouter()
  const token = useSearchParams().get("t")
  const [expired, setExpired] = useState(false)
  const used = useRef<string | null>(null) // one-time token: strict mode runs effects twice

  useEffect(() => {
    if (!token || used.current === token) return
    used.current = token
    send("/api/kid/session", "POST", { token }).then(
      () => router.replace("/kid"),
      () => setExpired(true)
    )
  }, [token, router])

  if (expired)
    return (
      <div className="relative z-10 mx-auto max-w-md p-6 pt-28">
        <Reopen />
      </div>
    )
  return null
}

export default function KidPage() {
  return (
    <Suspense fallback={null}>
      <Entry />
    </Suspense>
  )
}
