"use client"

import { createContext, useContext } from "react"
import type { Child } from "@/lib/types"

export const ChildContext = createContext<Child | null>(null)
export function useChild(): Child {
  const c = useContext(ChildContext)
  if (!c) throw new Error("useChild outside ChildContext")
  return c
}
