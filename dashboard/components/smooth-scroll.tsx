"use client"

import { useEffect } from "react"
import Lenis from "lenis"

/** Lenis smooth wheel scrolling for the whole page; off when the visitor asks for reduced motion. */
export function SmoothScroll() {
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return
    // autoToggle pauses Lenis while a dialog locks page scroll; nested scroll areas keep native scrolling
    const lenis = new Lenis({
      autoRaf: true,
      autoToggle: true,
      anchors: true,
      allowNestedScroll: true,
      stopInertiaOnNavigate: true,
    })
    return () => lenis.destroy()
  }, [])
  return null
}
