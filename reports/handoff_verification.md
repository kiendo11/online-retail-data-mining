# Kiểm chứng và điều kiện bàn giao

## 1. Phạm vi bằng chứng

Lượt kiểm tra pipeline ngày 15/11/2026 dùng Windows 64-bit, Python 3.12.10 và môi trường mới. Bản kiểm tra lấy từ các tệp Git cùng thay đổi chuẩn bị bàn giao, chỉ bổ sung CSV gốc; không sao chép môi trường ảo hoặc dữ liệu đã xử lý. Các kết quả dưới đây thuộc lượt đó, không tự xác nhận mọi thay đổi sau này đã được kiểm tra lại toàn bộ pipeline.

## 2. Kết quả đã ghi nhận

| Nội dung | Kết quả |
| --- | --- |
| Pipeline | Hoàn tất 14 bước trong `src.pipeline` |
| Dữ liệu sạch | 522.571 dòng, 19.773 hóa đơn, 4.334 khách có định danh |
| Phân cụm | 28/28 cấu hình khớp khi tái tạo |
| Khai phá tập phổ biến | Ba cài đặt khớp ở bảy ngưỡng support |
| Audit và Evaluation | 71/71 điều kiện, 24 kiểm thử; trạng thái `verified` |
| Bộ kiểm thử tại lượt bàn giao | 104 kiểm thử đạt, không bỏ qua |
| Notebook | 5 notebook, 41 ô mã thực thi |

Các sửa đổi UI cuối tháng 11 được kiểm tra riêng bằng 12 kiểm thử dashboard và kiểm tra trình duyệt. Không dùng con số 104 để mô tả một lượt chạy lại toàn bộ sau các sửa đổi này. Log kiểm tra giữ cục bộ.

## 3. Điều kiện chạy từ bản clone

1. Dùng Python 3.12, tạo môi trường mới và cài `requirements-dashboard-lock.txt`.
2. Để xem dashboard với kết quả tổng hợp đã lưu, chạy `python -m streamlit run app.py`. Danh mục `results/metrics/product_names.csv` được cung cấp sẵn; không cần tạo lại trước khi mở UI.
3. Để tái lập toàn bộ pipeline hoặc tra cứu từng khách, tải Online Retail từ Kaggle, đặt tại `data/raw/Online_Retail.csv`, rồi chạy `python -m src.pipeline`.
4. Khi dữ liệu sạch thay đổi, chạy `python -m src.dashboard.catalog` để cập nhật danh mục tên sản phẩm. Notebook và kiểm thử chạy theo [README](../README.md).

Dữ liệu giao dịch và nhãn từng khách phải được tạo cục bộ, không đưa lên Git. Thời gian đo phụ thuộc máy và môi trường; bằng chứng Windows/Python 3.12 không xác nhận mọi hệ điều hành hoặc phiên bản khác.
