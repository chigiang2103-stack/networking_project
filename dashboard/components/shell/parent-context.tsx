"use client"

import { createContext, useContext } from "react"

export type ParentMe = { id: number; email: string; logout: () => void }
export const ParentContext = createContext<ParentMe | null>(null)
export const useParent = () => useContext(ParentContext)
