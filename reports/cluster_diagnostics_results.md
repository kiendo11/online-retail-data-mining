# Chẩn đoán: tần suất mua (số hóa đơn) có giải thích khác biệt còn lại không?

Báo cáo tự động từ `python -m src.association.cluster_diagnostics`; số liệu trong `results/metrics/cluster_diagnostics/invoice_frequency_diagnostic.csv`.

## 1. Câu hỏi
Phân tích chính chỉ phân tầng theo số mã sản phẩm khác nhau mỗi khách. Khách `engaged` còn mua **nhiều hóa đơn hơn**, nên nếu số hóa đơn ảnh hưởng đến việc có mua một itemset hay không,
phần khác biệt còn lại có thể đến từ tần suất mua chứ không phải từ xu hướng mua kèm. Phân tích dưới đây phân tầng chung theo số mã **và** số hóa đơn (cắt theo phân vị của mọi khách có ID)
và chạy lại đúng phép đối chiếu. Số ô phân tầng (10 × 5) được đặt trước khi chạy; hai cấu hình lân cận chỉ để xem độ nhạy.
Đây là chẩn đoán, không thay đổi phân tích chính.

## 2. Kết quả
Cột “Lệch số hóa đơn trong tầng” là độ lệch trung vị số hóa đơn giữa hai cụm còn lại trong tầng (0 là cân bằng).

| Cách chia | Tầng | Số tầng | Lệch số hóa đơn trong tầng | Hiệu chỉnh cơ hội mua | Itemset engaged cao hơn | Luật khác biệt rõ |
|---|---|---|---|---|---|---|
| kmeans_k2 | breadth only (primary analysis) | 20 | 1.21 | không | 336/1254 | 7/1341 |
| kmeans_k2 | breadth only (primary analysis) | 20 | 1.21 | có | 121/1254 | 6/1336 |
| kmeans_k2 | breadth 10 x invoices 5 | 40 | 0.19 | không | 0/1254 | 0/1341 |
| kmeans_k2 | breadth 10 x invoices 5 | 40 | 0.19 | có | 0/1254 | 0/1336 |
| kmeans_k2 | breadth 20 x invoices 5 | 80 | 0.16 | không | 0/1254 | 0/1341 |
| kmeans_k2 | breadth 20 x invoices 5 | 80 | 0.16 | có | 0/1254 | 0/1336 |
| kmeans_k2 | breadth 10 x invoices 10 | 60 | 0.04 | không | 0/1254 | 0/1341 |
| kmeans_k2 | breadth 10 x invoices 10 | 60 | 0.04 | có | 0/1254 | 0/1336 |
| agglomerative_k2 | breadth only (primary analysis) | 20 | 1.31 | không | 709/1254 | 133/1564 |
| agglomerative_k2 | breadth only (primary analysis) | 20 | 1.31 | có | 655/1254 | 122/1564 |
| agglomerative_k2 | breadth 10 x invoices 5 | 40 | 0.26 | không | 19/1254 | 0/1564 |
| agglomerative_k2 | breadth 10 x invoices 5 | 40 | 0.26 | có | 9/1254 | 0/1564 |
| agglomerative_k2 | breadth 20 x invoices 5 | 80 | 0.28 | không | 12/1254 | 0/1564 |
| agglomerative_k2 | breadth 20 x invoices 5 | 80 | 0.28 | có | 0/1254 | 0/1564 |
| agglomerative_k2 | breadth 10 x invoices 10 | 60 | 0.11 | không | 9/1254 | 0/1564 |
| agglomerative_k2 | breadth 10 x invoices 10 | 60 | 0.11 | có | 5/1254 | 0/1564 |

## 3. Diễn giải
- `log1p_standardized_kmeans_k2`: chỉ phân tầng theo số mã, còn 336/1254 itemset engaged cao hơn và 7/1341 luật khác biệt rõ (chưa hiệu chỉnh cơ hội mua, cùng điều kiện với các cấu hình bên dưới); thêm số hóa đơn vào tầng: itemset engaged cao hơn 0, luật khác biệt rõ 0 qua 3 cấu hình tầng; độ lệch số hóa đơn trong tầng giảm từ 1.21 xuống 0.04 đến 0.19.
- `log1p_standardized_agglomerative_k2`: chỉ phân tầng theo số mã, còn 709/1254 itemset engaged cao hơn và 133/1564 luật khác biệt rõ (chưa hiệu chỉnh cơ hội mua, cùng điều kiện với các cấu hình bên dưới); thêm số hóa đơn vào tầng: itemset engaged cao hơn 9 đến 19, luật khác biệt rõ 0 qua 3 cấu hình tầng; độ lệch số hóa đơn trong tầng giảm từ 1.31 xuống 0.11 đến 0.28.

Như vậy phần khác biệt itemset còn lại ở phân tích chính, và sự nhạy cảm với cách chia ở báo cáo độ bền, gần như hoàn toàn đi kèm với tần suất mua: phân tầng chỉ theo số mã để lại độ lệch số hóa đơn lớn giữa hai cụm. Điều này **không** chứng minh hai cụm có xu hướng mua kèm giống nhau; xem hạn chế bên dưới.

## 4. Hạn chế
- **Số hóa đơn gần như chính là đặc trưng Frequency dùng để phân cụm.** Khi so các khách có cùng số hóa đơn, phần khác biệt còn lại chỉ có thể đến từ Recency, Monetary và hành vi khác, nên việc “khác biệt biến mất” một phần là hệ quả của cách phân cụm, không chỉ là bằng chứng về hành vi mua kèm.
- Số hóa đơn và số mã khác nhau tương quan mạnh nên các tầng chung có thể thưa; tầng thiếu một trong hai cụm không đóng góp vào ước lượng.
- Chưa kiểm soát giá trị mua và thời gian hoạt động; hiệu chỉnh cơ hội mua dùng lần mua cuối, liên quan đến Recency.
- Mô tả tương quan trong dữ liệu quan sát, không phải quan hệ nhân quả.
