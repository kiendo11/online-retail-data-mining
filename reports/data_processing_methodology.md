# Data Processing — quy tắc và giao diện bàn giao

Chạy từ thư mục gốc bằng `python -m src.data.preprocessing`. Mặc định đọc CSV CP1252; ngày nguồn có dạng tháng/ngày/năm, ví dụ `12/1/10 8:26`. Pipeline xác thực tên/thứ tự 8 cột trước khi xử lý. Không cần cài thêm thư viện; dùng CSV vì requirements hiện tại chưa có engine Parquet.

| Thuộc tính | Ý nghĩa và kiểm tra |
|---|---|
| InvoiceNo | Mã hóa đơn dạng string; tiền tố C biểu thị hủy/credit. Không ép thành số. Kiểm tra số khách và thời điểm trong một hóa đơn. |
| StockCode | Mã sản phẩm dạng string, giữ hậu tố chữ. Loại danh sách mã dịch vụ/điều chỉnh cụ thể, không loại tất cả mã khác mẫu số. |
| Description | Mô tả, có thiếu và có thể nhiều mô tả cho một mã. Không dùng làm khóa; không tự điền từ mô tả khác. |
| Quantity | Số lượng tại dòng; giá trị âm có thể là hoàn trả hoặc điều chỉnh. Tập mua hàng chỉ giữ >0; không cắt ngọn outlier. |
| InvoiceDate | Thời điểm hóa đơn, không có thông tin múi giờ. Parse bằng định dạng tường minh, loại ngày không đọc được. |
| UnitPrice | Đơn giá; chỉ giữ giá hữu hạn >0. Giá bằng 0 có thể là hàng tặng, không tự kết luận lỗi nhưng không thuộc tập mua hàng có thanh toán. |
| CustomerID | Mã khách dạng string có thể null. Chỉ giữ định danh nguyên dương; giá trị sai thành null, đếm trong profile. Không suy diễn khách từ hóa đơn khác. |
| Country | Quốc gia gắn giao dịch, không đủ để suy luận nơi cư trú của khách; giữ null nếu thiếu. |
| LineAmount | Quantity * UnitPrice, không làm tròn từng dòng; giá trị mua hàng gộp. |

Các bước loại tuần tự, mỗi dòng chỉ nhận lý do đầu tiên:

1. Dòng trùng hoàn toàn theo 8 cột sau chuẩn hóa: giữ bản đầu. Giả định đây là ghi lặp; không thể xác minh hoàn toàn nếu không có line ID. Không gộp các dòng cùng InvoiceNo/StockCode khác giá hoặc số lượng.
2. Thiếu mã hóa đơn/sản phẩm, ngày hoặc số không hợp lệ, vô hạn: không đủ dữ liệu phục vụ phân tích.
3. InvoiceNo bắt đầu bằng C: tách toàn bộ credit/cancellation khỏi tập mua hàng. Không tự ghép hóa đơn hoàn trả với hóa đơn gốc.
4. Quantity <= 0: tách dòng hoàn trả/điều chỉnh còn lại; nguyên nhân cần xác minh thêm.
5. UnitPrice <= 0: tách giá không đại diện mua hàng có thanh toán.
6. Mã dịch vụ/kế toán: POST (postage), DOT (dotcom postage), M/m (manual), C2 (carriage), D (discount), S (samples), BANK CHARGES, AMAZONFEE, CRUK (commission), B (bad debt). Đây là chính sách chỉ giữ hàng hóa cho phân tích mua chung. Các mã voucher `gift_*`, `DCGS*`, PADS và mã khác được giữ nếu hợp lệ; cần rà soát thêm theo mục tiêu nghiệp vụ, không loại dựa riêng vào định dạng.

Không loại dòng chỉ vì thiếu CustomerID, Description hoặc Country; không impute CustomerID. Không thay đổi outlier hoặc chuẩn hóa thang đo. `results/metrics/cleaning_audit.csv` ghi số lượng theo từng bước; `data_profile.json` có SHA256 dữ liệu gốc, phiên bản thư viện, missing và kiểm tra liên kết. Các cờ trong raw_anomalies chồng lấp; không cộng thành tổng dòng loại.

Đầu ra `data/processed/cleaned_transactions.csv`: 8 cột gốc + LineAmount, ngày ISO. Khi đọc: `pd.read_csv(path, dtype={'InvoiceNo':'string','StockCode':'string','CustomerID':'string'}, parse_dates=['InvoiceDate'])`. CustomerID trống là null, không phải khách hàng mới. Nhóm Clustering lọc CustomerID notna trước bước RFM; nhóm Association giữ cả hóa đơn thiếu khách và tự xây dựng tập sản phẩm duy nhất theo hóa đơn. Không diễn giải LineAmount là doanh thu ròng sau hoàn trả.

`data/processed/excluded_transactions.csv` là dữ liệu cục bộ đã chuẩn hóa, chứa SourceRow (số dòng CSV tính cả header) và ExclusionReason. Không commit cả hai CSV. Báo cáo kết quả chỉ chứa thống kê tổng hợp; không sao chép dữ liệu giao dịch vào notebook. Số khách theo quốc gia có thể đếm một khách ở nhiều quốc gia.

Chạy notebook với Jupyter hoặc nbclient. Kiểm thử tích hợp dùng chính dataset cục bộ: `python -m unittest discover -s tests -v`. Chạy pipeline trước để kiểm tra round-trip file xuất. Báo cáo `reports/data_processing_results.md` và chín PNG được tái tạo mỗi lần chạy. Cần chạy ở thư mục gốc; tùy chọn CLI `--input`, `--output-dir`, `--encoding` hỗ trợ đường dẫn tương đối.

Các giới hạn: chưa xác minh nguyên nhân mọi giá trị âm/0; chưa phân biệt đầy đủ hàng hóa, voucher và nghiệp vụ thủ công; không có line ID để xác minh dòng trùng; không thể suy ra khách hàng thiếu; nhiều mô tả cho một sản phẩm; kỳ cuối chỉ tới 09/12/2011. Những giới hạn này cần được ghi nhận trong kết quả mô hình sau này.

Kiểm chứng thực tế: pipeline và notebook đã thực thi, 4/4 unittest tích hợp đạt trên CSV gốc. Notebook chỉ lưu kết quả tổng hợp và biểu đồ. Trên môi trường Windows hiện tại, nbclient cần thư mục runtime tạm và biến `JUPYTER_ALLOW_INSECURE_WRITES=true` theo tiến trình do thao tác đặt ACL bị từ chối; không thay đổi cấu hình Jupyter toàn cục. Biến này không cần cho pipeline Python.

Kết quả còn cần lưu ý: 42 hóa đơn có nhiều timestamp, không có hóa đơn nào có nhiều CustomerID đã biết; 217 StockCode có nhiều Description. Pipeline giữ nguyên các quan hệ nguồn. Thống kê tháng đếm hóa đơn trong từng tháng; không mặc định cộng số hóa đơn các kỳ sẽ bằng số hóa đơn toàn tập nếu nguồn có hóa đơn trải qua nhiều kỳ.
