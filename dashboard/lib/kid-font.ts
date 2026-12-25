import { Baloo_2 } from "next/font/google"

// Baloo 2: round, friendly letters for the child's headlines only.
// Shared because dialogs render outside the kid layout (portal) and need the same variable.
export const kidFont = Baloo_2({
  subsets: ["latin", "vietnamese"],
  weight: ["600"],
  variable: "--font-kid",
})
