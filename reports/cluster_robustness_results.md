# Độ bền của kết luận với cách chia cụm khác

Báo cáo này được tạo tự động bởi `python -m src.association.cluster_robustness`; mọi số lấy từ `results/metrics/cluster_robustness/`.

## 1. Mục đích và nguyên tắc

Cách chia chính vẫn là K-Means k=2 trên log1p(RFM) của phần Clustering (`log1p_standardized_kmeans_k2`). Các cách chia khác **không phải ứng viên để chọn**; chúng chỉ cho biết kết luận ở
`reports/cluster_contrast_results.md` có còn đúng khi chia khác đi hay không. Mã phân tích (`src/association/cluster_contrast.py`) được chạy lại **nguyên vẹn**, chỉ đổi file nhãn cụm.
Cụm vẫn được đặt tên theo hồ sơ RFM (không theo số nhãn), và phân tích dừng với lỗi nếu hồ sơ mơ hồ.

## 2. Tiêu chí độ bền

Kết luận được coi là bền nếu cả ba điều sau đều đúng:
- **(a)** luật khác biệt rõ (`engaged_higher` hoặc `occasional_higher`) chiếm dưới 5% số luật đủ bằng chứng, và “không khác biệt rõ” là đa số;
- **(b)** trung vị odds ratio của itemset sau phân tầng chỉ còn dưới 50% so với trung vị thô;
- **(c)** số itemset `engaged_higher` sau hiệu chỉnh cơ hội mua không quá 50% so với trước.

Các ngưỡng này được viết trước khi chạy cách chia thay thế, nhưng được chọn **sau khi đã biết kết quả của cách chia chính** (0.5% luật; tỷ số 0.18; tỷ số 0.36), nên chúng là mức bảo thủ chứ không phải tiêu chí độc lập.
Nếu tiêu chí không thỏa, kết luận ghi là nhạy với cách chia; cách chọn chính không đổi.

## 3. Mức đồng thuận với cách chia chính

Dòng `log1p_standardized_kmeans_k2` là phép kiểm tra đối chứng: chạy lại qua đường dẫn của báo cáo này phải trùng 100% với `customer_segments.csv`.

| Cách chia | Số khách | Trùng khớp | ARI | engaged → occasional | occasional → engaged |
|---|---|---|---|---|---|
| log1p_standardized_kmeans_k2 | 4334 | 100.00% | 1.000 | 0 | 0 |
| log1p_standardized_agglomerative_k2 | 4334 | 87.29% | 0.550 | 551 | 0 |

## 4. Kết quả

| Cách chia | Engaged | Occasional | Số tầng | (a) Luật khác biệt rõ | (b) OR trung vị sau/thô | (c) Itemset engaged cao hơn | Đạt a/b/c |
|---|---|---|---|---|---|---|---|
| log1p_standardized_kmeans_k2 | 1662 | 2672 | 20 | 7/1341 (0.5%) | 1.66/8.98 = 0.18 | 121/336 = 0.36 | ✓/✓/✓ |
| log1p_standardized_agglomerative_k2 | 1111 | 3223 | 20 | 133/1564 (8.5%) | 1.75/8.01 = 0.22 | 655/709 = 0.92 | ✗/✓/✗ |

![Tiêu chí bền](../results/figures/cluster_robustness/robustness_criteria.png)

- `log1p_standardized_agglomerative_k2`: không đạt (a), (c), nên kết luận chính **nhạy** với cách chia này (xem bảng).

## 5. Diễn giải

Kết luận ở `reports/cluster_contrast_results.md` **không bền** với 1/1 cách chia thay thế. Đo được: `log1p_standardized_agglomerative_k2`: 551 khách chuyển engaged → occasional, 0 khách chuyển ngược lại. Khi nhóm `engaged` bị thu hẹp thành nhóm cực đoan hơn, số luật khác biệt rõ và số itemset còn “engaged cao hơn” sau hiệu chỉnh cơ hội mua đều tăng mạnh (bảng mục 4). Vì vậy câu “chưa có bằng chứng về khác biệt xu hướng mua kèm” chỉ đúng cho cách chia chính, và **không được phát biểu như một kết luận chung về hai nhóm khách hàng**. Chẩn đoán theo số hóa đơn đã được thực hiện trong [kết quả kiểm soát tần suất mua](cluster_diagnostics_results.md): khi phân tầng thêm theo số hóa đơn, không còn luật khác biệt rõ ở cả hai cách chia trong các cấu hình đã thử. Do Frequency là đặc trưng phân cụm, kết quả này không chứng minh hai nhóm có hành vi mua kèm giống nhau.

## 6. Hạn chế

- Chỉ thử các cách chia hai cụm đã có trong `clustering_assignments.csv`; chưa thử k lớn hơn (cần mã mới cho k cụm).
- Hai cách chia đều dựa trên cùng đặc trưng log1p(RFM), nên không độc lập hoàn toàn.
- Các ngưỡng tiêu chí là lựa chọn phân tích; không có cơ sở lý thuyết cho giá trị cụ thể.
- Mọi hạn chế của `reports/cluster_contrast_results.md` vẫn áp dụng (tương quan, không nhân quả; giỏ theo khách; hiệu chỉnh cơ hội mua liên quan Recency).

## 7. Tái lập

```powershell
python -m src.association.cluster_contrast
python -m src.association.cluster_robustness
```
Môi trường: Python 3.13.7, pandas 2.3.3, numpy 2.5.4.
