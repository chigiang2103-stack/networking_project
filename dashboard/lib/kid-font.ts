import { Baloo_2 } from "next/font/google"

// Baloo 2: round, friendly letters for a young reader; body text stays Be Vietnam Pro.
// Shared because dialogs render outside the kid layout (portal) and need the same variable.
export const kidFont = Baloo_2({ subsets: ["latin", "vietnamese"], weight: ["500", "600", "700", "800"], variable: "--font-kid" })
