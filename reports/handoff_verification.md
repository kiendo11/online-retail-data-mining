# Kiểm tra khả năng bàn giao Retail Lens

Ngày kiểm tra: **15/11/2026**.

## Cách kiểm tra

Tạo một thư mục sạch từ các tệp đã được Git theo dõi và các thay đổi chuẩn bị commit, cùng một môi trường Python mới độc lập. Không sao chép môi trường ảo cũ, dữ liệu đã xử lý, script trong `.review/` hoặc các kết quả Evaluation đang thay đổi cục bộ. Đầu vào riêng duy nhất được cung cấp là CSV gốc thực tế tại `data/raw/Online_Retail.csv`.

Hai CSV nhãn khách hàng trong `results/metrics/cluster_robustness/*/segments.csv` được loại khỏi bản đóng gói ban đầu; pipeline đã tự tạo lại chúng. Trong bản bàn giao, các tệp này được bỏ theo dõi và thêm vào ignore, nhưng vẫn giữ trên máy.

## Kết quả thực tế

| Nội dung | Kết quả |
|---|---|
| Môi trường | Python 3.12.10, Windows 64-bit; cài mới từ bộ requirements |
| Phụ thuộc | `pip check` đạt; import các thư viện runtime thành công |
| Pipeline | Đã thực thi đủ 14 bước trong `src.pipeline` |
| Dữ liệu sạch | 522.571 dòng; 19.773 hóa đơn; 4.334 khách hàng có định danh |
| Phân cụm | 28/28 cấu hình khớp khi Evaluation tái tạo |
| Tập phổ biến | Ba cách cài đặt khớp ở cả bảy ngưỡng support |
| Audit | 71/71 điều kiện đạt |
| Evaluation | `verified`; 24/24 tests Evaluation đạt; không có cảnh báo provenance |
| Toàn bộ tests | 104 tests đạt, không có lỗi, thất bại hoặc skip |
| Notebook | 5/5 notebook, tổng 41 code cells thực thi thành công |
| Dashboard | Kiểm tra trình duyệt đủ bốn trang; SVG cục bộ; mobile 390px không tràn ngang |
| Định dạng | Ruff format/check đạt cho 48 tệp Python |
| Logic cũ | Đối chiếu AST với bản Git: thuật toán không đổi; module báo cáo chỉ đổi tên hiển thị nhóm |

Lượt đầu của bước Evaluation gặp lỗi quyền thư mục Temp do sandbox của công cụ kiểm tra; ba bước tính toán đã đạt nhưng sáu test dùng Temp không chạy được. Đã chạy lại riêng Evaluation ngoài sandbox, sau đó chạy toàn bộ 104 tests thành công. Không bỏ qua kiểm thử hoặc thay số liệu để đạt.

Các notebook đã thực thi: `01_data_processing.ipynb`, `02_association_rules.ipynb`, `02_clustering.ipynb`, `03_cluster_association.ipynb`, `05_evaluation.ipynb`. Các bản notebook sau thực thi và log chi tiết giữ cục bộ để không đưa dữ liệu từng khách hoặc đường dẫn máy kiểm tra lên Git.

## Điều kiện để người clone chạy được

1. Checkout branch/commit có phần bàn giao này, hoặc clone main sau khi PR được merge.
2. Dùng Python 3.12 và môi trường mới, cài `requirements-dashboard-lock.txt`.
3. Tải đúng CSV gốc từ Kaggle và đặt đúng đường dẫn.
4. Chạy `python -m src.pipeline`, sau đó mở dashboard hoặc chạy các notebook bằng cùng môi trường.

Các bảng tổng hợp trên Git đủ để xem phần lớn dashboard ngay sau cài đặt. Tra cứu từng khách cần dữ liệu cục bộ được tạo lại. Việc không đóng gói CSV gốc, dữ liệu đã xử lý và nhãn từng khách là có chủ ý, không phải thiếu mã nguồn.

Thời gian benchmark có thể khác giữa các máy. Kết quả này xác nhận môi trường Windows/Python 3.12 đã kiểm tra; không xác nhận mọi hệ điều hành hoặc phiên bản Python khác.
