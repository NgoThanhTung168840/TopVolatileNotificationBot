---
title: Tài liệu nghiệp vụ Bot Top 5 Ứng Viên Binance Spot
version: "1.0"
date: 2026-12-01
status: Bản đặc tả nghiệp vụ ban đầu
---

# Tài liệu nghiệp vụ Bot Top 5 Ứng Viên Binance Spot

*Phiên bản 1.0 | Ngày 01 tháng 12 năm 2026*

**Trạng thái: Bản đặc tả nghiệp vụ ban đầu**

# 1 Mục đích tài liệu

Tài liệu này mô tả yêu cầu nghiệp vụ cho bot tự động theo dõi các cặp giao dịch Spot USDT trên Binance, sàng lọc và xếp hạng năm ứng viên có điều kiện biến động và khả năng giao dịch tốt nhất trong cửa sổ năm phút, sau đó gửi báo cáo định kỳ qua Telegram. Tài liệu là cơ sở thống nhất phạm vi, quy tắc tính toán, dữ liệu đầu vào, hành vi vận hành và tiêu chí nghiệm thu trước khi thiết kế kỹ thuật và lập trình.

Kết luận nghiệp vụ chính là bot báo cáo ứng viên Spot dựa trên biên độ, thanh khoản, spread và chất lượng dữ liệu. Bot không đưa ra quyết định mua bán, điểm vào lệnh, TP hoặc SL; các quyết định đó thuộc bot Spot Trading.

# 2 Bối cảnh và mục tiêu

## 2.1 Bối cảnh

Binance không cung cấp sẵn một bảng xếp hạng kết hợp biên độ ngắn hạn, thanh khoản, spread và chất lượng dữ liệu theo yêu cầu của hệ thống. Bot phải nhận dữ liệu thị trường Spot, tự duy trì cửa sổ giá, sàng lọc và tạo báo cáo ứng viên.

## 2.2 Mục tiêu nghiệp vụ

- Theo dõi liên tục các cặp Binance Spot định giá bằng USDT trong 24 giờ mỗi ngày.

- Tính biên độ giá với độ phân giải đầu vào mục tiêu là một giây.

- Cứ năm phút xác định và gửi Top 5 ứng viên Spot có biên độ tốt, thanh khoản phù hợp, spread thấp và dữ liệu đáng tin cậy.

- Giảm nhiễu từ các cặp kém thanh khoản hoặc dữ liệu không đầy đủ.

- Không lưu lịch sử giá và log nghiệp vụ xuống ổ đĩa trong vận hành thông thường.

- Tự phục hồi khi kết nối thị trường hoặc Telegram bị gián đoạn.

# 3 Phạm vi

## 3.1 Trong phạm vi

| **Hạng mục** | **Yêu cầu** |
|:--:|:---|
| Thị trường | Binance Spot; chỉ theo dõi các cặp có quote asset là USDT và đang giao dịch. |
| Nguồn dữ liệu | Dữ liệu thị trường thời gian thực qua WebSocket; REST chỉ dùng khi khởi tạo, lấy metadata hoặc khôi phục cần thiết. |
| Tính toán | Tạo bucket một giây, duy trì cửa sổ trượt năm phút, tính Swing phần trăm và xếp hạng. |
| Đầu ra | Thông báo Top 5 ứng viên Spot qua Telegram mỗi năm phút. Không cung cấp đầu ra JSON trong phiên bản đầu. |
| Vận hành | Chạy liên tục, tự kết nối lại, không cần người dùng thao tác hằng ngày. |

## 3.2 Ngoài phạm vi phiên bản đầu

- Đặt lệnh, quản lý vị thế, quản trị rủi ro giao dịch hoặc tự động mua bán.

- Dự báo giá, phân tích trend, tín hiệu Long hoặc Short.

- Giao diện web, ứng dụng di động hoặc dashboard lịch sử.

- Backtest chiến lược và lưu trữ dữ liệu dài hạn.

- Theo dõi Futures, Margin, các sàn ngoài Binance hoặc các cặp không định giá bằng USDT.

# 4 Thuật ngữ và định nghĩa

| **Thuật ngữ** | **Định nghĩa nghiệp vụ** |
|:--:|:---|
| Symbol | Mã cặp Spot, ví dụ BTCUSDT. |
| Bucket một giây | Khoảng thời gian một giây dùng để gom các bản cập nhật giá nhận được. |
| Cửa sổ xếp hạng | Khoảng năm phút gần nhất tại thời điểm chốt bảng xếp hạng. |
| Giá cao nhất H | Giá lớn nhất hợp lệ của symbol trong cửa sổ xếp hạng. |
| Giá thấp nhất L | Giá nhỏ nhất hợp lệ của symbol trong cửa sổ xếp hạng. |
| Swing phần trăm | Tỷ lệ phần trăm từ mức thấp nhất lên mức cao nhất trong cùng cửa sổ. |
| Top 5 ứng viên Spot | Năm symbol vượt qua các điều kiện bắt buộc và có thứ hạng cao nhất tại thời điểm chốt. |
| Spread phần trăm | Chênh lệch tương đối giữa giá bán tốt nhất và giá mua tốt nhất tại thời điểm kiểm tra. |
| Vị trí trong biên độ | Vị trí của giá hiện tại giữa mức thấp nhất và cao nhất của cửa sổ. |
| Trạng thái ứng viên | Nhãn NEW, CONTINUING, RISING, FALLING hoặc WARNING mô tả thay đổi so với báo cáo trước. |
| Thông báo định kỳ | Thông báo Telegram được tạo mỗi năm phút theo mốc thời gian cấu hình. |

# 5 Công thức và quy tắc tính biên độ

## 5.1 Công thức chính

**Swing % = ((H - L) / L) × 100**

Trong đó H là giá cao nhất và L là giá thấp nhất của cùng một symbol trong cửa sổ năm phút. Giá thấp nhất được dùng làm mẫu số vì chỉ số trả lời câu hỏi: từ đáy của cửa sổ, giá đã đi lên bao nhiêu phần trăm để đạt đỉnh. Công thức được áp dụng giống nhau cho mọi symbol để tạo cơ sở xếp hạng thống nhất.

## 5.2 Ví dụ

|     **Thông số**     | **Giá trị**                     |
|:--------------------:|:--------------------------------|
|   Giá thấp nhất L    | 100 USDT                        |
|    Giá cao nhất H    | 110 USDT                        |
| Chênh lệch tuyệt đối | 10 USDT                         |
|   Swing phần trăm    | ((110 - 100) / 100) × 100 = 10% |

## 5.3 Ý nghĩa và giới hạn

- Chỉ số đo phạm vi high low, không phản ánh giá cuối kỳ đang tăng hay giảm.

- Một symbol có thể đứng đầu dù giá cuối cửa sổ quay lại gần giá đầu cửa sổ.

- Chỉ số không đồng nghĩa với cơ hội giao dịch và không phải khuyến nghị đầu tư.

- Các spike do thanh khoản thấp phải được giảm thiểu bằng bộ lọc điều kiện hợp lệ.

## 5.4 Chỉ số bổ sung cho báo cáo Spot

Ngoài Swing 5 phút dùng để xếp hạng chính, báo cáo cung cấp các chỉ số độc lập để người dùng đánh giá ứng viên mà không biến chúng thành tín hiệu mua bán:

| Chỉ số | Công thức hoặc cách xác định | Mục đích |
|:---|:---|:---|
| Swing 1 phút | `(High_1m - Low_1m) / Low_1m × 100` | Cho biết biến động rất ngắn hạn còn đang hoạt động hay không. |
| Return 5 phút | `(Close_5m - Open_5m) / Open_5m × 100` | Cho biết hướng di chuyển ròng, không thay thế Swing. |
| Vị trí trong biên độ | `(Current - Low_5m) / (High_5m - Low_5m) × 100` | Cho biết giá hiện tại đang gần đáy, giữa hay đỉnh cửa sổ. |
| Quote volume 5 phút | Tổng giá trị giao dịch trong cửa sổ | Đánh giá thanh khoản đúng theo khung báo cáo. |
| Trade count 5 phút | Tổng số giao dịch trong cửa sổ | Đánh giá mức độ hoạt động của thị trường. |
| Spread phần trăm | `(BestAsk - BestBid) / MidPrice × 100` | Ước lượng chênh lệch giá vào và thoát lệnh tức thời. |
| Chuỗi xuất hiện | Số báo cáo liên tiếp symbol nằm trong Top 5 | Phân biệt biến động mới với biến động duy trì. |

# 6 Cửa sổ thời gian và thời điểm chốt

| **Mã** | **Quy tắc** |
|:--:|:---|
| TIME 01 | Độ phân giải xử lý mục tiêu là bucket một giây cho từng symbol. |
| TIME 02 | Cửa sổ tính Top 5 ứng viên mặc định là năm phút gần nhất. |
| TIME 03 | Bot phát thông báo theo các mốc phút chia hết cho năm, ví dụ 10:00, 10:05 và 10:10 theo múi giờ Asia Bangkok. |
| TIME 04 | Cửa sổ tại 10:05:00 bao phủ dữ liệu từ sau 10:00:00 đến và bao gồm dữ liệu hợp lệ trước thời điểm chốt 10:05:00. |
| TIME 05 | Nếu thời gian hệ thống lệch đáng kể, bot phải ưu tiên thời gian sự kiện từ Binance và phát cảnh báo vận hành. |

Bucket một giây giúp giữ độ phân giải cao nhưng không có nghĩa bot gửi thông báo mỗi giây. Bảng xếp hạng vẫn được tổng hợp trên toàn bộ cửa sổ năm phút.

# 7 Đối tượng theo dõi và bộ lọc

## 7.1 Điều kiện symbol hợp lệ

- Thuộc Binance Spot và đang ở trạng thái giao dịch.

- Có quote asset là USDT và không thuộc loại tài sản bị loại trừ.

- Không nằm trong danh sách loại trừ do người vận hành cấu hình.

- Đạt ngưỡng quote volume 24 giờ tối thiểu.

- Có đủ số lượng cập nhật và dữ liệu hợp lệ trong cửa sổ xếp hạng.
- Có spread tại thời điểm kiểm tra không vượt ngưỡng cấu hình.
- Có số lượng giao dịch hoặc thanh khoản ngắn hạn đạt ngưỡng cấu hình.

## 7.2 Cấu hình lọc mặc định

| **Tham số** | **Mặc định đề xuất** | **Ghi chú** |
|:--:|:---|:---|
| Quote asset | USDT | Chỉ xếp hạng các cặp cùng đơn vị định giá. |
| Loại thị trường | SPOT | Không đưa Futures hoặc Margin vào phiên bản đầu. |
| Volume 24 giờ tối thiểu | 5.000.000 USDT | Có thể thay đổi qua cấu hình, không ghi cứng trong mã. |
| Số bucket có dữ liệu tối thiểu | 240 trên 300 | Yêu cầu độ phủ tối thiểu 80 phần trăm. |
| Danh sách loại trừ | Cấu hình rỗng | Có thể bổ sung stablecoin hoặc symbol bất thường. |
| Spread tối đa | 0,05 phần trăm | Giá trị ban đầu để cấu hình và hiệu chỉnh qua thử nghiệm. |
| Số giao dịch tối thiểu | Cần hiệu chỉnh | Loại các cặp có hoạt động quá thấp trong cửa sổ năm phút. |

# 8 Quy trình nghiệp vụ

1.  Khởi động và đọc cấu hình môi trường.

2.  Lấy danh sách symbol và thông tin thị trường cần thiết.

3.  Áp dụng bộ lọc ban đầu để tạo tập symbol theo dõi.

4.  Mở WebSocket và nhận cập nhật giá thời gian thực.

5.  Chuẩn hóa mỗi cập nhật, loại bỏ dữ liệu sai và gom vào bucket một giây.

6.  Duy trì dữ liệu cần thiết trong RAM cho cửa sổ năm phút.

7.  Tại mỗi mốc năm phút, tính H, L và Swing phần trăm cho các symbol đủ điều kiện.

8.  Kiểm tra spread và các điều kiện giao dịch với tập ứng viên sơ bộ.

9.  Sắp xếp giảm dần, xử lý đồng hạng và chọn Top 5 ứng viên.

10. Tạo nội dung thông báo, gửi Telegram và bắt đầu chu kỳ tiếp theo.

11. Song song, giám sát kết nối và tự phục hồi khi có lỗi.

# 9 Quy tắc xếp hạng

| **Mã** | **Quy tắc nghiệp vụ** |
|:--:|:---|
| RANK 01 | Chỉ symbol vượt qua điều kiện trạng thái, thanh khoản, spread và độ phủ dữ liệu mới được xếp hạng. |
| RANK 02 | Xếp hạng chính theo Swing 5 phút chưa làm tròn, sau khi đã áp dụng các bộ lọc bắt buộc. |
| RANK 03 | Nếu Swing bằng nhau đến độ chính xác nội bộ, ưu tiên quote volume 5 phút lớn hơn. |
| RANK 04 | Nếu vẫn bằng nhau, ưu tiên spread thấp hơn. |
| RANK 05 | Nếu vẫn bằng nhau, ưu tiên số lượng giao dịch và độ phủ dữ liệu cao hơn. |
| RANK 06 | Nếu vẫn bằng nhau, sắp xếp theo tên symbol tăng dần để kết quả có tính xác định. |
| RANK 07 | Chỉ làm tròn khi hiển thị; không dùng số đã làm tròn để xếp hạng. |

# 10 Nội dung thông báo Telegram

## 10.1 Trường bắt buộc

- Tiêu đề nhận diện đây là Top 5 ứng viên Binance Spot.

- Thời gian chốt và cửa sổ dữ liệu theo múi giờ cấu hình.

- Thứ hạng, symbol, Swing 1 phút, Swing 5 phút, Return 5 phút, giá thấp nhất và giá cao nhất.

- Quote volume 5 phút, số lượng giao dịch, spread, vị trí giá trong biên độ và trạng thái ứng viên.

- Ghi chú rằng đây là thống kê biên độ, không phải tín hiệu tăng giảm.

## 10.2 Mẫu thông báo

```text
TOP 5 ỨNG VIÊN BINANCE SPOT
Cửa sổ: 10:00:00 - 10:05:00 | Asia/Bangkok

1. XYZUSDT | Swing 5m: 4,82% | Swing 1m: 1,05%
   Return 5m: +0,62% | Vị trí giá: 58%
   Vol 5m: 2,4M USDT | Spread: 0,018% | Trạng thái: RISING

2. ABCUSDT | Swing 5m: 3,91% | Swing 1m: 0,88%
   Return 5m: -0,14% | Vị trí giá: 47%
   Vol 5m: 1,7M USDT | Spread: 0,021% | Trạng thái: NEW

3. DEFUSDT | Swing 5m: 3,55% | Swing 1m: 0,74%
   Return 5m: +0,31% | Vị trí giá: 64%
   Vol 5m: 1,2M USDT | Spread: 0,015% | Trạng thái: CONTINUING

4. GHIUSDT | Swing 5m: 3,20% | Spread: 0,019%
5. JKLUSDT | Swing 5m: 3,04% | Spread: 0,022%

Chỉ số đo biên độ high low, không phải tín hiệu Long hoặc Short.
```

# 11 Xử lý dữ liệu và ngoại lệ

| **Tình huống** | **Hành vi yêu cầu** |
|:--:|:---|
| Không có dữ liệu trong một bucket | Không tự nội suy giá nếu chưa có quy tắc được phê duyệt; ghi nhận bucket thiếu và đánh giá độ phủ. |
| Dữ liệu trùng hoặc đến muộn | Khử trùng lặp theo thông tin sự kiện; chỉ cập nhật cửa sổ nếu sự kiện còn thuộc khoảng cho phép. |
| Giá bằng hoặc nhỏ hơn không | Loại bỏ bản ghi vì không thể tính Swing hợp lệ. |
| Ít hơn năm symbol hợp lệ | Gửi số symbol thực tế và nêu rõ dữ liệu không đủ để tạo Top 5. |
| Không có symbol hợp lệ | Gửi cảnh báo vận hành thay vì bảng xếp hạng rỗng. |
| WebSocket mất kết nối | Tự kết nối lại với backoff; không dùng dữ liệu cũ để tạo bảng xếp hạng nếu độ phủ không đạt. |
| Telegram gửi thất bại | Thử lại theo số lần cấu hình; tránh gửi trùng nếu yêu cầu trước có thể đã thành công. |
| Binance trả rate limit | Giảm tần suất REST, tuân thủ thời gian chờ và không retry dồn dập. |

# 12 Yêu cầu vận hành

## 12.1 Chạy liên tục

- Tiến trình phải có khả năng chạy 24 giờ mỗi ngày và tự khởi động lại khi bị dừng ngoài ý muốn.

- Kết nối WebSocket phải hỗ trợ ping pong, kết nối lại chủ động và làm mới định kỳ theo yêu cầu của Binance.

- Sau khi kết nối lại, bot chỉ phát bảng xếp hạng khi dữ liệu trong cửa sổ đạt mức đầy đủ tối thiểu.

## 12.2 Chính sách không lưu log

Bot không ghi lịch sử tick, bucket, bảng xếp hạng hoặc log nghiệp vụ xuống ổ đĩa. Trạng thái tính toán chỉ tồn tại trong RAM và có thể mất khi tiến trình khởi động lại. Để vẫn phát hiện sự cố, các lỗi nghiêm trọng nên được gửi đến một Telegram chat quản trị riêng và một số bộ đếm sức khỏe có thể tồn tại trong bộ nhớ.

## 12.3 Bảo mật

- Telegram bot token, chat ID và thông tin bí mật phải được truyền qua biến môi trường hoặc secret manager.

- Không ghi token vào mã nguồn, tài liệu triển khai hoặc thông báo lỗi.

- Dữ liệu thị trường công khai không yêu cầu API key giao dịch trong phiên bản đầu.

- Bot không được cấp quyền đặt lệnh hoặc rút tiền.

# 13 Cấu hình nghiệp vụ

| **Tên cấu hình** | **Giá trị mặc định** | **Mục đích** |
|:--:|:---|:---|
| MARKET_TYPE | SPOT | Chọn thị trường nguồn. |
| QUOTE_ASSET | USDT | Giới hạn tập symbol. |
| WINDOW_SECONDS | 300 | Độ dài cửa sổ xếp hạng. |
| BUCKET_SECONDS | 1 | Độ phân giải gom dữ liệu. |
| NOTIFY_INTERVAL_SECONDS | 300 | Chu kỳ gửi Telegram. |
| TOP_N | 5 | Số lượng ứng viên trong báo cáo. |
| MIN_24H_QUOTE_VOLUME | 5000000 | Ngưỡng thanh khoản tối thiểu. |
| MIN_DATA_COVERAGE_RATIO | 0.80 | Độ phủ dữ liệu tối thiểu. |
| MAX_SPREAD_PERCENT | 0.05 | Spread tối đa để được xếp hạng chính. |
| MIN_5M_TRADE_COUNT | Cần hiệu chỉnh | Số giao dịch tối thiểu trong cửa sổ. |
| TIMEZONE | Asia/Bangkok | Múi giờ hiển thị và chốt mốc. |
| TELEGRAM_BOT_TOKEN | Bí mật | Xác thực Telegram bot. |
| TELEGRAM_CHAT_ID | Bắt buộc | Nơi nhận bảng xếp hạng. |
| ADMIN_CHAT_ID | Tùy chọn | Nơi nhận cảnh báo vận hành. |

# 14 Yêu cầu chức năng

| **Mã** | **Yêu cầu** | **Ưu tiên** |
|:--:|:---|:---|
| FR 01 | Hệ thống lấy và làm mới danh sách cặp Binance Spot USDT đang giao dịch. | Bắt buộc |
| FR 02 | Hệ thống nhận dữ liệu giá thời gian thực qua WebSocket. | Bắt buộc |
| FR 03 | Hệ thống gom dữ liệu theo bucket một giây cho từng symbol. | Bắt buộc |
| FR 04 | Hệ thống duy trì H và L cho cửa sổ trượt năm phút. | Bắt buộc |
| FR 05 | Hệ thống tính Swing phần trăm đúng công thức đã chốt. | Bắt buộc |
| FR 06 | Hệ thống lọc symbol theo trạng thái, thanh khoản, spread, số giao dịch và độ phủ. | Bắt buộc |
| FR 07 | Hệ thống xếp hạng và chọn Top 5 ứng viên theo quy tắc xác định. | Bắt buộc |
| FR 08 | Hệ thống gửi thông báo Telegram mỗi năm phút. | Bắt buộc |
| FR 09 | Hệ thống tự phục hồi kết nối Binance và Telegram. | Bắt buộc |
| FR 10 | Hệ thống gửi cảnh báo quản trị khi không thể tạo kết quả đáng tin cậy. | Nên có |
| FR 11 | Hệ thống hỗ trợ thay đổi tham số qua cấu hình mà không sửa mã nguồn. | Bắt buộc |
| FR 12 | Hệ thống gắn trạng thái NEW, CONTINUING, RISING, FALLING hoặc WARNING cho ứng viên. | Nên có |
| FR 13 | Hệ thống chỉ gửi báo cáo Telegram, không yêu cầu xuất JSON trong phiên bản đầu. | Bắt buộc |

# 15 Yêu cầu phi chức năng

| **Nhóm** | **Yêu cầu** |
|:--:|:---|
| Hiệu năng | Một chu kỳ tính toán và tạo thông báo phải hoàn thành trong thời gian đủ ngắn để gửi gần mốc năm phút; mục tiêu không quá năm giây sau mốc chốt trong điều kiện bình thường. |
| Độ tin cậy | Không phát Top 5 dựa trên cửa sổ thiếu dữ liệu vượt ngưỡng cho phép. |
| Khả năng phục hồi | Tự kết nối lại và tiếp tục vận hành mà không cần can thiệp thủ công đối với lỗi mạng tạm thời. |
| Tài nguyên | Chỉ giữ dữ liệu cần thiết cho cửa sổ ngắn trong RAM; không tích lũy lịch sử vô hạn. |
| Bảo mật | Bí mật không xuất hiện trong mã nguồn, thông báo hoặc log. |
| Khả năng cấu hình | Các ngưỡng nghiệp vụ chính có thể thay đổi bằng biến môi trường. |
| Khả năng kiểm thử | Công thức, bộ lọc, xếp hạng và tạo thông báo phải kiểm thử được bằng dữ liệu mô phỏng xác định. |

# 16 Tiêu chí nghiệm thu

| **Mã** | **Kịch bản** | **Kết quả mong đợi** |
|:--:|:---|:---|
| AC 01 | Trong cửa sổ, L bằng 100 và H bằng 110. | Swing được tính bằng 10 phần trăm. |
| AC 02 | Năm symbol hợp lệ có Swing khác nhau. | Thông báo giữ đúng thứ tự giảm dần và đủ tối đa năm ứng viên. |
| AC 03 | Hai symbol có Swing bằng nhau. | Áp dụng volume, độ phủ rồi tên symbol để phá hòa. |
| AC 04 | Symbol có Swing cao nhưng volume dưới ngưỡng hoặc spread vượt ngưỡng. | Symbol không xuất hiện trong Top 5 chính. |
| AC 05 | Symbol chỉ có 200 trên 300 bucket hợp lệ. | Symbol bị loại khi ngưỡng độ phủ là 80 phần trăm. |
| AC 06 | Mất WebSocket trong phần đáng kể của cửa sổ. | Không phát kết quả thiếu tin cậy; gửi cảnh báo phù hợp. |
| AC 07 | Telegram lỗi tạm thời. | Bot retry có giới hạn và không dừng tiến trình chính. |
| AC 08 | Bot chạy qua nhiều chu kỳ. | Không tạo file dữ liệu giá hoặc log nghiệp vụ trên ổ đĩa. |
| AC 09 | Giá tăng rồi giảm về gần giá đầu kỳ. | Swing vẫn phản ánh H trừ L, không bị thay bằng net move. |
| AC 10 | Khởi động lại tiến trình. | Dữ liệu RAM cũ bị xóa; bot chờ đủ độ phủ trước khi gửi Top 5 mới. |
| AC 11 | Symbol mới vào bảng hoặc thay đổi thứ hạng so với chu kỳ trước. | Trạng thái ứng viên được gắn đúng trong thông báo. |
| AC 12 | Hoàn thành một chu kỳ báo cáo. | Chỉ có thông báo Telegram; không phát sinh file JSON đầu ra. |

# 17 Rủi ro và biện pháp giảm thiểu

| **Rủi ro** | **Tác động** | **Biện pháp** |
|:--:|:---|:---|
| Spike do thanh khoản thấp | Xếp hạng sai lệch. | Lọc volume, độ phủ và cho phép blacklist. |
| Mất gói hoặc ngắt kết nối | Thiếu H hoặc L thực tế. | Reconnect, kiểm tra độ phủ và không phát kết quả thiếu tin cậy. |
| Thay đổi API Binance | Bot ngừng nhận dữ liệu. | Tách lớp adapter, kiểm thử payload và cảnh báo lỗi schema. |
| Giới hạn mạng tại nơi triển khai | Kết nối chập chờn. | Kiểm tra trước khi triển khai; cân nhắc VPS khu vực gần Singapore hoặc Tokyo. |
| Không lưu log | Khó điều tra lỗi sau sự kiện. | Cảnh báo quản trị tức thời và bộ đếm sức khỏe trong RAM. |
| Thông báo bị gửi trùng | Gây nhiễu người nhận. | Gắn mã chu kỳ và kiểm soát idempotency khi retry. |

# 18 Giả định và điểm cần xác nhận

Các giá trị dưới đây là giả định ban đầu để có thể triển khai phiên bản đầu. Chúng nên được xác nhận trước khi khóa thiết kế kỹ thuật:

- Chỉ theo dõi các cặp Binance Spot định giá USDT.

- Giá dùng để tính H và L là giá giao dịch hoặc trường giá phù hợp nhất từ stream được chọn; không dùng mark price trừ khi có quyết định riêng.

- Ngưỡng volume mặc định là năm triệu USDT và độ phủ tối thiểu là 80 phần trăm.

- Thông báo được gửi đúng mốc năm phút theo Asia Bangkok.

- Một Telegram chat nhận bảng xếp hạng; chat quản trị có thể là cùng hoặc khác chat.

- Không lưu log nghĩa là không ghi dữ liệu xuống ổ đĩa, nhưng cho phép stdout tạm thời nếu nền tảng triển khai tự loại bỏ và không lưu giữ.

# 19 Định hướng cho giai đoạn thiết kế kỹ thuật

Sau khi tài liệu nghiệp vụ được phê duyệt, bước tiếp theo là xác minh các stream Binance Spot phù hợp, chốt trường giá, thiết kế cấu trúc dữ liệu cửa sổ trượt, đặc tả cấu hình, sơ đồ thành phần, chiến lược reconnect và bộ kiểm thử dữ liệu mô phỏng. Mọi lựa chọn kỹ thuật phải bảo toàn công thức, bộ lọc và quy tắc xếp hạng đã mô tả trong tài liệu này.
