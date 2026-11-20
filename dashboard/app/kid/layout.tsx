"use client"

import Link from "next/link"
import { usePathname } from "next/navigation"
import { BookOpen, ShieldCheck, Sun } from "lucide-react"
import { kidFont } from "@/lib/kid-font"
import { cn } from "@/lib/utils"


const TABS = [
  ["/kid", "Hôm nay", Sun],
  ["/kid/luat", "Luật", BookOpen],
  ["/kid/quyen-rieng-tu", "OGK làm gì?", ShieldCheck],
] as const

export default function KidLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname()
  return (
    <div className={cn(kidFont.variable, "min-h-svh bg-kid-bg text-kid-ink")}>
      <main className="mx-auto max-w-2xl px-4 pt-6 pb-32 text-lg leading-relaxed">{children}</main>
      <nav aria-label="Màn hình của em" className="fixed inset-x-0 bottom-0 z-40 px-3 pb-3">
        <ul className="mx-auto flex max-w-2xl gap-1 rounded-[26px] border-2 border-kid-line bg-kid-card p-1.5 shadow-[0_8px_24px_-12px_rgb(16_38_59/0.35)]">
          {TABS.map(([href, label, Icon]) => {
            const active = pathname === href
            return (
              <li key={href} className="flex-1">
                <Link
                  href={href}
                  aria-current={active ? "page" : undefined}
                  className={cn(
                    "flex min-h-14 flex-col items-center justify-center rounded-[20px] text-base font-bold transition-colors focus-visible:ring-4 focus-visible:ring-kid-grape/40 focus-visible:outline-none",
                    active ? "bg-kid-grape text-kid-grape-ink" : "text-kid-muted hover:text-kid-ink",
                  )}
                >
                  <Icon className="size-6" aria-hidden /> {label}
                </Link>
              </li>
            )
          })}
        </ul>
      </nav>
    </div>
  )
}
