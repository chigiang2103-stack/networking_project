import { Check, Eye, Phone, Timer, X } from "lucide-react"
import { FadeIn } from "@/components/fade-in"

const CARD = "kid-in rounded-3xl border-2 border-amber-200 bg-white p-5 dark:border-stone-700 dark:bg-stone-800"

function List({ items, yes }: { items: string[]; yes: boolean }) {
  const Icon = yes ? Check : X
  return (
    <ul className="mt-3 flex flex-col gap-2">
      {items.map((t) => (
        <li key={t} className="flex items-start gap-3">
          <Icon className={`mt-1 size-6 shrink-0 ${yes ? "text-green-700 dark:text-green-400" : "text-red-700 dark:text-red-400"}`} aria-hidden />
          <span>{t}</span>
        </li>
      ))}
    </ul>
  )
}

export default function PrivacyPage() {
  return (
    <FadeIn className="flex flex-col gap-5">
      <h1 className="kid-in text-3xl font-extrabold">Ứng dụng này ghi nhận gì về em</h1>
      <section className={CARD}>
        <h2 className="text-xl font-bold">Ứng dụng ghi nhận</h2>
        <List yes items={["Tên ứng dụng em mở", "Tên trang web em vào (chỉ tên, ví dụ: ten-trang.vn)", "Em dùng máy bao lâu", "Lúc nào em dùng"]} />
      </section>
      <section className={CARD}>
        <h2 className="text-xl font-bold">Ứng dụng KHÔNG ghi nhận</h2>
        <List yes={false} items={["Những gì em gõ trên bàn phím", "Tin nhắn của em", "Hình chụp màn hình", "Địa chỉ đầy đủ của trang web"]} />
      </section>
      <section className={CARD}>
        <h2 className="flex items-center gap-2 text-xl font-bold">
          <Eye className="size-6 text-orange-600" aria-hidden /> Ai xem được
        </h2>
        <p className="mt-2">Chỉ có em và bố mẹ. Em xem được đúng những gì bố mẹ xem.</p>
      </section>
      <section className={CARD}>
        <h2 className="flex items-center gap-2 text-xl font-bold">
          <Timer className="size-6 text-orange-600" aria-hidden /> Lưu bao lâu
        </h2>
        <p className="mt-2">Lưu 90 ngày rồi tự xóa.</p>
      </section>
      <section className={CARD}>
        <h2 className="flex items-center gap-2 text-xl font-bold">
          <Phone className="size-6 text-orange-600" aria-hidden /> Em cần giúp đỡ?
        </h2>
        <p className="mt-2">Nếu em thấy lo lắng hoặc không an toàn, em có thể gọi Tổng đài quốc gia bảo vệ trẻ em: <strong>111</strong> (miễn phí).</p>
      </section>
    </FadeIn>
  )
}
