# TopVolatileNotificationBot

Bot báo cáo Top 5 ứng viên Binance Spot có biên độ ngắn hạn cao, thanh khoản phù hợp và spread đạt yêu cầu. Ứng dụng chỉ cung cấp báo cáo Telegram, không đặt lệnh giao dịch.

## Trạng thái

Ứng dụng đã nối catalog Binance, WebSocket kline một giây, window/metrics, lựa chọn
Top 5, Telegram và scheduler năm phút trong một graceful runtime. Các counters pilot
chỉ tồn tại trong RAM; bot không ghi lịch sử thị trường hoặc log nghiệp vụ bền vững.

## Yêu cầu

- Python 3.12 trở lên.
- Không cần Binance API key cho market data công khai.
- Telegram bot token và chat ID được cung cấp qua `.env`; không commit `.env`.

## Cài đặt phát triển

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
```

Điền `TELEGRAM_BOT_TOKEN` và `TELEGRAM_CHAT_ID` trong `.env` trước khi chạy.

## Kiểm tra

```powershell
python -m pytest tests/unit -q
ruff check app tests
ruff format --check app tests
mypy app
```

## Chạy ứng dụng

```powershell
python -m app.main
```

Lệnh trên chạy bot liên tục và dùng cấu hình thật trong .env. Bộ test không gọi
entrypoint live và thay toàn bộ Binance/Telegram bằng fake.

## Vận hành bằng Docker Compose

Tạo `.env` từ file mẫu và điền Telegram token/chat ID. Không đưa `.env` vào image
hoặc Git.

```powershell
Copy-Item .env.example .env
docker compose build
docker compose up -d
docker compose ps
docker compose down
```

Image cài dependency runtime từ `requirements.lock`; khi nâng dependency cần cập
nhật lock file và chạy lại toàn bộ quality gate trước khi build.

Container chạy bằng UID/GID `10001`, filesystem chỉ đọc, chỉ cho phép ghi tạm ở
`/tmp`, bỏ toàn bộ Linux capabilities và không mount volume dữ liệu. Chính sách
`restart: unless-stopped` cho phép Docker khởi động lại tiến trình khi runtime hoàn
chỉnh thoát vì lỗi fatal. Không expose cổng vì bot chỉ tạo kết nối outbound.

### Phục hồi và tắt an toàn

- Reconnect dùng exponential backoff có full jitter, giới hạn bởi
  `RECONNECT_MAX_SECONDS`.
- Sau `STABLE_CONNECTION_RESET_SECONDS` ổn định, attempt được reset.
- Cảnh báo quản trị cùng loại bị chặn lặp trong
  `ADMIN_ALERT_COOLDOWN_SECONDS`.
- Runtime dùng một stop event chung; SIGINT/SIGTERM yêu cầu các task được cancel và
  await trước khi đóng session HTTP/WebSocket.
- Health counters/timestamp chỉ nằm trong RAM và mất khi container restart; bot
  không ghi lịch sử thị trường hoặc file log.

Kiểm tra trạng thái bằng `docker compose ps`. Khi cấu hình bắt buộc bị thiếu, ứng
dụng fail fast với mã thoát khác `0`; nội dung secret không xuất hiện trong lỗi.

## Tài liệu

- `docs/Tai lieu nghiep vu Bot Top 5 Ung Vien Binance Spot.md`
- `docs/Tai lieu trien khai chi tiet Bot Top 5 Ung Vien Binance Spot.md`
- `docs/Ke hoach cac dot trien khai Bot Top 5 Ung Vien Binance Spot.md`
- `docs/Pilot and Soak Runbook.md`
