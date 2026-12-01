# Pilot và Soak Runbook

Tài liệu này mô tả cách nghiệm thu shadow-mode sau khi toàn bộ test giả lập đã đạt.
Pilot thật là thao tác vận hành có chủ đích: không chạy từ CI và không dùng Telegram
chat sản xuất.

## Điều kiện trước khi chạy

- Dùng một Telegram test group và bot token riêng.
- File .env chỉ tồn tại trên máy chạy, không commit hoặc chép vào artifact.
- Bot chỉ đọc market data công khai và gửi báo cáo; không có quyền đặt lệnh.
- Container không mount volume dữ liệu, filesystem read-only và /tmp là tmpfs.
- Chụp giá trị các ngưỡng trước phiên chạy để kết quả có thể đối chiếu.

## Quality gate offline bắt buộc

    python -m pytest -q
    python -m ruff check app tests
    python -m ruff format --check app tests
    python -m mypy app

Các test E2E offline dùng fake Binance và fake Telegram. Chúng không đọc .env, không
gọi mạng và không cần chờ năm phút hoặc 24 giờ.

## Các giai đoạn pilot thật

| Giai đoạn | Thời lượng | Điều kiện qua |
|:---|---:|:---|
| Smoke | 30 phút | Catalog có symbol, stream có bucket đóng, có report hợp lệ trong test group. |
| Stability | 6 giờ | Không crash; reconnect tự phục hồi; không duplicate; độ trễ thông thường ≤ 5 giây. |
| Soak | 24 giờ | Không có xu hướng tăng RAM liên tục; ≥ 99% cửa sổ hợp lệ gửi thành công. |
| Extended | 48–72 giờ | Khuyến nghị trước khi chuyển sang vận hành liên tục. |

Khởi động và dừng bằng Compose:

    docker compose up -d --build
    docker compose ps
    docker compose down

docker compose down phải cho tiến trình thời gian nhận SIGTERM và đóng các task.
Không dùng kill cưỡng bức trừ khi đang kiểm thử failure mode.

## Bảng quan sát

Chỉ quan sát trực tiếp hoặc ghi thủ công ngoài tiến trình bot. Bot giữ counters trong
RAM và không ghi log nghiệp vụ bền vững.

| Chỉ số | Cách đánh giá | Ngưỡng |
|:---|:---|:---|
| Report hợp lệ gửi thành công | report thành công / cửa sổ đủ coverage | ≥ 99% |
| Duplicate cùng window | đối chiếu timestamp cửa sổ Telegram | 0 |
| Độ trễ | thời điểm Telegram trừ window end + grace | bình thường ≤ 5 giây |
| Coverage thấp | kiểm tra cửa sổ thiếu dữ liệu | không gửi như report thường |
| Reconnect | ngắt mạng có kiểm soát rồi phục hồi | không thao tác thủ công |
| Queue overflow | health counter trong RAM | 0 trong tải bình thường |
| RAM | so sánh theo giờ sau warm-up | không tăng đơn điệu |
| Top 5 mẫu | tính lại Swing/spread/tie-break từ snapshot | khớp hoàn toàn |

PilotCounters gồm số attempt/success, cửa sổ thiếu dữ liệu, số input/ứng viên chọn
và độ trễ report gần nhất. Chúng mất khi restart theo chủ đích.

## Failure injection

1. Ngắt outbound WebSocket ngắn hạn: phải reconnect với backoff.
2. Chặn Telegram tạm thời: phải retry, không đánh dấu window thành công sớm.
3. Cho thiếu bucket: không gửi report bình thường; trigger lại cùng window không bị
   khóa bởi lần thất bại.
4. Gửi SIGTERM: health chuyển STOPPING, stream và consumer được cancel/await.

## Chốt nghiệm thu

Ghi rõ thời gian chạy, phiên bản commit, cấu hình ngưỡng, số report, sự cố đã xác nhận
và kết quả kiểm tra Top 5 mẫu. Chỉ thay đổi một nhóm ngưỡng sau mỗi pilot; mọi thay đổi
phải chạy lại regression D4 và tối thiểu sáu giờ stability.
