# TopVolatileNotificationBot

Bot báo cáo Top 5 ứng viên Binance Spot có biên độ ngắn hạn cao, thanh khoản phù hợp và spread đạt yêu cầu. Ứng dụng chỉ cung cấp báo cáo Telegram, không đặt lệnh giao dịch.

## Trạng thái

Đợt 0 đã dựng bộ khung dự án, cấu hình typed, quality tools và kiểm thử lifecycle. Các kết nối Binance và Telegram được bổ sung ở các đợt sau.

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

## Chạy bootstrap

```powershell
python -m app.main
```

Đợt 0 chỉ validate cấu hình và thoát sạch, không gọi mạng.

## Tài liệu

- `docs/Tai lieu nghiep vu Bot Top 5 Ung Vien Binance Spot.md`
- `docs/Tai lieu trien khai chi tiet Bot Top 5 Ung Vien Binance Spot.md`
- `docs/Ke hoach cac dot trien khai Bot Top 5 Ung Vien Binance Spot.md`
