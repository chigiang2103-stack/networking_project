"use client"

import { createContext, useContext } from "react"
import type { useLoad } from "@/hooks/use-load"
import type { Child, Task } from "@/lib/types"

export const ChildContext = createContext<Child | null>(null)
export function useChild(): Child {
  const c = useContext(ChildContext)
  if (!c) throw new Error("useChild outside ChildContext")
  return c
}

/** The layout loads the tasks for its badge; the page shows that same list, so the two always agree. */
export const TasksContext = createContext<ReturnType<
  typeof useLoad<Task[]>
> | null>(null)
export function useTasks() {
  const t = useContext(TasksContext)
  if (!t) throw new Error("useTasks outside TasksContext")
  return t
}
