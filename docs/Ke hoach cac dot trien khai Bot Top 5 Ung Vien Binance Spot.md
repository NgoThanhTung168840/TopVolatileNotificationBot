---
title: Kế hoạch các đợt triển khai Bot Top 5 Ứng Viên Binance Spot
version: "1.0"
date: 2026-12-02
status: Kế hoạch thực hiện
business_requirement: Tai lieu nghiep vu Bot Top 5 Ung Vien Binance Spot.md
technical_design: Tai lieu trien khai chi tiet Bot Top 5 Ung Vien Binance Spot.md
---

# Kế hoạch các đợt triển khai Bot Top 5 Ứng Viên Binance Spot

## 1 Mục tiêu kế hoạch

Chia quá trình xây dựng thành các đợt nhỏ có thể kiểm thử và nghiệm thu độc lập. Một đợt chỉ được coi là hoàn thành khi toàn bộ kiểm thử bắt buộc đạt, không còn lỗi mức nghiêm trọng và sản phẩm bàn giao có thể được sử dụng làm nền tảng ổn định cho đợt kế tiếp.

Kế hoạch gồm tám đợt:

| Đợt | Nội dung | Kết quả chính |
|---:|:---|:---|
| 0 | Khởi tạo dự án và quality gate | Project chạy được, lint và test framework hoạt động. |
| 1 | Cấu hình và Binance REST | Tạo đúng danh sách Spot USDT hợp lệ. |
| 2 | WebSocket và bucket một giây | Nhận, parse và lưu giới hạn kline 1s trong RAM. |
| 3 | Cửa sổ và metrics | Tính chính xác toàn bộ chỉ số 1 phút và 5 phút. |
| 4 | Sàng lọc spread và Top 5 | Chọn đúng Top 5 theo quy tắc nghiệp vụ. |
| 5 | Scheduler và Telegram | Gửi đúng một báo cáo mỗi năm phút. |
| 6 | Khả năng phục hồi và Docker | Chạy 24/7, reconnect và tự khởi động lại. |
| 7 | Chạy thử dài hạn và hiệu chỉnh | Xác nhận độ ổn định, tài nguyên và ngưỡng cấu hình. |

## 2 Nguyên tắc thực hiện

### 2.1 Điều kiện bắt đầu một đợt

- Đợt liền trước đã qua quality gate.
- Không còn lỗi blocker hoặc critical chưa xử lý.
- Các interface được đợt sau phụ thuộc đã được kiểm thử.
- Tài liệu và `.env.example` phản ánh đúng hành vi hiện tại.

### 2.2 Điều kiện hoàn thành chung

- Unit test mới đạt 100%.
- Integration test thuộc phạm vi đợt đạt 100%.
- Toàn bộ regression test của các đợt trước vẫn đạt.
- `ruff check` và `ruff format --check` đạt.
- `mypy` đạt với các package ứng dụng, trừ ngoại lệ được ghi rõ.
- Không có secret hoặc file `.env` bị commit.
- Không tạo file lịch sử giá hoặc log nghiệp vụ.

### 2.3 Phân loại kiểm thử

| Loại | Mục đích |
|:---|:---|
| Unit test | Kiểm tra hàm hoặc class độc lập bằng dữ liệu xác định. |
| Component test | Kiểm tra một module với dependency giả lập. |
| Integration test | Kiểm tra nhiều module giao tiếp với nhau hoặc với mock server. |
| Contract test | Xác nhận parser phù hợp payload Binance và Telegram đã lưu làm fixture. |
| Resilience test | Kiểm tra timeout, disconnect, 429, queue đầy và retry. |
| Soak test | Kiểm tra rò rỉ bộ nhớ và độ ổn định trong thời gian dài. |

Không dùng API Binance thật trong unit test. Test gọi dịch vụ thật phải được đánh dấu `live` và không chạy mặc định trong CI.

## 3 Đợt 0 Khởi tạo dự án và quality gate

### 3.1 Mục tiêu

Tạo bộ khung có thể chạy, test và đóng gói nhất quán trước khi viết logic nghiệp vụ.

### 3.2 Phạm vi

- Tạo cấu trúc `app/` và `tests/`.
- Khởi tạo `pyproject.toml`.
- Cấu hình `pytest`, `pytest-asyncio`, `ruff` và `mypy`.
- Tạo `app.main` tối thiểu có thể khởi động và dừng sạch.
- Tạo `.gitignore` và `.env.example` không chứa secret.
- Thiết lập exception hierarchy cơ bản.

### 3.3 Sản phẩm bàn giao

```text
app/__init__.py
app/main.py
app/config.py
app/exceptions.py
tests/unit/
tests/integration/
pyproject.toml
.env.example
.gitignore
README.md
```

### 3.4 Kiểm thử bắt buộc

| Mã | Kiểm thử | Kết quả mong đợi |
|:---|:---|:---|
| D0 UT 01 | Import toàn bộ package | Không có lỗi import hoặc side effect mạng. |
| D0 UT 02 | Gọi `main` với cấu hình test | Ứng dụng khởi tạo và thoát sạch. |
| D0 UT 03 | Cấu hình thiếu biến bắt buộc | Trả lỗi cấu hình rõ ràng, không lộ secret. |
| D0 SEC 01 | Quét repository tìm token mẫu thật | Không phát hiện secret. |
| D0 QA 01 | Chạy lint và format check | Không có lỗi. |
| D0 QA 02 | Chạy type check | Không có lỗi chưa được giải thích. |

### 3.5 Lệnh nghiệm thu

```powershell
python -m pytest tests/unit -q
ruff check .
ruff format --check .
mypy app
```

### 3.6 Quality gate

- Tất cả kiểm thử D0 đạt.
- Chạy `python -m app.main` không gọi Binance hoặc Telegram ngoài ý muốn.
- Repository không có secret.

### 3.7 Ngoài phạm vi

- Chưa gọi Binance.
- Chưa có WebSocket.
- Chưa tính Swing.

## 4 Đợt 1 Cấu hình và Binance REST

### 4.1 Mục tiêu

Tạo danh sách symbol Binance Spot USDT hợp lệ bằng REST API và cấu hình nghiệp vụ.

### 4.2 Phạm vi

- Hoàn thiện `Config` bằng `pydantic-settings`.
- Xây `BinanceRestClient` với timeout và error mapping.
- Gọi `ping`, `time`, `exchangeInfo` và `ticker/24hr`.
- Xây `SymbolCatalog`.
- Lọc theo `TRADING`, `USDT`, quyền Spot, blacklist và volume 24 giờ.
- Lập lịch refresh catalog nhưng chưa thay đổi WebSocket.

### 4.3 Sản phẩm bàn giao

```text
app/binance/rest_client.py
app/binance/symbol_catalog.py
app/models.py
tests/fixtures/exchange_info.json
tests/fixtures/ticker_24hr.json
```

### 4.4 Unit test bắt buộc

| Mã | Kiểm thử | Kết quả mong đợi |
|:---|:---|:---|
| D1 UT 01 | Symbol `TRADING`, quote `USDT`, Spot được phép | Symbol được giữ lại. |
| D1 UT 02 | Symbol `HALT` hoặc `BREAK` | Symbol bị loại. |
| D1 UT 03 | Quote asset không phải USDT | Symbol bị loại. |
| D1 UT 04 | Symbol hoặc base asset trong blacklist | Symbol bị loại. |
| D1 UT 05 | Volume bằng đúng ngưỡng | Symbol được giữ lại. |
| D1 UT 06 | Volume thấp hơn ngưỡng | Symbol bị loại. |
| D1 UT 07 | Giá trị số không hợp lệ trong ticker | Payload bị từ chối, không làm hỏng catalog cũ. |
| D1 UT 08 | Ghép exchangeInfo và ticker thiếu symbol | Symbol thiếu dữ liệu bị loại hoặc đánh dấu theo quy tắc. |

### 4.5 Integration và resilience test

| Mã | Kiểm thử | Kết quả mong đợi |
|:---|:---|:---|
| D1 IT 01 | Mock server trả payload hợp lệ | Catalog đúng theo fixture. |
| D1 IT 02 | REST timeout | Retry có giới hạn và trả lỗi phân loại đúng. |
| D1 IT 03 | HTTP 429 kèm `Retry-After` | Client chờ đúng thời gian, không retry dồn dập. |
| D1 IT 04 | HTTP 418 | Client ngừng gọi và phát trạng thái ban. |
| D1 IT 05 | HTTP 500 rồi 200 | Client retry và phục hồi. |
| D1 IT 06 | Refresh thất bại | Catalog đang dùng vẫn được giữ nguyên. |

### 4.6 Live smoke test tùy chọn

```powershell
python -m pytest -m live tests/integration/test_binance_rest_live.py -q
```

Chỉ kiểm tra endpoint công khai, không cần Binance API key.

### 4.7 Quality gate

- Parser contract khớp fixture Binance.
- Catalog kết quả chỉ chứa Spot USDT hợp lệ.
- Không vượt rate limit trong test.
- Không làm mất catalog đang hoạt động khi refresh lỗi.

### 4.8 Ngoài phạm vi

- Chưa subscribe WebSocket.
- Chưa lấy spread.
- Chưa gửi Telegram.

## 5 Đợt 2 WebSocket và bucket một giây

### 5.1 Mục tiêu

Nhận `kline_1s`, chỉ lưu bucket đã đóng và duy trì bộ nhớ giới hạn cho từng symbol.

### 5.2 Phạm vi

- Xây combined WebSocket client.
- Subscribe `<symbol>@kline_1s`.
- Parse wrapper combined stream và payload kline.
- Chỉ sử dụng `k.x == true` cho dữ liệu chính thức.
- Xử lý duplicate, out-of-order và late event.
- Dùng `deque` giới hạn 310–320 bucket.
- Queue có giới hạn giữa reader và processor.

### 5.3 Sản phẩm bàn giao

```text
app/binance/ws_client.py
app/binance/parser.py
app/market/bucket_store.py
tests/fixtures/kline_1s_closed.json
tests/fixtures/kline_1s_open.json
tests/fixtures/combined_kline.json
```

### 5.4 Unit và contract test

| Mã | Kiểm thử | Kết quả mong đợi |
|:---|:---|:---|
| D2 UT 01 | Parse raw kline đóng | Tạo đúng `SecondBucket`. |
| D2 UT 02 | Parse combined stream | Bóc đúng trường `data`. |
| D2 UT 03 | Kline chưa đóng | Không đưa vào ring buffer chính thức. |
| D2 UT 04 | High thấp hơn Low hoặc giá không dương | Event bị loại. |
| D2 UT 05 | Hai event cùng symbol và open time | Chỉ có một bucket. |
| D2 UT 06 | Event cũ đến sau | Bucket được upsert nếu còn trong retention. |
| D2 UT 07 | Thêm hơn `maxlen` bucket | Bucket cũ nhất bị loại, RAM không tăng vô hạn. |
| D2 UT 08 | Symbol không nằm trong catalog | Event bị bỏ an toàn. |
| D2 CT 01 | Payload fixture Binance hiện hành | Parser đọc đủ `t,T,s,o,h,l,c,q,n,x`. |

### 5.5 Integration và tải cục bộ

| Mã | Kiểm thử | Kết quả mong đợi |
|:---|:---|:---|
| D2 IT 01 | Mock WebSocket phát nhiều symbol | Store nhận đúng từng symbol. |
| D2 IT 02 | Mock WebSocket ngắt giữa chừng | Client phát sự kiện disconnect và thử kết nối lại. |
| D2 IT 03 | Subscription được chia nhiều connection | Không symbol nào bị thiếu hoặc trùng subscription. |
| D2 LOAD 01 | 300 symbol × 1 event/giây trong 30 phút mô phỏng | Không rò rỉ RAM; queue không tăng liên tục. |
| D2 LOAD 02 | Burst gấp 5 lần bình thường | Hệ thống không deadlock; trạng thái suy giảm được ghi nhận. |
| D2 RES 01 | Queue đầy | Không âm thầm báo dữ liệu đáng tin cậy; health state chuyển degraded. |

### 5.6 Quality gate

- Không lưu raw payload sau khi parse.
- Mỗi symbol không vượt giới hạn bucket.
- Duplicate không làm sai coverage.
- Test tải cục bộ không có xu hướng tăng RAM liên tục.

### 5.7 Ngoài phạm vi

- Chưa tính Swing.
- Chưa chọn Top 5.
- Chưa gửi Telegram.

## 6 Đợt 3 Cửa sổ và metrics

### 6.1 Mục tiêu

Tính chính xác và có tính xác định toàn bộ chỉ số một phút và năm phút từ bucket đã đóng.

### 6.2 Phạm vi

- Snapshot cửa sổ `[window_start, window_end)`.
- Swing 1 phút và 5 phút.
- Return 5 phút.
- Range position.
- Quote volume và trade count 5 phút.
- Coverage ratio.
- Grace period sau mốc chốt.

### 6.3 Sản phẩm bàn giao

```text
app/market/metrics.py
app/market/windowing.py
tests/unit/test_metrics.py
tests/unit/test_windowing.py
```

### 6.4 Unit test bắt buộc

| Mã | Kiểm thử | Kết quả mong đợi |
|:---|:---|:---|
| D3 UT 01 | High 110, Low 100 | Swing bằng 10%. |
| D3 UT 02 | Giá tăng rồi quay lại gần open | Swing vẫn dùng High và Low, không bị thay bằng Return. |
| D3 UT 03 | Bucket đúng `window_start` | Được bao gồm. |
| D3 UT 04 | Bucket đúng `window_end` | Không được bao gồm. |
| D3 UT 05 | 300 bucket duy nhất | Coverage bằng 100%. |
| D3 UT 06 | 240 bucket duy nhất | Coverage bằng 80%. |
| D3 UT 07 | 239 bucket | Không đạt ngưỡng 80%. |
| D3 UT 08 | High bằng Low | Range position là `None`. |
| D3 UT 09 | Open hoặc Low bằng 0 | Metrics không hợp lệ, không chia cho 0. |
| D3 UT 10 | 60 bucket cuối | Swing 1 phút chỉ dùng đúng 60 giây cuối. |
| D3 UT 11 | Quote volume và trade count | Tổng đúng toàn cửa sổ. |
| D3 UT 12 | Dữ liệu đến muộn trước snapshot | Được tính. |
| D3 UT 13 | Dữ liệu đến sau snapshot | Không thay đổi report đã chốt. |
| D3 UT 14 | Dùng `Decimal` | Không xuất hiện sai số float làm đổi thứ hạng. |

### 6.5 Property test nên có

- `Swing >= 0` với dữ liệu hợp lệ.
- Thêm một giá cao hơn không thể làm Swing giảm.
- Thêm một giá thấp hơn không thể làm Swing giảm.
- Coverage luôn nằm trong `[0, 1]`.
- Range position hợp lệ nằm trong `[0, 100]` khi close nằm trong range.

### 6.6 Quality gate

- Toàn bộ công thức khớp ví dụ nghiệp vụ.
- Cửa sổ không bị off-by-one.
- Kết quả lặp lại giống nhau với cùng input.
- Không dùng timestamp nhận tại máy thay cho thời gian bucket Binance để phân cửa sổ.

## 7 Đợt 4 Sàng lọc spread và Top 5

### 7.1 Mục tiêu

Chọn Top 20 sơ bộ, lấy spread bằng REST và tạo Top 5 cuối theo đúng thứ tự tie-break.

### 7.2 Phạm vi

- Bộ lọc coverage, volume 24 giờ, volume 5 phút và trade count.
- Top 20 sơ bộ theo Swing.
- `GET /api/v3/ticker/bookTicker` cho danh sách sơ bộ.
- Tính spread.
- Loại spread vượt ngưỡng hoặc quote không hợp lệ.
- Xếp hạng cuối và trạng thái ứng viên.

### 7.3 Sản phẩm bàn giao

```text
app/market/selector.py
app/market/candidate_history.py
tests/fixtures/book_ticker.json
```

### 7.4 Unit test bắt buộc

| Mã | Kiểm thử | Kết quả mong đợi |
|:---|:---|:---|
| D4 UT 01 | Swing cao nhưng coverage thiếu | Symbol bị loại. |
| D4 UT 02 | Volume 24 giờ dưới ngưỡng | Symbol bị loại. |
| D4 UT 03 | Trade count dưới ngưỡng đang bật | Symbol bị loại. |
| D4 UT 04 | Ask bằng Bid | Spread bằng 0. |
| D4 UT 05 | Ask nhỏ hơn Bid | Quote bị loại. |
| D4 UT 06 | Bid hoặc Ask bằng 0 | Quote bị loại. |
| D4 UT 07 | Spread bằng đúng ngưỡng | Symbol được giữ lại. |
| D4 UT 08 | Spread lớn hơn ngưỡng | Symbol bị loại. |
| D4 UT 09 | Tie Swing | Ưu tiên volume 5 phút lớn hơn. |
| D4 UT 10 | Tie Swing và volume | Ưu tiên spread thấp hơn. |
| D4 UT 11 | Tie tiếp tục | Ưu tiên trade count, coverage rồi symbol. |
| D4 UT 12 | Ít hơn năm symbol hợp lệ | Trả danh sách thực tế, không thêm dữ liệu giả. |
| D4 UT 13 | Status report đầu tiên | Tất cả ứng viên là `NEW`. |
| D4 UT 14 | Thay đổi thứ hạng | `RISING`, `FALLING`, `CONTINUING` chính xác. |

### 7.5 Integration và contract test

| Mã | Kiểm thử | Kết quả mong đợi |
|:---|:---|:---|
| D4 IT 01 | Mock `bookTicker` trả đủ Top 20 | Chọn Top 5 đúng. |
| D4 IT 02 | `bookTicker` thiếu một symbol | Symbol đó bị loại, pipeline vẫn chạy. |
| D4 IT 03 | REST timeout khi lấy spread | Không gửi Top 5 thiếu xác minh; chuyển trạng thái lỗi theo thiết kế. |
| D4 CT 01 | Fixture payload hiện hành | Parser lấy đúng bid và ask. |

### 7.6 Quality gate

- Top 5 hoàn toàn xác định với cùng input.
- Không dùng số đã làm tròn để xếp hạng.
- Không chọn symbol thiếu spread.
- Candidate history chỉ tồn tại trong RAM.

## 8 Đợt 5 Scheduler và Telegram

### 8.1 Mục tiêu

Tạo đúng một snapshot và gửi đúng một báo cáo Telegram cho mỗi cửa sổ năm phút.

### 8.2 Phạm vi

- Scheduler căn mốc epoch 300 giây.
- Grace period.
- Formatter Top 5.
- Telegram `getMe` và `sendMessage`.
- Retry có giới hạn.
- Idempotency theo `window_end_ms`.
- Giới hạn 4096 ký tự và HTML escape.

### 8.3 Sản phẩm bàn giao

```text
app/scheduling/report_scheduler.py
app/notification/formatter.py
app/notification/telegram.py
```

### 8.4 Unit test bắt buộc

| Mã | Kiểm thử | Kết quả mong đợi |
|:---|:---|:---|
| D5 UT 01 | Thời gian 10:03:17 | Mốc kế tiếp là 10:05:00 cộng grace. |
| D5 UT 02 | Thời gian đúng biên 10:05:00 | Không tạo hai report cho cùng cửa sổ. |
| D5 UT 03 | Restart scheduler trong cùng cửa sổ | Không gửi trùng khi state idempotency còn tồn tại trong process; giới hạn này được ghi rõ. |
| D5 UT 04 | Symbol chứa ký tự cần escape | HTML hợp lệ. |
| D5 UT 05 | Top 5 đầy đủ | Nội dung chứa đủ trường bắt buộc. |
| D5 UT 06 | Ít hơn năm ứng viên | Nội dung nêu rõ số ứng viên thực tế. |
| D5 UT 07 | Nội dung vượt 4096 ký tự | Formatter rút gọn theo thứ tự ưu tiên. |
| D5 UT 08 | Volume lớn | Format K, M, B đúng. |
| D5 UT 09 | Giá rất nhỏ | Không hiển thị thành 0 do làm tròn. |

### 8.5 Integration và resilience test

| Mã | Kiểm thử | Kết quả mong đợi |
|:---|:---|:---|
| D5 IT 01 | Telegram mock trả thành công | Đánh dấu cửa sổ đã gửi. |
| D5 IT 02 | Timeout rồi thành công | Retry đúng lịch, chỉ có một message thành công. |
| D5 IT 03 | HTTP 429 Telegram | Tôn trọng retry delay nếu có. |
| D5 IT 04 | Ba lần thất bại | Dừng retry và cập nhật health state. |
| D5 IT 05 | Hai trigger đồng thời | Chỉ một trigger được quyền gửi. |
| D5 CT 01 | Response `sendMessage` fixture | Parser xác nhận `ok=true` và message ID. |

### 8.6 Quality gate

- Một cửa sổ tạo tối đa một lần gửi thành công.
- Tin nhắn không vượt 4096 ký tự.
- Không lộ token trong lỗi.
- Telegram lỗi không làm hỏng market stream.

## 9 Đợt 6 Khả năng phục hồi và Docker

### 9.1 Mục tiêu

Đảm bảo tiến trình có thể vận hành dài hạn, tự phục hồi lỗi tạm thời và được Docker khởi động lại khi lỗi fatal.

### 9.2 Phạm vi

- Exponential backoff có full jitter.
- Xử lý ping/pong và disconnect.
- Chủ động reconnect trước 24 giờ hoặc chấp nhận reconnect với coverage gate.
- Health state trong RAM.
- Admin alert có cooldown.
- Graceful shutdown.
- Dockerfile, Compose, user không root, read-only filesystem và `tmpfs`.

### 9.3 Sản phẩm bàn giao

```text
app/health.py
Dockerfile
compose.yaml
README vận hành
```

### 9.4 Resilience test bắt buộc

| Mã | Kiểm thử | Kết quả mong đợi |
|:---|:---|:---|
| D6 RES 01 | WebSocket disconnect liên tục | Backoff tăng và có jitter, không reconnect loop nóng. |
| D6 RES 02 | Kết nối ổn định lại | Attempt counter được reset sau ngưỡng ổn định. |
| D6 RES 03 | Mất dữ liệu hơn coverage cho phép | Không gửi report không đáng tin cậy. |
| D6 RES 04 | Catalog refresh thất bại | Stream hiện tại tiếp tục hoạt động. |
| D6 RES 05 | Telegram và Binance lỗi đồng thời | Process không deadlock; lỗi fatal có mã thoát khác 0. |
| D6 RES 06 | SIGTERM | Task dừng sạch, session HTTP và WebSocket được đóng. |
| D6 RES 07 | Admin alert lặp lại | Cooldown ngăn spam. |
| D6 RES 08 | Clock lệch vượt ngưỡng | Health state cảnh báo và report áp dụng quy tắc thời gian đã thiết kế. |

### 9.5 Container test

| Mã | Kiểm thử | Kết quả mong đợi |
|:---|:---|:---|
| D6 CTN 01 | Build image sạch | Build thành công từ lock file. |
| D6 CTN 02 | Chạy với filesystem read-only | Ứng dụng hoạt động, không cần ghi file. |
| D6 CTN 03 | Kiểm tra user trong container | Không chạy bằng root. |
| D6 CTN 04 | Kill process chính | Compose khởi động lại theo policy. |
| D6 CTN 05 | Không mount volume dữ liệu | Không có lịch sử thị trường trên host. |
| D6 CTN 06 | Thiếu Telegram token | Container fail fast thay vì chạy lỗi âm thầm. |

### 9.6 Quality gate

- Container chạy tối thiểu hai giờ trong môi trường thử nghiệm.
- Thử disconnect có kiểm soát và phục hồi thành công.
- Không ghi file ngoài `tmpfs`.
- Không chạy root và không expose cổng không cần thiết.

## 10 Đợt 7 Chạy thử dài hạn và hiệu chỉnh

### 10.1 Mục tiêu

Chứng minh hệ thống ổn định trong điều kiện gần sản xuất và thu thập đủ quan sát để chốt các ngưỡng cấu hình.

### 10.2 Phạm vi

- Chạy shadow mode trên dữ liệu Binance thật.
- Gửi báo cáo vào Telegram test chat.
- Không tích hợp bot giao dịch.
- Theo dõi thủ công tài nguyên và chất lượng report.
- Hiệu chỉnh volume, trade count, spread và số ứng viên sơ bộ.

### 10.3 Kịch bản chạy thử

| Giai đoạn | Thời lượng tối thiểu | Mục tiêu |
|:---|---:|:---|
| Smoke live | 30 phút | Xác nhận kết nối, dữ liệu và một số report đầu tiên. |
| Stability | 6 giờ | Quan sát refresh catalog và nhiều chu kỳ thị trường. |
| Soak | 24 giờ | Bắt lỗi reconnect theo thời gian, RAM và duplicate. |
| Extended soak | 48–72 giờ nếu có thể | Xác nhận ổn định trước khi chạy chính thức. |

### 10.4 Tiêu chí đo

```text
Tỷ lệ report gửi thành công
Độ trễ report so với mốc chốt
Số reconnect
Số cửa sổ thiếu coverage
Queue high-water mark
RAM đầu kỳ và cuối kỳ
CPU trung bình và đỉnh
Số symbol được theo dõi
Số symbol qua từng bộ lọc
Số lần Telegram retry
```

Các chỉ số vận hành chỉ giữ trong RAM hoặc được quan sát trực tiếp; không bật lưu log nghiệp vụ dài hạn.

### 10.5 Kiểm thử nghiệm thu

| Mã | Kiểm thử | Ngưỡng đạt đề xuất |
|:---|:---|:---|
| D7 SOAK 01 | Chạy liên tục 24 giờ | Không crash không giải thích được. |
| D7 SOAK 02 | RAM | Không có xu hướng tăng liên tục qua các giờ. |
| D7 SOAK 03 | Report định kỳ | Ít nhất 99% cửa sổ hợp lệ được gửi, trừ sự cố Binance hoặc mạng được xác nhận. |
| D7 SOAK 04 | Độ trễ report | Bình thường không quá 5 giây sau mốc chốt. |
| D7 SOAK 05 | Duplicate report | Bằng 0. |
| D7 SOAK 06 | Report thiếu coverage | Không được gửi như report bình thường. |
| D7 SOAK 07 | Reconnect | Phục hồi mà không cần thao tác thủ công. |
| D7 REVIEW 01 | Kiểm tra thủ công Top 5 mẫu | Công thức và thứ hạng khớp dữ liệu đầu vào đã chụp trong phiên test. |

### 10.6 Chốt ngưỡng

Sau shadow run, xác nhận:

- `MIN_5M_QUOTE_VOLUME`.
- `MIN_5M_TRADE_COUNT`.
- `MAX_SPREAD_PERCENT`.
- `MIN_DATA_COVERAGE_RATIO`.
- `PRELIMINARY_TOP_N`.
- Danh sách base asset và symbol loại trừ.

Mỗi thay đổi ngưỡng phải chạy lại regression test D4 và ít nhất sáu giờ shadow test.

### 10.7 Quality gate cuối

- Toàn bộ D0–D7 đạt.
- Soak test đạt ngưỡng.
- Các giá trị cấu hình sản xuất được xác nhận.
- README vận hành có hướng dẫn khởi động, dừng, cập nhật và rollback.
- Telegram production chat được kiểm tra bằng một test message có kiểm soát.

## 11 Ma trận regression theo đợt

| Khi hoàn thành | Test phải chạy lại |
|:---|:---|
| Đợt 0 | D0 |
| Đợt 1 | D0 + D1 |
| Đợt 2 | D0 + D1 + D2 |
| Đợt 3 | D0 đến D3 |
| Đợt 4 | D0 đến D4 |
| Đợt 5 | D0 đến D5 |
| Đợt 6 | Toàn bộ unit, integration, resilience và container test |
| Đợt 7 | Toàn bộ automated test + live smoke + soak test |

## 12 Cấu trúc thư mục test mục tiêu

```text
tests/
├── unit/
│   ├── test_config.py
│   ├── test_symbol_catalog.py
│   ├── test_parser.py
│   ├── test_bucket_store.py
│   ├── test_windowing.py
│   ├── test_metrics.py
│   ├── test_selector.py
│   ├── test_candidate_history.py
│   ├── test_formatter.py
│   └── test_scheduler.py
├── integration/
│   ├── test_binance_rest.py
│   ├── test_binance_websocket.py
│   ├── test_pipeline.py
│   ├── test_telegram.py
│   └── test_recovery.py
├── resilience/
│   ├── test_rate_limit.py
│   ├── test_disconnect.py
│   ├── test_queue_pressure.py
│   └── test_shutdown.py
├── load/
│   └── test_market_event_load.py
└── fixtures/
    ├── exchange_info.json
    ├── ticker_24hr.json
    ├── book_ticker.json
    ├── kline_1s_closed.json
    └── telegram_send_message.json
```

## 13 Pipeline kiểm tra đề xuất

### Pull request hoặc thay đổi cục bộ

```powershell
ruff check .
ruff format --check .
mypy app
python -m pytest tests/unit -q
python -m pytest tests/integration -q
```

### Trước khi đóng Docker image

```powershell
python -m pytest tests/unit tests/integration tests/resilience -q
docker build -t top-volatile-notifier:test .
docker compose -f compose.yaml config
```

### Trước khi triển khai production

```text
Automated regression: PASS
Live REST/WebSocket smoke: PASS
Telegram test chat: PASS
Container test: PASS
24-hour soak: PASS
Configuration review: PASS
Secret review: PASS
```

## 14 Rollback theo đợt

- Mỗi đợt hoàn thành nên có một commit hoặc tag riêng.
- Không gộp refactor lớn với thay đổi nghiệp vụ trong cùng đợt.
- Khi quality gate thất bại, rollback về commit cuối của đợt trước.
- Cấu hình mới phải có giá trị mặc định tương thích hoặc fail fast rõ ràng.
- Không rollback bằng cách giữ hai process cùng gửi vào một Telegram chat vì có thể tạo báo cáo trùng.

Tên tag đề xuất:

```text
phase-0-bootstrap
phase-1-rest-catalog
phase-2-market-stream
phase-3-metrics
phase-4-ranking
phase-5-telegram
phase-6-runtime
phase-7-pilot
```

## 15 Definition of Done toàn dự án

Dự án hoàn thành khi:

1. Toàn bộ test D0–D7 đạt.
2. Có ít nhất 24 giờ soak test thành công.
3. Bot gửi đúng Top 5 mỗi năm phút và không gửi trùng.
4. Công thức Swing và các tie-break có unit test xác định.
5. Không gửi report khi coverage hoặc spread không đạt.
6. Reconnect không cần can thiệp thủ công.
7. Không lưu lịch sử thị trường, report hoặc log nghiệp vụ xuống ổ đĩa.
8. Container chạy không phải root và filesystem read-only.
9. Secret không nằm trong repository hoặc output lỗi.
10. Tài liệu nghiệp vụ, kỹ thuật, kiểm thử và vận hành thống nhất với mã nguồn.

