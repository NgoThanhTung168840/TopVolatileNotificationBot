---
title: Tài liệu triển khai chi tiết Bot Top 5 Ứng Viên Binance Spot
version: "1.0"
date: 2026-12-02
status: Thiết kế kỹ thuật đề xuất
business_requirement: Tai lieu nghiep vu Bot Top 5 Ung Vien Binance Spot.md
---

# Tài liệu triển khai chi tiết Bot Top 5 Ứng Viên Binance Spot

*Phiên bản 1.0 | Ngày 02 tháng 12 năm 2026*

## 1 Mục tiêu triển khai

Xây dựng một tiến trình Python chạy liên tục 24/7, nhận dữ liệu Binance Spot công khai, duy trì dữ liệu một giây trong RAM, tính toán các chỉ số cho cửa sổ năm phút và gửi Top 5 ứng viên qua Telegram đúng mỗi năm phút.

Hệ thống không đặt lệnh, không truy cập tài khoản Binance, không tạo đầu ra JSON cho bot giao dịch và không lưu lịch sử thị trường hoặc log nghiệp vụ xuống ổ đĩa.

## 2 Quyết định kỹ thuật chính

| Hạng mục | Quyết định | Lý do |
|:---|:---|:---|
| Ngôn ngữ | Python 3.12 trở lên | Hỗ trợ tốt `asyncio`, kiểu dữ liệu rõ ràng và thư viện HTTP/WebSocket ổn định. |
| Mô hình xử lý | Một tiến trình bất đồng bộ | Khối lượng vài trăm sự kiện mỗi giây chưa cần nhiều process; tránh đồng bộ trạng thái phức tạp. |
| Thị trường | Binance Spot, quote asset `USDT`, trạng thái `TRADING` | Phù hợp tài liệu nghiệp vụ. |
| Dữ liệu chính | WebSocket `<symbol>@kline_1s` | Có sẵn OHLC một giây, quote volume và trade count; không cần lưu raw trade. |
| Spread | REST `GET /api/v3/ticker/bookTicker` cho tập ứng viên sơ bộ | Chỉ cần spread tại thời điểm lập báo cáo; giảm lưu lượng WebSocket liên tục. |
| Thanh khoản nền | REST `GET /api/v3/ticker/24hr` | Lọc theo quote volume 24 giờ trước khi subscribe stream. |
| Metadata | REST `GET /api/v3/exchangeInfo` | Lấy trạng thái, base asset, quote asset và quyền Spot. |
| Cửa sổ | 300 bucket một giây đóng gần nhất | Tính đúng Swing 5 phút, Swing 1 phút, volume và trade count. |
| Lưu trữ | RAM, ring buffer giới hạn | Không cần cơ sở dữ liệu và không tích lũy dữ liệu vô hạn. |
| Thông báo | Telegram Bot API `sendMessage` | Một báo cáo Top 5 mỗi năm phút. |
| Triển khai | Docker Compose trên VPS | Tự khởi động lại, cấu hình bằng biến môi trường, dễ vận hành 24/7. |

## 3 Tài nguyên API chính thức

### 3.1 Binance Spot REST API

Base URL ưu tiên:

```text
https://api.binance.com
```

Các endpoint công khai không yêu cầu API key:

| Mục đích | Endpoint | Trọng số đã xác minh | Cách dùng |
|:---|:---|---:|:---|
| Kiểm tra kết nối | `GET /api/v3/ping` | Theo tài liệu hiện hành | Gọi khi khởi động hoặc chẩn đoán kết nối. |
| Thời gian máy chủ | `GET /api/v3/time` | Theo tài liệu hiện hành | Đo độ lệch giữa máy chủ triển khai và Binance. |
| Danh sách symbol | `GET /api/v3/exchangeInfo` | 20 | Gọi lúc khởi động và làm mới định kỳ. |
| Thống kê 24 giờ | `GET /api/v3/ticker/24hr` | 80 khi không truyền symbol | Lấy `quoteVolume` để lọc thanh khoản toàn thị trường. |
| Bid ask tốt nhất | `GET /api/v3/ticker/bookTicker` | 4 khi truyền `symbols` hoặc bỏ trống | Lấy spread cho khoảng 20 ứng viên sơ bộ trước khi chọn Top 5. |
| Khôi phục nến tùy chọn | `GET /api/v3/klines` | Phải đọc từ tài liệu hiện hành khi triển khai | Chỉ dùng khi cần warm up hoặc kiểm thử, không polling hàng trăm symbol mỗi giây. |

Tài liệu:

- [Binance Spot REST API tổng quan](https://developers.binance.com/en/docs/products/spot/rest-api)
- [Exchange information](https://developers.binance.com/en/docs/catalog/core-trading-spot-trading/api/rest-api/general)
- [Spot market data endpoints](https://developers.binance.com/en/docs/catalog/core-trading-spot-trading/api/rest-api/market)

### 3.2 Binance Spot WebSocket

Base endpoint:

```text
wss://stream.binance.com:9443
```

Có thể dùng cổng 443 làm phương án dự phòng:

```text
wss://stream.binance.com:443
```

Stream chính cho mỗi symbol:

```text
<symbol-lowercase>@kline_1s
```

Ví dụ subscription:

```json
{
  "method": "SUBSCRIBE",
  "params": [
    "btcusdt@kline_1s",
    "ethusdt@kline_1s",
    "solusdt@kline_1s"
  ],
  "id": "startup-kline-subscription"
}
```

Các trường cần sử dụng trong payload `k`:

| Trường | Ý nghĩa | Cách dùng |
|:---|:---|:---|
| `t` | Thời gian mở bucket | Khóa duy nhất của bucket một giây. |
| `T` | Thời gian đóng bucket | Kiểm tra bucket thuộc cửa sổ nào. |
| `s` | Symbol | Ánh xạ vào state tương ứng. |
| `o` | Open | Tính Return. |
| `h` | High | Tính Swing. |
| `l` | Low | Tính Swing. |
| `c` | Close | Giá hiện tại và Return. |
| `q` | Quote asset volume | Tổng volume USDT một phút và năm phút. |
| `n` | Số giao dịch | Tổng trade count. |
| `x` | Bucket đã đóng | Chỉ đưa bucket đóng vào cửa sổ chính thức. |

Kline `1s` được cập nhật mỗi 1000 ms. Stream cho nhiều symbol được subscribe trên một kết nối combined. Tài liệu chính thức quy định tên symbol trong stream viết thường.

Giới hạn vận hành cần tuân thủ:

- Một kết nối dự kiến bị ngắt sau 24 giờ; chủ động thay kết nối trước mốc này.
- Server gửi ping định kỳ; client phải trả pong đúng payload.
- Một kết nối có thể nghe tối đa 1024 stream.
- Giới hạn message đi vào server bao gồm ping, pong và JSON control message; không gửi subscribe/unsubscribe dồn dập.
- Giới hạn số lần tạo kết nối áp dụng theo IP; reconnect phải có backoff và jitter.

Tài liệu:

- [Binance Spot WebSocket market streams](https://developers.binance.com/en/docs/catalog/core-trading-spot-trading/api/ws-streams/~)
- [Kho tài liệu Spot API chính thức của Binance](https://github.com/binance/binance-spot-api-docs)
- [Quy định WebSocket trong kho chính thức](https://github.com/binance/binance-spot-api-docs/blob/master/web-socket-streams.md)

### 3.3 Telegram Bot API

Endpoint gửi tin nhắn:

```text
POST https://api.telegram.org/bot<TELEGRAM_BOT_TOKEN>/sendMessage
```

Body đề xuất:

```json
{
  "chat_id": "<TELEGRAM_CHAT_ID>",
  "text": "<REPORT_TEXT>",
  "parse_mode": "HTML",
  "link_preview_options": {
    "is_disabled": true
  }
}
```

Telegram giới hạn nội dung `sendMessage` ở 1–4096 ký tự sau khi parse entity. Formatter phải kiểm tra độ dài và dùng HTML escape cho symbol hoặc nội dung động.

Tài liệu:

- [Telegram Bot API](https://core.telegram.org/bots/api)
- [Phương thức sendMessage](https://core.telegram.org/bots/api#sendmessage)

## 4 Kiến trúc tổng thể

```mermaid
flowchart LR
    A[Binance exchangeInfo] --> B[Symbol Catalog]
    C[Binance ticker 24hr] --> B
    B --> D[Danh sách Spot USDT hợp lệ]
    D --> E[WebSocket kline 1s]
    E --> F[Bucket Store trong RAM]
    F --> G[Metrics Engine]
    G --> H[Top 20 sơ bộ]
    I[Binance bookTicker] --> J[Spread Filter]
    H --> J
    J --> K[Ranking Top 5]
    K --> L[Telegram Formatter]
    L --> M[Telegram sendMessage]
```

### 4.1 Thành phần

| Thành phần | Trách nhiệm |
|:---|:---|
| `Config` | Đọc và kiểm tra biến môi trường. |
| `BinanceRestClient` | Gọi REST, xử lý timeout, 429, 418 và 5xx. |
| `SymbolCatalog` | Gộp `exchangeInfo` và ticker 24 giờ để tạo danh sách theo dõi. |
| `MarketStream` | Kết nối WebSocket, subscribe `kline_1s`, parse và reconnect. |
| `BucketStore` | Lưu tối đa 300–310 bucket đóng cho từng symbol. |
| `MetricsEngine` | Tính Swing, Return, volume, trade count, coverage và range position. |
| `CandidateSelector` | Lọc sơ bộ, lấy Top 20, áp spread và chọn Top 5. |
| `CandidateHistory` | Giữ thứ hạng của báo cáo trước để gắn trạng thái. |
| `ReportScheduler` | Chốt cửa sổ đúng mốc năm phút và điều phối báo cáo. |
| `TelegramNotifier` | Format, gửi, retry và chống gửi trùng. |
| `HealthState` | Giữ trạng thái kết nối và cảnh báo vận hành trong RAM. |

## 5 Luồng khởi động

```mermaid
sequenceDiagram
    participant App
    participant REST as Binance REST
    participant WS as Binance WebSocket
    participant TG as Telegram

    App->>App: Đọc và validate cấu hình
    App->>REST: GET /api/v3/ping và /api/v3/time
    App->>REST: GET /api/v3/exchangeInfo
    App->>REST: GET /api/v3/ticker/24hr
    App->>App: Lọc Spot USDT TRADING và volume
    App->>WS: Kết nối và subscribe kline_1s
    WS-->>App: Bucket một giây
    App->>App: Chờ đủ độ phủ dữ liệu
    App->>TG: Gửi thông báo khởi động thành công tùy cấu hình
```

Quy tắc khởi động:

1. Thiếu biến môi trường bắt buộc thì dừng tiến trình với mã lỗi khác 0.
2. Telegram token phải được kiểm tra bằng `getMe` trước khi bắt đầu vòng lặp chính.
3. Không gửi Top 5 ngay sau khởi động; chờ cửa sổ đạt `MIN_DATA_COVERAGE_RATIO`.
4. Nếu số stream vượt `MAX_STREAMS_PER_CONNECTION`, chia danh sách thành nhiều kết nối.
5. Mỗi kết nối khởi tạo subscription bằng một hoặc một số control message có kích thước hợp lý, không vượt giới hạn message đi vào server.

## 6 Xây dựng danh sách symbol

### 6.1 Dữ liệu từ exchangeInfo

Chỉ giữ symbol đáp ứng toàn bộ điều kiện:

```text
status == TRADING
quoteAsset == USDT
isSpotTradingAllowed == true hoặc permission SPOT hợp lệ
symbol không nằm trong EXCLUDED_SYMBOLS
baseAsset không nằm trong EXCLUDED_BASE_ASSETS
```

Danh sách loại trừ đề xuất ban đầu:

```text
USDC, FDUSD, TUSD, USDP, DAI, EUR, TRY và các tài sản ổn định khác khi chúng là base asset
```

Danh sách này phải là cấu hình, không ghi cứng vào thuật toán.

### 6.2 Lọc bằng ticker 24 giờ

Từ `GET /api/v3/ticker/24hr`, lấy `quoteVolume` và chỉ giữ:

```text
quoteVolume >= MIN_24H_QUOTE_VOLUME
```

Không dùng `priceChangePercent` 24 giờ để xếp hạng. Trường này không cùng mục tiêu với Swing 5 phút.

### 6.3 Lịch làm mới

| Dữ liệu | Chu kỳ đề xuất |
|:---|:---|
| `exchangeInfo` | 6 giờ một lần hoặc khi phát hiện symbol không hợp lệ. |
| Ticker 24 giờ | 30 phút một lần. |
| Danh sách stream | Cập nhật sau khi hoàn thành refresh catalog. |

Khi danh sách thay đổi, gửi tối đa một subscription message và một unsubscription message trên mỗi kết nối. Symbol mới phải chờ đủ coverage trước khi được xếp hạng.

## 7 Mô hình dữ liệu trong RAM

### 7.1 Bucket một giây

```python
@dataclass(slots=True, frozen=True)
class SecondBucket:
    open_time_ms: int
    close_time_ms: int
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    quote_volume: Decimal
    trade_count: int
```

### 7.2 State cho từng symbol

```python
@dataclass(slots=True)
class SymbolState:
    symbol: str
    buckets: deque[SecondBucket]
    last_event_time_ms: int | None
    last_closed_bucket_ms: int | None
    duplicate_count: int
    late_event_count: int
```

`deque` có `maxlen` từ 310 đến 320 để có khoảng đệm xử lý trễ. Không lưu raw WebSocket payload sau khi parse.

### 7.3 Candidate metrics

```python
@dataclass(slots=True, frozen=True)
class CandidateMetrics:
    symbol: str
    window_start_ms: int
    window_end_ms: int
    swing_1m: Decimal
    swing_5m: Decimal
    return_5m: Decimal
    range_position: Decimal | None
    quote_volume_5m: Decimal
    trade_count_5m: int
    coverage_ratio: Decimal
    bid: Decimal | None
    ask: Decimal | None
    spread_percent: Decimal | None
    rank: int | None
    status: str
```

## 8 Xử lý sự kiện kline một giây

Pseudo-code:

```python
async for message in websocket:
    event = parse_combined_message(message)
    if event.type != "kline":
        continue

    kline = event.kline
    if kline.interval != "1s":
        continue
    if not kline.is_closed:
        continue
    if kline.low <= 0 or kline.high < kline.low:
        mark_invalid(event)
        continue

    bucket = to_second_bucket(kline)
    state = states[kline.symbol]
    upsert_closed_bucket(state, bucket)
    trim_buckets_older_than(state, now_ms - RETENTION_SECONDS * 1000)
```

Quy tắc idempotency:

- Khóa bucket là `(symbol, open_time_ms)`.
- Nếu nhận lại cùng bucket, thay thế bằng phiên bản có event time mới hơn.
- Bucket cũ hơn retention bị bỏ.
- Bucket đến muộn nhưng còn trong cửa sổ cho phép được upsert trước khi cửa sổ bị chốt.
- Sau khi tạo report snapshot, dữ liệu đến muộn không được làm thay đổi báo cáo đã gửi.

## 9 Chốt cửa sổ năm phút

Mốc báo cáo được căn theo epoch:

```python
window_end = floor(now_epoch_seconds / 300) * 300
window_start = window_end - 300
```

Scheduler thức dậy tại:

```text
window_end + REPORT_GRACE_SECONDS
```

Mặc định `REPORT_GRACE_SECONDS=2` để nhận các event đóng sát biên.

Chỉ lấy bucket thỏa mãn:

```text
window_start_ms <= bucket.open_time_ms < window_end_ms
```

Swing 5 phút:

```python
high_5m = max(bucket.high for bucket in buckets_5m)
low_5m = min(bucket.low for bucket in buckets_5m)
swing_5m = (high_5m - low_5m) / low_5m * 100
```

Swing 1 phút dùng 60 giây cuối của cùng cửa sổ:

```python
buckets_1m = [b for b in buckets_5m if b.open_time_ms >= window_end_ms - 60_000]
```

Return 5 phút:

```python
open_5m = bucket_đầu.open
close_5m = bucket_cuối.close
return_5m = (close_5m - open_5m) / open_5m * 100
```

Range position:

```python
if high_5m == low_5m:
    range_position = None
else:
    range_position = (close_5m - low_5m) / (high_5m - low_5m) * 100
```

Volume và trade count:

```python
quote_volume_5m = sum(bucket.quote_volume for bucket in buckets_5m)
trade_count_5m = sum(bucket.trade_count for bucket in buckets_5m)
```

Coverage:

```python
coverage_ratio = unique_closed_bucket_count / 300
```

## 10 Thuật toán chọn Top 5

### 10.1 Bộ lọc bắt buộc

Loại symbol nếu một trong các điều kiện sau đúng:

```text
coverage_ratio < MIN_DATA_COVERAGE_RATIO
quote_volume_24h < MIN_24H_QUOTE_VOLUME
quote_volume_5m < MIN_5M_QUOTE_VOLUME nếu cấu hình bật
trade_count_5m < MIN_5M_TRADE_COUNT nếu cấu hình bật
low_5m <= 0
swing_5m không hữu hạn
```

### 10.2 Top sơ bộ

Sắp xếp các symbol còn lại theo:

1. `swing_5m` giảm dần.
2. `quote_volume_5m` giảm dần.
3. `trade_count_5m` giảm dần.
4. `symbol` tăng dần.

Lấy `PRELIMINARY_TOP_N`, mặc định 20.

### 10.3 Lấy spread

Gọi một lần:

```http
GET /api/v3/ticker/bookTicker?symbols=["BTCUSDT","ETHUSDT",...]
```

Tính:

```python
mid_price = (best_ask + best_bid) / 2
spread_percent = (best_ask - best_bid) / mid_price * 100
```

Loại symbol nếu:

```text
best_bid <= 0
best_ask <= 0
best_ask < best_bid
spread_percent > MAX_SPREAD_PERCENT
không nhận được bookTicker
```

### 10.4 Xếp hạng cuối

Sau khi lọc spread, xếp hạng:

1. `swing_5m` giảm dần.
2. `quote_volume_5m` giảm dần.
3. `spread_percent` tăng dần.
4. `trade_count_5m` giảm dần.
5. `coverage_ratio` giảm dần.
6. `symbol` tăng dần.

Lấy tối đa năm ứng viên. Không tạo điểm tổng hợp ở phiên bản đầu để tránh trọng số thiếu dữ liệu kiểm chứng.

## 11 Trạng thái ứng viên

So sánh Top 5 hiện tại với report gần nhất trong RAM:

| Trạng thái | Quy tắc |
|:---|:---|
| `NEW` | Không có trong Top 5 của report trước. |
| `CONTINUING` | Có trong report trước và giữ nguyên hạng. |
| `RISING` | Có trong report trước và hạng hiện tại tốt hơn. |
| `FALLING` | Có trong report trước và hạng hiện tại thấp hơn. |
| `WARNING` | Vẫn hiển thị trong phần cảnh báo nhưng không đủ điều kiện Top 5 chính. |

Phiên bản đầu chỉ bắt buộc hiển thị trạng thái của Top 5. Không cần gửi danh sách `EXITED` để tránh làm báo cáo dài.

## 12 Tạo và gửi báo cáo Telegram

Mẫu:

```text
🔥 TOP 5 ỨNG VIÊN BINANCE SPOT
⏱ 10:00:00–10:05:00 | Asia/Bangkok
📊 Đã quét: 186 | Hợp lệ: 142

1. SOLUSDT | RISING
Swing 5m: 2,84% | 1m: 0,91% | Return: +0,72%
Vị trí: 58% | Vol 5m: 12,8M | Trades: 8.421
Spread: 0,012% | Coverage: 100%

2. DOGEUSDT | NEW
...

Thống kê biến động, không phải tín hiệu mua bán.
```

Quy tắc formatter:

- Dùng `parse_mode=HTML` và escape toàn bộ dữ liệu động.
- Không vượt 4096 ký tự.
- Nếu nội dung vượt giới hạn, giảm số chữ số thập phân và bỏ các trường phụ trước; không chia một report thành nhiều tin nhắn nếu chưa cần thiết.
- Số giá dùng precision phù hợp từng symbol; phần trăm hiển thị 2–3 chữ số thập phân.
- Volume hiển thị dạng K, M hoặc B nhưng tính toán nội bộ giữ nguyên `Decimal`.
- Mỗi report có khóa idempotency `window_end_ms`.

Retry Telegram:

```text
Lần 1: gửi ngay
Lần 2: sau 2 giây
Lần 3: sau 5 giây
Sau đó: gửi cảnh báo quản trị nếu có thể và đánh dấu thất bại trong RAM
```

Không retry vô hạn và không gửi lại khi response thành công nhưng parser nội bộ gặp lỗi sau đó.

## 13 Lịch chạy và concurrency

Các task bất đồng bộ:

```text
catalog_refresh_task
market_stream_task_1..N
report_scheduler_task
telegram_sender_task
health_monitor_task
```

Dùng `asyncio.Queue` có giới hạn giữa WebSocket reader và bucket processor:

```text
WS reader -> bounded queue -> bucket processor -> in-memory state
```

Nếu queue đầy:

1. Không âm thầm bỏ dữ liệu.
2. Đánh dấu cửa sổ bị suy giảm chất lượng.
3. Gửi cảnh báo quản trị có cooldown.
4. Nếu tình trạng kéo dài, đóng và khởi tạo lại stream hoặc dừng tiến trình để Docker restart.

State được bảo vệ bằng một trong hai cách:

- Một consumer duy nhất cập nhật `BucketStore`; hoặc
- Lock theo symbol nếu có nhiều consumer.

Phiên bản đầu ưu tiên một consumer để giảm rủi ro race condition.

## 14 WebSocket reconnect và phục hồi

### 14.1 Backoff

```python
delay = min(RECONNECT_MAX_SECONDS, RECONNECT_BASE_SECONDS * 2 ** attempt)
delay = random.uniform(0, delay)
```

Mặc định:

```text
RECONNECT_BASE_SECONDS=1
RECONNECT_MAX_SECONDS=60
```

Reset số lần thử sau khi kết nối ổn định đủ năm phút.

### 14.2 Làm mới chủ động

- Tạo kết nối thay thế ở khoảng 23 giờ 50 phút.
- Subscribe danh sách hiện hành trên kết nối mới.
- Chờ nhận được event hợp lệ.
- Chuyển nguồn đọc sang kết nối mới.
- Đóng kết nối cũ.

Nếu không triển khai handover ở phiên bản đầu, cho phép gián đoạn ngắn nhưng cửa sổ bị ảnh hưởng phải bị loại bằng coverage.

### 14.3 Sau reconnect

- Không xóa toàn bộ bucket còn hợp lệ trong RAM.
- Đánh dấu khoảng mất kết nối.
- Chỉ gửi report nếu từng symbol vẫn đạt coverage.
- Không gọi REST klines cho hàng trăm symbol để lấp lỗ hổng mặc định.

## 15 Xử lý REST rate limit

Quy tắc:

- Đọc `rateLimits` từ `exchangeInfo` thay vì giả định giới hạn cố định.
- Theo dõi header `X-MBX-USED-WEIGHT-*` khi có.
- HTTP 429: dừng request mới và tuân thủ `Retry-After`.
- HTTP 418: ngừng gọi Binance REST đến hết `Retry-After`, gửi cảnh báo quản trị và không cố né ban bằng endpoint khác.
- HTTP 5xx: retry có backoff; không coi payload thiếu là dữ liệu hợp lệ.
- Timeout: tối đa 10 giây cho request, retry có giới hạn.
- Không polling `/api/v3/klines` cho mọi symbol.

Ngân sách REST bình thường rất thấp:

```text
exchangeInfo: 1 lần / 6 giờ
ticker 24hr: 1 lần / 30 phút
bookTicker: 1 lần / 5 phút
ping/time: khi khởi động hoặc chẩn đoán
```

## 16 Cấu hình môi trường

```dotenv
APP_TIMEZONE=Asia/Bangkok

BINANCE_REST_BASE_URL=https://api.binance.com
BINANCE_WS_BASE_URL=wss://stream.binance.com:9443
QUOTE_ASSET=USDT

WINDOW_SECONDS=300
SHORT_WINDOW_SECONDS=60
BUCKET_SECONDS=1
REPORT_INTERVAL_SECONDS=300
REPORT_GRACE_SECONDS=2
TOP_N=5
PRELIMINARY_TOP_N=20

MIN_24H_QUOTE_VOLUME=5000000
MIN_5M_QUOTE_VOLUME=0
MIN_5M_TRADE_COUNT=0
MIN_DATA_COVERAGE_RATIO=0.80
MAX_SPREAD_PERCENT=0.05

CATALOG_REFRESH_SECONDS=21600
LIQUIDITY_REFRESH_SECONDS=1800
MAX_STREAMS_PER_CONNECTION=800
QUEUE_MAX_SIZE=10000

RECONNECT_BASE_SECONDS=1
RECONNECT_MAX_SECONDS=60

EXCLUDED_SYMBOLS=
EXCLUDED_BASE_ASSETS=USDC,FDUSD,TUSD,USDP,DAI

TELEGRAM_BOT_TOKEN=
TELEGRAM_CHAT_ID=
TELEGRAM_ADMIN_CHAT_ID=
TELEGRAM_PARSE_MODE=HTML

SEND_STARTUP_NOTIFICATION=true
SEND_ADMIN_ALERTS=true
```

Giá trị `MIN_5M_QUOTE_VOLUME` và `MIN_5M_TRADE_COUNT` để `0` trong giai đoạn quan sát ban đầu. Sau khi chạy thử và thu thập thủ công các report, mới chốt ngưỡng; bot vẫn không lưu dữ liệu lịch sử tự động.

## 17 Cấu trúc mã nguồn

```text
TopVolatileNotificationBot/
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── config.py
│   ├── models.py
│   ├── binance/
│   │   ├── rest_client.py
│   │   ├── ws_client.py
│   │   ├── parser.py
│   │   └── symbol_catalog.py
│   ├── market/
│   │   ├── bucket_store.py
│   │   ├── metrics.py
│   │   ├── selector.py
│   │   └── candidate_history.py
│   ├── notification/
│   │   ├── formatter.py
│   │   └── telegram.py
│   ├── scheduling/
│   │   └── report_scheduler.py
│   └── health.py
├── tests/
│   ├── unit/
│   ├── integration/
│   └── fixtures/
├── .env.example
├── pyproject.toml
├── Dockerfile
├── compose.yaml
└── README.md
```

## 18 Thư viện đề xuất

| Thư viện | Mục đích | Bắt buộc |
|:---|:---|:---:|
| `aiohttp` | REST, WebSocket và Telegram trong cùng event loop | Có |
| `pydantic-settings` | Đọc và validate biến môi trường | Có |
| `pytest` | Unit test | Có cho phát triển |
| `pytest-asyncio` | Test task bất đồng bộ | Có cho phát triển |
| `aioresponses` | Mock REST aiohttp | Nên có |
| `ruff` | Lint và format | Nên có |
| `mypy` | Kiểm tra kiểu tĩnh | Nên có |

Không dùng Binance SDK nếu các API cần thiết chỉ gồm vài endpoint công khai. Client mỏng tự xây dựng giúp kiểm soát timeout, retry và payload rõ hơn.

## 19 Bảo mật

- Scanner không cần Binance API key vì chỉ dùng dữ liệu công khai.
- Không tạo hoặc cấp Binance trading key cho tiến trình này.
- Telegram token chỉ nằm trong secret/biến môi trường và không commit.
- `.env` phải nằm trong `.gitignore`.
- Không đưa token vào exception hoặc cảnh báo Telegram.
- Container chạy bằng user không phải root.
- Filesystem container nên read-only; nếu cần thư mục tạm thì dùng `tmpfs`.
- Không expose cổng mạng ra Internet trong phiên bản đầu.

## 20 Chính sách không lưu log

Không cấu hình file logger. Các dữ liệu sau không được ghi xuống ổ đĩa:

- WebSocket payload.
- Bucket một giây.
- Candidate metrics.
- Báo cáo đã gửi.
- Telegram token hoặc chat ID.

Cho phép:

- `stdout/stderr` tối thiểu cho vòng đời tiến trình nếu nền tảng không lưu lâu dài.
- Cảnh báo quản trị Telegram có cooldown.
- Counter và timestamp sức khỏe trong RAM.

Không nên tắt hoàn toàn mọi dấu hiệu lỗi. Khi lỗi nghiêm trọng không thể gửi Telegram, tiến trình phải thoát với mã lỗi khác 0 để Docker khởi động lại.

## 21 Docker và vận hành 24/7

### 21.1 Dockerfile mục tiêu

- Base image Python slim được pin phiên bản.
- Cài dependency bằng lock file.
- Tạo user không phải root.
- Copy source với quyền đọc.
- `PYTHONUNBUFFERED=1`.
- Entrypoint: `python -m app.main`.

### 21.2 Compose

```yaml
services:
  volatile-notifier:
    build: .
    restart: unless-stopped
    env_file:
      - .env
    read_only: true
    tmpfs:
      - /tmp
    security_opt:
      - no-new-privileges:true
```

Không mount volume dữ liệu vì hệ thống không lưu lịch sử.

### 21.3 VPS

Khởi điểm đề xuất:

```text
1–2 vCPU
1–2 GB RAM
Linux x86_64
Kết nối mạng ổn định
Đồng bộ thời gian NTP
```

Đây là cấu hình ban đầu, cần đo thực tế số symbol và lưu lượng trước khi chốt sản xuất.

## 22 Chiến lược kiểm thử

### 22.1 Unit test bắt buộc

| Nhóm | Trường hợp |
|:---|:---|
| Công thức | High 110, Low 100 trả Swing 10%. |
| Cửa sổ | Chỉ lấy bucket trong `[start, end)`. |
| Coverage | 240/300 bằng 80%; 239/300 bị loại. |
| Duplicate | Cùng `(symbol, open_time)` không tăng số bucket. |
| Late event | Bucket còn trong cửa sổ được upsert trước snapshot. |
| Return | Open và close đúng thứ tự thời gian. |
| Range position | High bằng Low trả `None`, không chia cho 0. |
| Spread | Bid/ask hợp lệ và các trường hợp âm, đảo chiều, thiếu dữ liệu. |
| Ranking | Tie-break đúng volume, spread, trade count, coverage và symbol. |
| Status | NEW, CONTINUING, RISING, FALLING đúng với report trước. |
| Formatter | Nội dung không quá 4096 ký tự và HTML được escape. |

### 22.2 Integration test

- REST fixture cho `exchangeInfo`, `ticker/24hr` và `bookTicker`.
- WebSocket fixture phát kline 1s cho nhiều symbol.
- Mất kết nối rồi reconnect.
- HTTP 429 với `Retry-After`.
- Telegram timeout, retry và chống gửi trùng.
- Queue đầy và cửa sổ bị đánh dấu không đáng tin cậy.
- Symbol được thêm hoặc xóa khi refresh catalog.

### 22.3 Soak test

Chạy tối thiểu 24–48 giờ trong môi trường thử nghiệm và kiểm tra:

- RAM không tăng liên tục.
- Không gửi trùng report.
- Reconnect không làm process treo.
- Report xuất hiện gần mốc năm phút.
- Số symbol và queue size nằm trong ngưỡng.

## 23 Mapping yêu cầu nghiệp vụ sang module

| Yêu cầu | Module triển khai |
|:---|:---|
| FR 01 | `symbol_catalog.py` |
| FR 02 | `ws_client.py`, `parser.py` |
| FR 03 và FR 04 | `bucket_store.py` |
| FR 05 | `metrics.py` |
| FR 06 và FR 07 | `selector.py` |
| FR 08 | `report_scheduler.py`, `telegram.py` |
| FR 09 | `ws_client.py`, `rest_client.py` |
| FR 10 | `health.py`, `telegram.py` |
| FR 11 | `config.py` |
| FR 12 | `candidate_history.py` |
| FR 13 | Không tạo module export JSON. |

## 24 Các giai đoạn xây dựng

Kế hoạch chi tiết, kiểm thử bắt buộc và quality gate của từng đợt được mô tả trong `Ke hoach cac dot trien khai Bot Top 5 Ung Vien Binance Spot.md`. Phần dưới đây chỉ là bản tóm tắt cấp cao.

### Giai đoạn 1 Nền tảng

- Tạo project, config, models và REST client.
- Lấy và lọc danh sách Spot USDT.
- Kiểm thử `exchangeInfo` và ticker 24 giờ.

### Giai đoạn 2 Dữ liệu realtime

- Xây WebSocket client và parser `kline_1s`.
- Bucket store, duplicate handling và coverage.
- Reconnect và giới hạn queue.

### Giai đoạn 3 Tính toán

- Metrics 1 phút và 5 phút.
- Top 20 sơ bộ.
- Book ticker, spread filter và Top 5.
- Candidate status.

### Giai đoạn 4 Telegram

- Formatter.
- Retry và idempotency.
- Báo cáo định kỳ đúng mốc.
- Cảnh báo quản trị.

### Giai đoạn 5 Đóng gói

- Unit và integration test.
- Dockerfile và Compose.
- Soak test 24–48 giờ.
- Hiệu chỉnh ngưỡng volume, trade count và spread.

## 25 Điều kiện hoàn thành

Hệ thống được coi là sẵn sàng chạy thử khi:

1. Nhận `kline_1s` ổn định cho toàn bộ symbol hợp lệ.
2. RAM ổn định và ring buffer không vượt giới hạn.
3. Tính đúng metrics trên fixture xác định.
4. Lọc spread và chọn đúng Top 5.
5. Telegram gửi đúng một report mỗi cửa sổ.
6. Không tạo file dữ liệu hoặc log nghiệp vụ.
7. Reconnect thành công và không báo cáo khi coverage thiếu.
8. Container tự khởi động lại sau lỗi fatal.
9. Soak test tối thiểu 24 giờ không phát hiện memory leak hoặc duplicate report.

## 26 Điểm cần xác nhận trước khi viết mã

| Quyết định | Giá trị đề xuất | Trạng thái |
|:---|:---|:---|
| Ngưỡng volume 24 giờ | 5.000.000 USDT | Đã có trong nghiệp vụ, cần hiệu chỉnh sau chạy thử. |
| Ngưỡng volume 5 phút | Tắt ở lần chạy đầu | Cần dữ liệu quan sát. |
| Trade count 5 phút | Tắt ở lần chạy đầu | Cần dữ liệu quan sát. |
| Spread tối đa | 0,05% | Cần hiệu chỉnh theo phí và bot trading. |
| Coverage | 80% | Đã có trong nghiệp vụ. |
| Số ứng viên sơ bộ | 20 | Đề xuất kỹ thuật. |
| Grace sau mốc chốt | 2 giây | Đề xuất kỹ thuật. |
| Loại trừ stablecoin base | Cấu hình ban đầu trong `.env` | Cần xác nhận danh sách. |
| Thông báo khởi động và lỗi | Gửi admin chat nếu cấu hình | Đề xuất kỹ thuật. |

Các giá trị chưa chốt không chặn việc xây dựng cấu trúc hệ thống vì đều được đưa thành cấu hình.

## 27 Tài liệu tham khảo

1. [Binance Spot API documentation](https://developers.binance.com/en/docs/products/spot/rest-api)
2. [Binance Spot REST general endpoints](https://developers.binance.com/en/docs/catalog/core-trading-spot-trading/api/rest-api/general)
3. [Binance Spot REST market endpoints](https://developers.binance.com/en/docs/catalog/core-trading-spot-trading/api/rest-api/market)
4. [Binance Spot WebSocket streams](https://developers.binance.com/en/docs/catalog/core-trading-spot-trading/api/ws-streams/~)
5. [Binance Spot API official GitHub repository](https://github.com/binance/binance-spot-api-docs)
6. [Telegram Bot API](https://core.telegram.org/bots/api)
7. [Telegram sendMessage](https://core.telegram.org/bots/api#sendmessage)

