import { Check, Eye, Phone, Timer, X } from "lucide-react"
import { CARD, ConsentStatus } from "@/components/kid"

function List({ items, yes }: { items: string[]; yes: boolean }) {
  const Icon = yes ? Check : X
  return (
    <ul className="mt-3 flex flex-col gap-2">
      {items.map((t) => (
        <li key={t} className="flex items-start gap-3">
          <Icon className={`mt-1 size-6 shrink-0 ${yes ? "text-kid-leaf" : "text-kid-coral"}`} aria-hidden />
          <span>{t}</span>
        </li>
      ))}
    </ul>
  )
}

export default function PrivacyPage() {
  return (
    <div className="flex flex-col gap-5">
      <h1 className="font-kid text-4xl font-extrabold">OGK làm gì?</h1>
      <p className="-mt-3 text-kid-muted">OGK giúp em dùng máy tính vừa đủ giờ. Đây là những gì OGK biết về em.</p>
      <section className={CARD}>
        <h2 className="font-kid text-2xl font-bold">Ứng dụng ghi nhận</h2>
        <List yes items={["Tên ứng dụng em mở", "Tên trang web em vào (chỉ tên, ví dụ: ten-trang.vn)", "Em dùng máy bao lâu", "Lúc nào em dùng"]} />
      </section>
      <section className={CARD}>
        <h2 className="font-kid text-2xl font-bold">Ứng dụng KHÔNG ghi nhận</h2>
        <List yes={false} items={["Những gì em gõ trên bàn phím", "Tin nhắn của em", "Hình chụp màn hình", "Địa chỉ đầy đủ của trang web"]} />
      </section>
      <section className={CARD}>
        <h2 className="flex items-center gap-2 font-kid text-2xl font-bold">
          <Eye className="size-6 text-kid-grape" aria-hidden /> Ai xem được
        </h2>
        <p className="mt-2">Chỉ có em và bố mẹ. Em xem được đúng những gì bố mẹ xem.</p>
      </section>
      <section className={CARD}>
        <h2 className="flex items-center gap-2 font-kid text-2xl font-bold">
          <Timer className="size-6 text-kid-grape" aria-hidden /> Lưu bao lâu
        </h2>
        <p className="mt-2">Lưu 90 ngày rồi tự xóa.</p>
      </section>
      <section className={CARD}>
        <h2 className="flex items-center gap-2 font-kid text-2xl font-bold">
          <Phone className="size-6 text-kid-grape" aria-hidden /> Em cần giúp đỡ?
        </h2>
        <p className="mt-2">Nếu em thấy lo lắng hoặc không an toàn, em có thể gọi Tổng đài quốc gia bảo vệ trẻ em: <strong>111</strong> (miễn phí).</p>
      </section>
      <ConsentStatus />
    </div>
  )
}
