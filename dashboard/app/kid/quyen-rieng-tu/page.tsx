import { Check, Eye, Phone, Timer, X } from "lucide-react"
import { CARD, ConsentStatus } from "@/components/kid"

function List({ items, yes }: { items: string[]; yes: boolean }) {
  const Icon = yes ? Check : X
  return (
    <ul className="mt-3 flex flex-col gap-2">
      {items.map((t) => (
        <li key={t} className="flex items-start gap-3">
          <Icon
            className={`mt-1 size-4 shrink-0 ${yes ? "text-foreground" : "text-muted-foreground"}`}
            aria-hidden
          />
          <span>{t}</span>
        </li>
      ))}
    </ul>
  )
}

export default function PrivacyPage() {
  return (
    <div className="flex flex-col gap-4">
      <p className="text-muted-foreground">
        OGK giúp em dùng máy tính vừa đủ giờ. Đây là những gì OGK biết về em.
      </p>
      <section className={CARD}>
        <h2 className="font-kid text-xl font-semibold">OGK ghi lại</h2>
        <List
          yes
          items={[
            "Tên ứng dụng em đang dùng",
            "Tên trang web em vào (chỉ tên, ví dụ: ten-trang.vn)",
            "Em dùng máy bao lâu",
            "Lúc nào em dùng",
            "Lý do em viết khi xin thêm giờ",
            "Nhiệm vụ bố mẹ giao cho em và lúc em báo đã làm xong",
          ]}
        />
      </section>
      <section className={CARD}>
        <h2 className="font-kid text-xl font-semibold">OGK không ghi lại</h2>
        <List
          yes={false}
          items={[
            "Những gì em gõ trên bàn phím",
            "Tin nhắn của em",
            "Hình chụp màn hình",
            "Địa chỉ đầy đủ của trang web",
            "Những lần OGK nhắc em nghỉ mắt",
          ]}
        />
      </section>
      <section className={CARD}>
        <h2 className="flex items-center gap-2 font-kid text-xl font-semibold">
          <Eye className="size-4 text-muted-foreground" aria-hidden /> Ai xem
          được
        </h2>
        <p className="mt-2">
          Chỉ có em và bố mẹ. Em xem được đúng những gì bố mẹ xem.
        </p>
      </section>
      <section className={CARD}>
        <h2 className="flex items-center gap-2 font-kid text-xl font-semibold">
          <Timer className="size-4 text-muted-foreground" aria-hidden /> Lưu bao
          lâu
        </h2>
        <p className="mt-2">Lưu 90 ngày rồi tự xóa.</p>
      </section>
      <section className={CARD}>
        <h2 className="flex items-center gap-2 font-kid text-xl font-semibold">
          <Phone className="size-4 text-muted-foreground" aria-hidden /> Em cần
          giúp đỡ?
        </h2>
        <p className="mt-2">
          Nếu em thấy lo lắng hoặc không an toàn, em có thể gọi Tổng đài quốc
          gia bảo vệ trẻ em: <strong>111</strong> (miễn phí).
        </p>
      </section>
      <ConsentStatus />
    </div>
  )
}
