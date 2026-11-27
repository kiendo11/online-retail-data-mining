# Kết quả khai phá luật kết hợp

Nguồn: `results/metrics/association/`. Phương pháp và tham số: [phương pháp khai phá luật](association_methodology.md).

## 1. Cấu hình và kết quả tham chiếu

- 19.773 giỏ hóa đơn, 3.913 mã sản phẩm; giữ cả hóa đơn thiếu CustomerID.
- Support tối thiểu 1%, confidence tối thiểu 50%, lift tối thiểu 1; vế phải một sản phẩm.
- 2.007 tập phổ biến và 882 luật. Ba cài đặt trả cùng tập phổ biến và số đếm ở cả bảy mức support; các mẫu đếm lại đều khớp.
- Phiên bản thư viện, mã băm và cấu hình chi tiết nằm trong `association_summary.json`.

## 2. Thời gian khai phá tập phổ biến

Đơn vị giây; trung vị ba lượt đo, riêng Apriori cổ điển ở 0,3% đo một lượt do vượt ngưỡng dừng lặp 15 giây. Không gồm đọc CSV, dựng giỏ hoặc sinh luật.

| Support | Tập phổ biến | Apriori bitmap | Apriori cổ điển | FP-Growth |
| --- | --- | --- | --- | --- |
| 0.3% | 174563 | 6.82 | 68.91 | 25.09 |
| 0.5% | 17080 | 1.54 | 12.60 | 6.95 |
| 0.75% | 4506 | 0.97 | 6.76 | 4.02 |
| 1% | 2007 | 0.49 | 3.51 | 2.77 |
| 1.5% | 757 | 0.28 | 0.88 | 1.63 |
| 2% | 389 | 0.20 | 0.40 | 0.85 |
| 3% | 142 | 0.16 | 0.12 | 0.36 |

Apriori bitmap có thời gian thấp nhất ở sáu mức; Apriori cổ điển thấp nhất tại 3%. FP-Growth nhanh hơn bản cổ điển ở các mức từ 1% trở xuống. Đây là kết quả của các cài đặt và môi trường đã đo, không phải thứ hạng chung của thuật toán.

## 3. Bộ nhớ đỉnh

Đơn vị MB, đo bằng `tracemalloc` trong lượt riêng; chỉ phản ánh cấp phát Python được theo dõi. Không có phép đo Apriori cổ điển tại 0,3%.

| Support | Apriori bitmap | Apriori cổ điển | FP-Growth |
| --- | --- | --- | --- |
| 0.3% | 288.75 | Chưa đo | 173.15 |
| 0.5% | 43.88 | 166.43 | 148.22 |
| 0.75% | 17.20 | 82.94 | 109.95 |
| 1% | 11.70 | 52.15 | 86.63 |
| 1.5% | 9.30 | 18.51 | 60.50 |
| 2% | 8.80 | 8.42 | 43.52 |
| 3% | 8.56 | 1.37 | 22.36 |

## 4. Độ nhạy và độ ổn định

| Định nghĩa giỏ | Số giỏ | Tập phổ biến | Luật | Jaccard luật so với toàn bộ |
| --- | --- | --- | --- | --- |
| Toàn bộ hóa đơn | 19.773 | 2.007 | 882 | 1,0000 |
| Ít nhất hai sản phẩm | 18.273 | 2.493 | 1.234 | 0,7147 |
| Hóa đơn có CustomerID | 18.402 | 1.041 | 325 | 0,3471 |

- Số luật tăng mạnh khi giảm ngưỡng: tại support 0,3% và confidence 30% có 526.056 luật trước lọc lift. Lưới đầy đủ nằm trong `rule_counts.csv`.
- Mỗi luật tham chiếu có trung vị 103 khách đã biết hỗ trợ; 229/882 luật có hơn nửa số hóa đơn hỗ trợ thiếu CustomerID.
- Hai nửa thời gian gồm 9.886 và 9.887 giỏ, tạo 927 và 2.552 luật; Jaccard khoảng 0,1455. Khoảng 47,68% luật đầu kỳ tiếp tục vượt toàn bộ ngưỡng ở cuối kỳ.
- Lift cao cần được đọc cùng support, số giỏ và số khách; đây chưa phải đánh giá hiệu quả gợi ý ngoài mẫu.

Chi tiết đối chiếu theo khách và thời gian nằm trong `robustness_summary.json`, `rules_customer_support.csv` và `rules_temporal_holdout.csv`. Hình kết quả nằm trong `results/figures/association/`.

## 5. Tái lập

Chạy `python -m src.association.experiments`, sau đó `python -m src.association.robustness` trên dữ liệu sạch. Thứ tự tạo đầu vào và kiểm thử tại [README](../README.md).
