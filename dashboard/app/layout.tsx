import { Geist_Mono, Inter, Inter_Tight } from "next/font/google"

import "./globals.css"
import "./glass.css"
import { SmoothScroll } from "@/components/smooth-scroll"
import { ThemeProvider } from "@/components/theme-provider"
import { Toaster } from "@/components/ui/sonner"
import { cn } from "@/lib/utils"

// Inter for text, Inter Tight for the hero headline (ui.md); both carry Vietnamese glyphs.
const sans = Inter({ subsets: ["latin", "vietnamese"], weight: ["400", "500", "600", "700"], variable: "--font-sans" })
const tight = Inter_Tight({ subsets: ["latin", "vietnamese"], weight: ["500", "600"], variable: "--font-tight" })
const fontMono = Geist_Mono({ subsets: ["latin"], variable: "--font-mono" })

export const metadata = { title: "Người Bạn Đồng Hành — Bảng điều khiển Gia đình", description: "Công cụ đồng hành minh bạch cho gia đình" }
export const viewport = { width: "device-width", initialScale: 1, viewportFit: "cover" }

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode
}>) {
  return (
    <html lang="vi" suppressHydrationWarning className={cn("antialiased", fontMono.variable, "font-sans", sans.variable, tight.variable)}>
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
