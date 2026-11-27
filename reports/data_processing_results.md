# Kết quả tiền xử lý dữ liệu

Nguồn: `results/metrics/data_profile.json`, `cleaning_audit.csv` và các hình trong `results/figures/`. Quy tắc làm sạch: [phương pháp tiền xử lý](data_processing_methodology.md).

## 1. Quy mô dữ liệu

| Thành phần | Gốc | Sau làm sạch |
| --- | --- | --- |
| Dòng dữ liệu | 541,909 | 522,571 |
| Cột | 8 | 9 |
| Hóa đơn | 25,900 | 19,773 |
| Mã sản phẩm | 4,070 | 3,913 |
| Khách có định danh | 4,372 | 4,334 |
| Dòng trùng hoàn toàn | 5,268 | 0 |

Kỳ quan sát: 2010-12-01 08:26:00 đến 2011-12-09 12:50:00. Dữ liệu gốc thiếu CustomerID ở 135,080 dòng và Description ở 1,454 dòng. Sau làm sạch còn 131,418 dòng thiếu CustomerID; các dòng này vẫn được giữ cho khai phá luật toàn cục.

## 2. Nhật ký làm sạch

| Bước | Trước | Loại | Còn lại |
| --- | --- | --- | --- |
| exact_duplicate | 541,909 | 5,268 | 536,641 |
| invalid_required_fields | 536,641 | 0 | 536,641 |
| cancellation_invoice | 536,641 | 9,251 | 527,390 |
| nonpositive_quantity | 527,390 | 1,336 | 526,054 |
| nonpositive_price | 526,054 | 1,176 | 524,878 |
| non_product_code | 524,878 | 2,307 | 522,571 |

Mỗi dòng chỉ nhận lý do loại đầu tiên. Tệp sạch gồm tám cột gốc và `LineAmount`; không cắt ngọn ngoại lệ. Monetary là giá trị mua hàng chưa trừ hoàn trả.

## 3. Quan sát chính

- Tháng có nhiều hóa đơn nhất: 11/2011, với 2.751 hóa đơn. Tháng 12/2011 chỉ có dữ liệu đến ngày 9.
- Giỏ hàng có trung vị 15 mã sản phẩm, tối đa 1.109 mã; trung vị giá trị giỏ là 302,20.
- Sản phẩm 23843 có tổng Quantity cao nhất, 80.995 đơn vị. Xếp hạng số lượng không tương đương support theo giỏ.
- Có 42 hóa đơn có nhiều thời điểm, không có hóa đơn có nhiều CustomerID đã biết; 217 mã sản phẩm có nhiều mô tả.
- Các cờ bất thường có thể chồng lấp, không cộng thành số dòng bị loại.

## 4. Đầu ra và tái lập

Chạy `python -m src.data.preprocessing` để tạo `data/processed/cleaned_transactions.csv`, dữ liệu bị loại, báo cáo và chín hình EDA. Không đưa CSV giao dịch lên Git. Phiên bản môi trường và mã băm nằm trong `results/metrics/data_profile.json`; hướng dẫn cài đặt và kiểm thử tại [README](../README.md).
