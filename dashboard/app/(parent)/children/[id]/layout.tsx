"use client"

import Link from "next/link"
import { useParams, usePathname } from "next/navigation"
import { ArrowLeft, CircleCheck, CircleDashed } from "lucide-react"
import { ChildContext } from "@/components/child-context"
import { Gate } from "@/components/states"
import { useLoad } from "@/hooks/use-load"
import { api } from "@/lib/api"
import type { Child } from "@/lib/types"
import { formatVnDate } from "@/lib/time"
import { cn } from "@/lib/utils"

const TABS = [
  ["", "Tổng quan"],
  ["/schedule", "Giờ dùng máy"],
  ["/rules", "Quy tắc"],
  ["/requests", "Yêu cầu"],
  ["/reports", "Báo cáo"],
  ["/audit", "Nhật ký"],
] as const

export default function ChildLayout({ children }: { children: React.ReactNode }) {
  const { id } = useParams<{ id: string }>()
  const pathname = usePathname()
  const child = useLoad(() => api<Child>(`/api/children/${id}`), [id])
  const base = `/children/${id}`

  return (
    <Gate state={child}>
      {(c) => (
        <ChildContext.Provider value={c}>
          <div className="flex flex-col gap-6">
            <div>
              <Link href="/" className="inline-flex min-h-11 items-center gap-1 text-sm text-muted-foreground hover:underline">
                <ArrowLeft className="size-4" aria-hidden /> Tất cả các con
              </Link>
              <h1 className="text-3xl font-bold sm:text-4xl">{c.nickname}</h1>
              {c.consent_at ? (
                <p className="mt-2 flex items-center gap-1.5 text-sm text-muted-foreground">
                  <CircleCheck className="size-4 text-brand" aria-hidden /> {c.nickname} đã đọc và đồng ý dùng OGK ngày {formatVnDate(c.consent_at)}
                </p>
              ) : (
                <p className="mt-2 flex items-center gap-1.5 text-sm text-muted-foreground">
                  <CircleDashed className="size-4" aria-hidden /> {c.nickname} chưa xác nhận đã hiểu OGK. Mở &quot;Màn hình của con&quot; ở trang Tổng quan để bé đọc và bấm đồng ý.
                </p>
              )}
            </div>
            <nav aria-label="Mục của trẻ" className="-mx-4 overflow-x-auto px-4 py-1">
              <ul className="flex w-max gap-1 rounded-full bg-muted p-1">
                {TABS.map(([suffix, label]) => {
                  const href = base + suffix
                  const active = pathname === href
                  return (
                    <li key={suffix}>
                      <Link
                        href={href}
                        aria-current={active ? "page" : undefined}
                        className={cn(
                          "flex min-h-11 items-center rounded-full px-4 text-sm font-medium transition-colors focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none",
                          active ? "bg-foreground text-background" : "text-muted-foreground hover:text-foreground",
                        )}
                      >
                        {label}
                      </Link>
                    </li>
                  )
                })}
              </ul>
            </nav>
            {children}
          </div>
        </ChildContext.Provider>
      )}
    </Gate>
  )
}
