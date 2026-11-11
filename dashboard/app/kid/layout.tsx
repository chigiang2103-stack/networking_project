"use client"

import Link from "next/link"
import { usePathname } from "next/navigation"
import { BookOpen, Clock, ShieldCheck } from "lucide-react"
import { cn } from "@/lib/utils"

const TABS = [
  ["/kid", "Hôm nay", Clock],
  ["/kid/luat", "Luật", BookOpen],
  ["/kid/quyen-rieng-tu", "Riêng tư", ShieldCheck],
] as const

export default function KidLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname()
  return (
    <div className="min-h-svh bg-amber-50 text-stone-900 dark:bg-stone-900 dark:text-amber-50">
      <main className="mx-auto max-w-2xl px-4 pt-6 pb-28 text-lg leading-relaxed">{children}</main>
      <nav aria-label="Màn hình của em" className="fixed inset-x-0 bottom-0 border-t-2 border-amber-300 bg-amber-100 dark:border-amber-700 dark:bg-stone-800">
        <ul className="mx-auto flex max-w-2xl">
          {TABS.map(([href, label, Icon]) => {
            const active = pathname === href
            return (
              <li key={href} className="flex-1">
                <Link
                  href={href}
                  aria-current={active ? "page" : undefined}
                  className={cn("flex min-h-16 flex-col items-center justify-center gap-0.5 text-base font-semibold focus-visible:ring-4 focus-visible:ring-orange-500 focus-visible:outline-none", active ? "bg-orange-500 text-white" : "text-stone-800 dark:text-amber-100")}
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
