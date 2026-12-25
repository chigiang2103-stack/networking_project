import { Be_Vietnam_Pro, Geist_Mono } from "next/font/google"

import "./globals.css"
import { SmoothScroll } from "@/components/smooth-scroll"
import { ThemeProvider } from "@/components/theme-provider"
import { Toaster } from "@/components/ui/sonner"
import { cn } from "@/lib/utils"

// drawn for Vietnamese, so stacked accents (ế, ộ, ữ) stay clear at small sizes
const sans = Be_Vietnam_Pro({
  subsets: ["latin", "vietnamese"],
  weight: ["400", "500", "600"],
  variable: "--font-sans",
})
// codes only: pairing code, SHA-256
const fontMono = Geist_Mono({ subsets: ["latin"], variable: "--font-mono" })

export const metadata = {
  title: "OGK, giờ dùng máy của con",
  description:
    "OpenGuard Kids: bố mẹ đặt giờ dùng máy, con xem được cùng luật và cùng báo cáo",
}
export const viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
}

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode
}>) {
  return (
    <html
      lang="vi"
      suppressHydrationWarning
      className={cn(
        "antialiased",
        fontMono.variable,
        "font-sans",
        sans.variable
      )}
    >
      <body>
        <SmoothScroll />
        <ThemeProvider>
          {children}
          <Toaster />
        </ThemeProvider>
      </body>
    </html>
  )
}
