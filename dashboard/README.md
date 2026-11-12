# OGK Dashboard

Giao diện phụ huynh và màn hình minh bạch cho trẻ (Next.js 16, toàn bộ tiếng Việt). Dashboard chỉ là giao diện: mọi dữ liệu lấy từ API FastAPI qua đường dẫn `/api/...` cùng origin.

## Chạy khi phát triển

1. Chạy server với origin của dashboard (server chỉ chấp nhận thao tác ghi khi header `Origin` khớp):

   ```bash
   OGK_ORIGIN=http://localhost:3000 <lệnh chạy server, cổng 8000>
   # nếu chạy bằng server/run.sh: sửa dòng OGK_ORIGIN trong server/.env (run.sh nạp .env và ghi đè biến môi trường)
   ```

2. Chạy dashboard:

   ```bash
   cd dashboard
   npm install
   npm run dev
   ```

3. Mở `http://localhost:3000` bằng Chrome hoặc Firefox. Cookie đăng nhập có thuộc tính `Secure`; chỉ trình duyệt coi `localhost` là an toàn mới lưu được cookie này qua http. Không dùng địa chỉ IP trong lúc dev.

Khi dev, `next.config.ts` chuyển `/api/*` tới `http://127.0.0.1:8000`.

## Build và chạy thật (sau Caddy)

```bash
npm run build
npm run start -- -H 127.0.0.1   # cổng 3000, chỉ nghe loopback
```

Caddy đặt dashboard và API cùng một origin (ví dụ `https://ogk.lab`): `/api/*` và `/ws/*` chuyển tới server FastAPI, còn lại chuyển tới `npm run start`. Server phải chạy với `OGK_ORIGIN` trùng origin đó. Ở production không có rewrite trong Next.js.

## Kiểm tra

```bash
npm run typecheck
npm run lint
npm run build
npx tsx lib/selfcheck.ts   # kiểm tra logic thuần: lưới lịch, tên miền, phút, giờ VN
```
