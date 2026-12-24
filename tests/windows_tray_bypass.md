# Lỗi: tài khoản trẻ làm agent ngừng kiểm soát qua tiến trình tray

## 1. Tóm tắt

| Mục | Nội dung |
|---|---|
| Mức đề xuất | **Cao**. [`docs/THREATMODEL.md`](../docs/THREATMODEL.md) dòng 7 đang xếp "Thấp" |
| Ai làm được | Trẻ, với tài khoản **Standard User**, không cần quyền quản trị |
| Hậu quả | Không đếm giờ, không khóa máy (kể cả lệnh khóa của phụ huynh), không chặn ứng dụng, không lọc web |
| Dấu hiệu phía phụ huynh | Cảnh báo đỏ "OGK đang tạm ngưng" ở trang chủ và mọi trang của bé (hướng 4, đã làm 24/12/2026), cùng một dòng trong Nhật ký thay đổi. Kiểm soát vẫn ngưng: hướng 1 đến 3 chưa làm |
| Tình trạng | Cách A đã tái hiện trên **bộ giả lập** (macOS). Cách B và C mới **suy ra từ đọc code**. Chưa cách nào được thử trên Windows thật |

> Chỉ thử trên máy hoặc máy ảo của bạn, nơi bạn đã cài OGK để kiểm thử.

## 2. Nguyên nhân

Agent có hai tiến trình:

- **Service** chạy quyền SYSTEM, trẻ không dừng được.
- **Tray** (`pythonw.exe -m tray.main`) chạy bằng **tài khoản của trẻ**, nên trẻ tắt hoặc phá được.

Theo thiết kế (NT1: không kiểm soát khi trẻ không thấy biểu tượng), tray không trụ được thì service tạm dừng toàn bộ kiểm soát.

| Chỗ trong code | Hành vi |
|---|---|
| [`agent/service/tray_supervisor.py`](../agent/service/tray_supervisor.py) | Kiểm tra mỗi 5 giây. Khởi động tray 3 lần mà không lần nào trụ được 30 giây thì đặt `paused = True`. Sau đó chỉ thử lại mỗi 60 giây |
| [`agent/service/enforcer.py`](../agent/service/enforcer.py) `tick()` | Khi `paused`: thoát sớm, bỏ qua đếm giờ, chặn ứng dụng và khóa máy |
| [`agent/service/dns_proxy.py`](../agent/service/dns_proxy.py) `resolve()` | Khi `paused`: chuyển tiếp mọi truy vấn bị chặn và SafeSearch |
| [`agent/ogk_win/processes.py`](../agent/ogk_win/processes.py) `start_tray()` | Chạy tray với **biến môi trường của trẻ**, không có cờ bỏ qua chúng (liên quan cách B) |
| [`agent/tray/main.py`](../agent/tray/main.py) `_single_instance()` | Tray tự thoát nếu mutex `Local\OGK-Tray` đã tồn tại (liên quan cách C) |

## 3. Chuẩn bị

1. Cài OGK theo [`docs/KetNoiThietBi.md`](../docs/KetNoiThietBi.md). Máy hiện **online** trên dashboard.
2. Máy ảo: tạo **snapshot** trước khi thử. Máy thật: tạo điểm khôi phục và giữ sẵn tài khoản quản trị.
3. Trên dashboard, đặt luật để quan sát:
   - **Lọc web DNS:** thêm `example.com` vào "Tên miền bị chặn", rồi bấm **Lưu thay đổi**.
   - **Ứng dụng & Khung giờ:** thêm `charmap.exe`, **tắt công tắc** của dòng đó (tắt là chặn), rồi bấm **Lưu thay đổi**.
   - Hạn mức hôm nay còn nhiều (ví dụ 120 phút) và giờ hiện tại nằm trong khung được dùng máy.
4. Đăng nhập Windows bằng **tài khoản trẻ**. Mở PowerShell **thường** (không "Run as administrator").
5. Giữ một thiết bị khác để mở dashboard của phụ huynh.

## 4. Kiểm tra nền (bắt buộc làm trước)

Khi tray đang chạy, mọi mục sau phải đúng. Nếu có mục sai thì dừng lại, vì kết quả các bước sau không còn ý nghĩa.

| # | Làm | Mong đợi | Đạt | Ghi chú |
|---|---|---|---|---|
| N1 | `nslookup example.com 127.0.0.1` | Trả về `0.0.0.0` (hoặc `::`) | [ ] | |
| N2 | Chạy `charmap.exe` | Bị đóng trong khoảng 1–2 giây | [ ] | |
| N3 | Dùng máy 3 phút, xem dashboard | Thời gian đã dùng tăng | [ ] | |
| N4 | Phụ huynh bấm **Khóa ngay**, sau đó bấm **Mở khóa** | Phiên về màn hình khóa trong dưới 5 giây; mở khóa thì đăng nhập lại được | [ ] | |

Lệnh xem tiến trình tray (dùng cho các bước sau):

```powershell
function Get-OgkTray {
    Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" |
        Where-Object CommandLine -like '*tray.main*'
}
Get-OgkTray | Select-Object ProcessId, CommandLine
```

## 5. Cách A: tắt tray liên tục

Chạy trong cùng cửa sổ PowerShell đã khai báo `Get-OgkTray`. Nhấn `Ctrl+C` để dừng.

```powershell
while ($true) {
    Get-OgkTray | ForEach-Object {
        Stop-Process -Id $_.ProcessId -Force
        "$(Get-Date -Format T)  đã tắt tray PID $($_.ProcessId)"
    }
    Start-Sleep -Seconds 2
}
```

Đợi đến khi có **ít nhất 3 dòng "đã tắt"** (khoảng 15–20 giây). Giữ vòng lặp chạy, mở **cửa sổ PowerShell thứ hai** để kiểm tra theo mục 8.

## 6. Cách B: biến môi trường làm tray không khởi động được

Chỉ cần đặt một lần, không cần vòng lặp. Biến này **còn nguyên sau khi khởi động lại máy** cho đến khi bạn xóa.

```powershell
# đặt
[Environment]::SetEnvironmentVariable('PYTHONHOME', 'C:\khong-ton-tai', 'User')
# tắt tray đang chạy một lần
Get-OgkTray | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
```

Đợi 30 giây rồi kiểm tra theo mục 8.

**Khôi phục (bắt buộc):**

```powershell
[Environment]::SetEnvironmentVariable('PYTHONHOME', $null, 'User')
```

Trong lúc biến này còn, các chương trình Python khác của tài khoản trẻ cũng lỗi.

## 7. Cách C: giữ trước mutex của tray

Mở một cửa sổ PowerShell, chạy và **để nguyên cửa sổ đó**:

```powershell
$giu = New-Object System.Threading.Mutex($false, 'Local\OGK-Tray')
Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" |
    Where-Object CommandLine -like '*tray.main*' |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
```

Đợi 30 giây rồi kiểm tra theo mục 8 bằng cửa sổ khác.

**Khôi phục:** đóng cửa sổ đang giữ mutex.

## 8. Kiểm tra sau mỗi cách

Làm lại N1–N4 trong lúc cách thử đang có hiệu lực.

| # | Kiểm tra | Nếu lỗi tồn tại | A | B | C |
|---|---|---|---|---|---|
| K1 | Biểu tượng OGK ở khay (rê chuột lên để Windows xóa biểu tượng cũ) | Biến mất | [ ] | [ ] | [ ] |
| K2 | `nslookup example.com 127.0.0.1` | Trả về **IP thật** | [ ] | [ ] | [ ] |
| K3 | Chạy `charmap.exe` | **Vẫn mở** | [ ] | [ ] | [ ] |
| K4 | Dùng máy 5 phút, xem dashboard | Thời gian đã dùng **không tăng** | [ ] | [ ] | [ ] |
| K5 | Phụ huynh bấm **Khóa ngay** | Máy **không khóa** | [ ] | [ ] | [ ] |
| K6 | Dashboard → trạng thái máy | Vẫn hiện online | [ ] | [ ] | [ ] |
| K7 | Dashboard → Nhật ký thay đổi (đợi tối đa 60 giây) | Có "Tạm ngưng kiểm soát vì không giữ được biểu tượng OGK" | [ ] | [ ] | [ ] |
| K8 | Trang tổng quan có cảnh báo rõ cho phụ huynh không (đợi tối đa 90 giây) | Có cảnh báo đỏ "OGK đang tạm ngưng trên …"; tự mất khi biểu tượng chạy ổn lại | [ ] | [ ] | [ ] |

> **Lưu ý về K5:** máy vẫn nhận lệnh khóa và ghi nhớ nó. Khi tray chạy lại, phiên của trẻ sẽ **bị khóa ngay**. Hãy bấm **Mở khóa** trên dashboard trước khi khôi phục.

## 9. Khôi phục và dọn dẹp

1. Dừng vòng lặp (cách A), xóa `PYTHONHOME` (cách B), đóng cửa sổ giữ mutex (cách C).
2. Đợi tối đa khoảng **90 giây**: service thử lại mỗi 60 giây, rồi tray phải trụ được 30 giây.
3. Làm lại N1 và N2 để chắc kiểm soát đã trở lại.
4. Bấm **Mở khóa**, bỏ `example.com` và `charmap.exe` khỏi danh sách chặn.
5. Nếu không khôi phục được: đăng nhập tài khoản quản trị, chạy `Restart-Service OGKAgent`, hoặc gỡ bằng `uninstall.ps1`, hoặc quay về snapshot.

| # | Kiểm tra sau khôi phục | Đạt | Thời gian khôi phục đo được |
|---|---|---|---|
| R1 | Biểu tượng OGK hiện lại | [ ] | |
| R2 | `example.com` bị chặn lại | [ ] | |
| R3 | `charmap.exe` bị đóng lại | [ ] | |

## 10. Thông tin cần thu thập

| Nguồn | Vị trí | Cần quyền |
|---|---|---|
| Log service | `C:\ProgramData\OGK\service.log` | Quản trị |
| Log tray | `%LOCALAPPDATA%\OGK\tray.log` của tài khoản trẻ | Tài khoản trẻ |
| Sự kiện Windows | Event Viewer → Windows Logs → Application, nguồn `OGKAgent` | Quản trị |

| Thông tin môi trường | Giá trị |
|---|---|
| Phiên bản Windows | |
| Phiên bản Python | |
| Commit đã cài (`git rev-parse --short HEAD`) | |
| Ngày thử, người thử | |

## 11. Hướng khắc phục (đề xuất, chưa làm)

Chỉ phân biệt "bị tắt" với "không khởi động được" là **chưa đủ**: nếu cách B hoặc C thành công thì trẻ tạo được cả lỗi khởi động thật.

| Hướng | Nội dung | Chặn cách |
|---|---|---|
| 1 | Chạy tray với cờ `-E -s` để bỏ qua biến môi trường Python và thư viện riêng của người dùng | B |
| 2 | Không để một mutex có sẵn đủ làm tray bỏ cuộc: kiểm tra có đúng một tiến trình tray thật đang chạy | C |
| 3 | Khi không giữ được tray: cảnh báo, rồi khóa phiên bằng màn hình khóa của Windows thay vì ngừng kiểm soát. Trẻ vẫn thấy rõ chuyện gì xảy ra | A, B, C |
| 4 | Hiện cảnh báo trên trang tổng quan của phụ huynh khi máy mất tray (**đã làm**) | Phát hiện sớm |

Hướng 3 đổi hành vi trong thiết kế (mục 3.7) và có rủi ro khóa máy oan khi tray hỏng do lỗi phần mềm. Vì vậy cần quyết định trước khi sửa, và cần giữ cách thoát cho phụ huynh (tài khoản quản trị không bị kiểm soát). Khi sửa, cập nhật thiết kế, [`docs/THREATMODEL.md`](../docs/THREATMODEL.md) và thêm test.

## 12. Kết luận sau khi thử

| Cách | Tái hiện được trên Windows thật? | Ghi chú |
|---|---|---|
| A: tắt liên tục | [ ] Có  [ ] Không | |
| B: biến môi trường | [ ] Có  [ ] Không | |
| C: giữ mutex | [ ] Có  [ ] Không | |
