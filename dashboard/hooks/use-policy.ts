"use client"

import { useState } from "react"
import { toast } from "sonner"
import { useLoad } from "@/hooks/use-load"
import { api, ApiError, errText, send } from "@/lib/api"
import type { Policy, PolicyInput } from "@/lib/types"

/** Loads the current policy; save() sends the FULL input (only the page's part changed) with base_version. */
export function usePolicy(childId: string) {
  const state = useLoad(() => api<Policy>(`/api/children/${childId}/policy`), [childId])
  const [saving, setSaving] = useState(false)
  const [conflict, setConflict] = useState(false)

  async function save(edit: (cur: PolicyInput) => PolicyInput): Promise<boolean> {
    const p = state.data
    if (!p) return false
    const { quota, schedule, apps, domains } = p.body
    const next = edit(structuredClone({ quota, schedule, apps, domains }))
    setSaving(true)
    try {
      await send(`/api/children/${childId}/policy`, "PUT", { ...next, base_version: p.version })
      setConflict(false)
      toast.success("Đã lưu. Máy của con sẽ nhận luật mới")
      state.reload()
      return true
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) setConflict(true)
      toast.error(errText(e))
      return false
    } finally {
      setSaving(false)
    }
  }

  return { ...state, saving, conflict, save }
}
