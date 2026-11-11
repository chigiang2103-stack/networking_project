"use client"

import { useRef } from "react"
import gsap from "gsap"
import { useGSAP } from "@gsap/react"

/** Gentle entrance for children with class "kid-in". Skipped for prefers-reduced-motion. */
export function FadeIn({ children, className }: { children: React.ReactNode; className?: string }) {
  const ref = useRef<HTMLDivElement>(null)
  useGSAP(
    () => {
      if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return
      gsap.from(".kid-in", { opacity: 0, y: 12, duration: 0.45, stagger: 0.08, ease: "power2.out", clearProps: "all" })
    },
    { scope: ref },
  )
  return (
    <div ref={ref} className={className}>
      {children}
    </div>
  )
}
