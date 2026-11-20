"use client"

import { useCallback, useEffect, useRef, useState } from "react"
import { errText } from "@/lib/api"

type Res<T> = { key: string; data: T | null; error: string | null }

/** deps must be primitives (they form the cache key). Keeps the previous data while reloading. */
export function useLoad<T>(fn: () => Promise<T>, deps: (string | number)[]) {
  const [tick, setTick] = useState(0)
  const reload = useCallback(() => setTick((t) => t + 1), []) // stable: safe in effect deps
  const [res, setRes] = useState<Res<T> | null>(null)
  const key = `${deps.join("|")}#${tick}`
  const fnRef = useRef(fn)
  useEffect(() => {
    fnRef.current = fn
  })
  useEffect(() => {
    let alive = true
    fnRef.current().then(
      (data) => alive && setRes({ key, data, error: null }),
      (e) => alive && setRes((p) => ({ key, data: p?.data ?? null, error: errText(e) })),
    )
    return () => {
      alive = false
    }
  }, [key])
  return {
    data: res?.data ?? null,
    error: res && res.key === key ? res.error : null,
    loading: !res || res.key !== key,
    reload,
  }
}
