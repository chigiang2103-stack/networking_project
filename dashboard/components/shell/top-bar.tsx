"use client"

import { LogOut } from "lucide-react"
import { Logo } from "@/components/shell/brand"
import { useParent } from "@/components/shell/parent-context"
import { ThemeSwitch } from "@/components/shell/theme-switch"
import { Button } from "@/components/ui/button"

/** The bar of the pages that are not about one child: the list of children and the admin page. */
export function TopBar() {
  const me = useParent()
  return (
    <header className="flex h-14 items-center gap-3 border-b px-4 sm:px-6">
      <Logo className="mr-auto" />
      <span className="hidden truncate text-sm text-muted-foreground sm:block">
        {me?.email}
      </span>
      <ThemeSwitch />
      <Button
        variant="outline"
        size="sm"
        onClick={me?.logout}
        aria-label="Đăng xuất"
      >
        <LogOut aria-hidden />
        <span className="hidden sm:inline">Đăng xuất</span>
      </Button>
    </header>
  )
}
