# Clustering + Association Rule Mining: luật kết hợp theo cụm khách hàng

*Tài liệu này được sinh tự động bởi `src/association/cluster_report.py` từ các file trong `results/metrics/cluster_association/`. Mọi số liệu là kết quả đo thực tế của lần chạy đã ghi; không có số nhập tay.*

## 1. Dữ liệu, tham số và cách ghép

- Giao dịch: `data/processed/cleaned_transactions.csv` (giỏ = `InvoiceNo`, item = `StockCode`, mỗi mã một lần trong giỏ, bỏ qua `Quantity`).
- Cụm khách hàng: `customer_segments.csv` của Kiên Nguyễn (K-Means k=2 trên log1p(RFM), seed 42). Ghép **many-to-one theo `CustomerID`** (đọc dạng string), không theo thứ tự dòng.
  Hóa đơn không có `CustomerID` (1,371 hóa đơn) không có nhãn cụm và **không được gán vào cụm nào**; chúng chỉ nằm trong nhóm `all`.
- Tên cụm được đặt theo hồ sơ RFM (cụm có median Recency thấp nhất và Frequency cao nhất là `engaged`), không theo số nhãn 0/1 vì nhãn có thể hoán đổi khi huấn luyện lại.
- Thuật toán: Apriori (bitmap) đã kiểm chứng ở phần ARM; tham số tham chiếu `min_support` = 1%, `min_confidence` = 0.5, lift ≥ 1.0, vế phải một item.

| segment | original_cluster | customers | customer_share | Recency_median | Frequency_median | Monetary_median | monetary_share |
|---|---|---|---|---|---|---|---|
| engaged | 1 | 1662 | 38.35% | 17 | 6 | 2041.3 | 84.93% |
| occasional | 0 | 2672 | 61.65% | 97 | 1 | 356.9 | 15.07% |

## 2. Mẫu số: số giỏ hàng của từng nhóm

![Mẫu số](../results/figures/cluster_association/cluster_denominators.png)

| group | invoices | customers | invoices_without_id | basket_size_mean | basket_size_median | min_count_relative | itemsets_relative | rules_relative | relative_support_of_absolute_floor | itemsets_absolute | rules_absolute |
|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 19773 | 4334 | 1371 | 26.2 | 15 | 198 | 2007 | 882 | 0.94% | 2423 | 1188 |
| known_id | 18402 | 4334 | 0 | 21.0 | 15 | 185 | 1041 | 325 | 1.01% | 1041 | 325 |
| engaged | 13964 | 1662 | 0 | 21.5 | 15 | 140 | 1278 | 567 | 1.32% | 726 | 220 |
| occasional | 4438 | 2672 | 0 | 19.2 | 14 | 45 | 723 | 94 | 4.17% | 17 | 0 |

- `engaged` có 13,964 hóa đơn, `occasional` có 4,438 hóa đơn: `occasional` chiếm 62% số khách nhưng chỉ 24% số hóa đơn có ID.
- Cùng `min_support` 1% nghĩa là ngưỡng **140 hóa đơn** ở `engaged` nhưng chỉ **45 hóa đơn** ở `occasional`. Vì vậy support của hai cụm chỉ so sánh được khi nêu mẫu số (cột `n_baskets_*` trong `rule_comparison.csv`).
- Chế độ ngưỡng tuyệt đối (185 hóa đơn cho mọi nhóm, bằng ngưỡng của nhóm có ID): số luật = all 1188, known_id 325, engaged 220, occasional 0. Tức ở ngưỡng bằng chứng tuyệt đối này `occasional` không còn luật nào (chỉ 17 itemset), và ngưỡng tương đương 4.2% support trong cụm đó.

## 3. Luật theo từng cụm

- `engaged`: 1,278 itemset thường xuyên, **567 luật**.
- `occasional`: 723 itemset thường xuyên, **94 luật**.
- Số luật không tỉ lệ với số giỏ: một nhóm khách chọn **ngẫu nhiên** có cùng cỡ với `occasional` (~4,442 hóa đơn) cho 289 đến 648 luật trong 5 lần thử, nhiều hơn 94 luật của `occasional`.
  Số luật ở ngưỡng cố định rất nhạy với thành phần khách trong mẫu (xem mục 6), nên **không nên đọc số luật tuyệt đối như một đặc điểm ổn định của cụm**.

![Support và lift](../results/figures/cluster_association/cluster_support_lift.png)

### Các luật phổ biến nhất (theo số hóa đơn, không theo lift)

**engaged**

| Vế trái | Vế phải | Hóa đơn | Support | Confidence | Lift | Số khách |
|---|---|---|---|---|---|---|
| JUMBO BAG PINK POLKADOT | JUMBO BAG RED RETROSPOT | 477 | 3.42% | 0.64 | 6.6 | 194 |
| ALARM CLOCK BAKELIKE GREEN | ALARM CLOCK BAKELIKE RED | 476 | 3.41% | 0.68 | 12.6 | 196 |
| ALARM CLOCK BAKELIKE RED | ALARM CLOCK BAKELIKE GREEN | 476 | 3.41% | 0.63 | 12.6 | 196 |
| LUNCH BAG SUKI DESIGN | LUNCH BAG RED RETROSPOT | 455 | 3.26% | 0.51 | 6.4 | 192 |
| LUNCH BAG  BLACK SKULL. | LUNCH BAG RED RETROSPOT | 453 | 3.24% | 0.50 | 6.3 | 197 |
| LUNCH BAG PINK POLKADOT | LUNCH BAG RED RETROSPOT | 452 | 3.24% | 0.58 | 7.3 | 194 |
| GREEN REGENCY TEACUP AND SAUCER | ROSES REGENCY TEACUP AND SAUCER | 422 | 3.02% | 0.80 | 18.1 | 204 |
| ROSES REGENCY TEACUP AND SAUCER | GREEN REGENCY TEACUP AND SAUCER | 422 | 3.02% | 0.69 | 18.1 | 204 |

**occasional**

| Vế trái | Vế phải | Hóa đơn | Support | Confidence | Lift | Số khách |
|---|---|---|---|---|---|---|
| GREEN REGENCY TEACUP AND SAUCER | ROSES REGENCY TEACUP AND SAUCER | 119 | 2.68% | 0.73 | 19.3 | 107 |
| ROSES REGENCY TEACUP AND SAUCER | GREEN REGENCY TEACUP AND SAUCER | 119 | 2.68% | 0.71 | 19.3 | 107 |
| PINK REGENCY TEACUP AND SAUCER | GREEN REGENCY TEACUP AND SAUCER | 108 | 2.43% | 0.89 | 24.1 | 101 |
| GREEN REGENCY TEACUP AND SAUCER | PINK REGENCY TEACUP AND SAUCER | 108 | 2.43% | 0.66 | 24.1 | 101 |
| RED HANGING HEART T-LIGHT HOLDER | WHITE HANGING HEART T-LIGHT HOLDER | 98 | 2.21% | 0.71 | 6.7 | 89 |
| ROSES REGENCY TEACUP AND SAUCER | REGENCY CAKESTAND 3 TIER | 96 | 2.16% | 0.57 | 6.1 | 90 |
| PINK REGENCY TEACUP AND SAUCER | ROSES REGENCY TEACUP AND SAUCER | 92 | 2.07% | 0.75 | 19.9 | 85 |
| ROSES REGENCY TEACUP AND SAUCER | PINK REGENCY TEACUP AND SAUCER | 92 | 2.07% | 0.55 | 19.9 | 85 |

Lift cao không đủ để kết luận luật hữu ích khi support thấp: luật có count thấp thường có lift dao động mạnh. Cột `Số khách` cho biết số khách phân biệt đứng sau luật (trong cụm có 1,662 khách `engaged`, 2,672 khách `occasional`).
Số khách tối thiểu đứng sau một luật: `engaged` 64, `occasional` 37; số hóa đơn trên mỗi khách đứng sau luật có trung vị 1.87 (`engaged`) và 1.06 (`occasional`).

## 4. So sánh giữa các cụm

![Tập luật](../results/figures/cluster_association/cluster_rule_sets.png)

- Hợp của hai cụm: **583 luật**; chỉ `engaged` 489, chỉ `occasional` 16, **cả hai 78**. Jaccard tập luật = **0.134**, Jaccard tập itemset = **0.475**.
- **“Chỉ ở một cụm” chủ yếu là “dưới ngưỡng ở cụm kia”, không phải “không tồn tại”.** Trong 489 luật chỉ có ở `engaged`, 468 luật (96%) có số hóa đơn ở `occasional` thấp hơn ngưỡng 45;
  số luật có itemset đủ phổ biến nhưng bị lọc theo confidence hoặc lift là 21; số luật hoàn toàn không xuất hiện: 0.
  Với 16 luật chỉ có ở `occasional`: 9 dưới ngưỡng, 7 itemset phổ biến nhưng bị lọc, 0 không xuất hiện ở `engaged`.
  Vì cỡ mẫu `occasional` nhỏ hơn nhiều, các luật “đặc trưng cho engaged” có thể một phần chỉ phản ánh khả năng phát hiện, không chỉ là khác biệt hành vi.
- Với các luật “đủ phổ biến nhưng bị lọc”, confidence ở cụm kia nằm sát ngưỡng 0.5: trung vị 0.46, 93% trong khoảng [0.4; 0.5) (28 luật gồm cả hai chiều); nhiều luật “đặc trưng” như vậy chỉ là chênh lệch nhỏ quanh một ngưỡng cắt cố định.

**Luật chỉ có ở engaged (nhiều hóa đơn nhất)**

| Vế trái | Vế phải | Support engaged | Lift engaged | Hóa đơn occasional | Support occasional | Lift occasional | Trạng thái ở occasional |
|---|---|---|---|---|---|---|---|
| ALARM CLOCK BAKELIKE RED | ALARM CLOCK BAKELIKE GREEN | 3.41% | 12.6 | 54 | 1.22% | 21.5 | frequent_but_rule_filtered |
| LUNCH BAG SUKI DESIGN | LUNCH BAG RED RETROSPOT | 3.26% | 6.4 | 64 | 1.44% | 11.0 | frequent_but_rule_filtered |
| LUNCH BAG  BLACK SKULL. | LUNCH BAG RED RETROSPOT | 3.24% | 6.3 | 64 | 1.44% | 10.9 | frequent_but_rule_filtered |
| LUNCH BAG PINK POLKADOT | LUNCH BAG RED RETROSPOT | 3.24% | 7.3 | 71 | 1.60% | 11.8 | frequent_but_rule_filtered |
| WOODEN PICTURE FRAME WHITE FINISH | WOODEN FRAME ANTIQUE WHITE | 2.91% | 11.0 | 62 | 1.40% | 17.9 | frequent_but_rule_filtered |
| LUNCH BAG PINK POLKADOT | LUNCH BAG  BLACK SKULL. | 2.89% | 8.0 | 60 | 1.35% | 11.5 | frequent_but_rule_filtered |

**Luật chỉ có ở occasional (nhiều hóa đơn nhất)**

| Vế trái | Vế phải | Support occasional | Lift occasional | Hóa đơn engaged | Support engaged | Lift engaged | Trạng thái ở engaged |
|---|---|---|---|---|---|---|---|
| LUNCH BAG PINK POLKADOT | LUNCH BAG CARS BLUE | 1.80% | 13.0 | 347 | 2.48% | 7.9 | frequent_but_rule_filtered |
| SET OF 6 SPICE TINS PANTRY DESIGN | SET OF 3 CAKE TINS PANTRY DESIGN | 1.62% | 8.7 | 226 | 1.62% | 7.0 | frequent_but_rule_filtered |
| SMALL WHITE HEART OF WICKER | LARGE WHITE HEART OF WICKER | 1.44% | 17.9 | 217 | 1.55% | 17.3 | frequent_but_rule_filtered |
| PACK OF 60 DINOSAUR CAKE CASES | PACK OF 72 RETROSPOT CAKE CASES | 1.33% | 11.2 | 208 | 1.49% | 8.5 | frequent_but_rule_filtered |
| SET OF 3 BUTTERFLY COOKIE CUTTERS | SET OF 3 HEART COOKIE CUTTERS | 1.31% | 17.5 | 185 | 1.32% | 17.2 | frequent_but_rule_filtered |
| SET OF 12 MINI LOAF BAKING CASES | SET OF 6 SNACK LOAF BAKING CASES | 1.28% | 30.8 | 136 | 0.97% | 35.1 | infrequent |

### Luật có ở cả hai cụm

![Luật chung](../results/figures/cluster_association/cluster_shared_rules.png)

- Trung vị chênh lệch confidence (engaged − occasional) trên 78 luật chung: +0.010; trung vị chênh lệch lift: -0.88.
- Khoảng tin cậy 95% bootstrap theo khách (tái chọn cả khách, 200 lần) của chênh lệch **loại trừ 0** ở 5/78 luật với confidence và 18/78 luật với lift.
  Phần lớn luật chung do đó có confidence **không khác biệt rõ ràng** giữa hai cụm sau khi tính nhiễu mẫu.

## 5. So sánh với luật toàn cục

Chênh lệch giữa luật cụm và luật toàn cục gồm **hai nguồn**: (i) bỏ hóa đơn không ID, (ii) tách theo cụm. Hai nguồn được tách bằng baseline `known_id` (cùng tập hóa đơn với hai cụm):

| left | right | kind | left_size | right_size | shared | jaccard |
|---|---|---|---|---|---|---|
| engaged | occasional | rules | 567 | 94 | 78 | 0.134 |
| engaged | occasional | itemsets | 1278 | 723 | 644 | 0.475 |
| engaged | known_id | rules | 567 | 325 | 321 | 0.562 |
| engaged | known_id | itemsets | 1278 | 1041 | 1031 | 0.800 |
| occasional | known_id | rules | 94 | 325 | 81 | 0.240 |
| occasional | known_id | itemsets | 723 | 1041 | 654 | 0.589 |
| known_id | all | rules | 325 | 882 | 311 | 0.347 |
| known_id | all | itemsets | 1041 | 2007 | 1039 | 0.517 |
| engaged | all | rules | 567 | 882 | 453 | 0.455 |
| engaged | all | itemsets | 1278 | 2007 | 1215 | 0.587 |
| occasional | all | rules | 94 | 882 | 85 | 0.095 |
| occasional | all | itemsets | 723 | 2007 | 695 | 0.342 |

- `known_id` vs `all` (chỉ do bỏ hóa đơn không ID): Jaccard luật = 0.347, itemset = 0.517.
- `engaged` vs `known_id`: 0.562; `occasional` vs `known_id`: 0.240. `engaged` chiếm 76% số hóa đơn có ID, và 321/325 luật của `known_id` cũng là luật của `engaged`; luật toàn cục có ID vì vậy chủ yếu phản ánh `engaged`.
- So sánh trực tiếp luật cụm với luật `all` pha trộn cả hai nguồn; nên dùng `known_id` làm baseline công bằng.

## 6. Mốc ngẫu nhiên: cụm có tạo khác biệt vượt nhiễu không?

Mốc: chia cùng tập hóa đơn có ID thành hai nhóm khách **ngẫu nhiên** có số hóa đơn bằng hai cụm (5 hạt giống, chia theo khách để giữ nguyên cấu trúc nhiều hóa đơn/khách).

![Jaccard](../results/figures/cluster_association/cluster_jaccard_vs_random.png)

| seed | small_invoices | large_invoices | small_rules | large_rules | shared_rules | rule_jaccard | itemset_jaccard |
|---|---|---|---|---|---|---|---|
| 0 | 4438 | 13964 | 388 | 346 | 237 | 0.477 | 0.714 |
| 1 | 4447 | 13955 | 593 | 346 | 188 | 0.250 | 0.615 |
| 2 | 4446 | 13956 | 289 | 406 | 186 | 0.365 | 0.685 |
| 3 | 4442 | 13960 | 648 | 328 | 238 | 0.322 | 0.650 |
| 4 | 4441 | 13961 | 360 | 390 | 178 | 0.311 | 0.626 |

- Jaccard luật: cụm thật 0.134; ngẫu nhiên 0.250 đến 0.477 (trung bình 0.345). Cụm thật thấp hơn mọi lần chia ngẫu nhiên.
- Jaccard itemset: cụm thật 0.475; ngẫu nhiên 0.615 đến 0.714. Cụm thật thấp hơn mọi lần chia ngẫu nhiên.
- Mốc ngẫu nhiên cũng dao động mạnh (số luật mỗi nhóm 289 đến 648), do ngưỡng 1% nằm sát nhiều itemset. Chỉ 5 hạt giống nên đây là mốc tham chiếu, không phải kiểm định thống kê.

## 7. Nhận xét

1. Tập luật của hai cụm giống nhau ít hơn mọi lần chia ngẫu nhiên cùng cỡ (mục 6), nên cách chia theo RFM có liên hệ với khác biệt về tổ hợp sản phẩm; bằng chứng chỉ là 5 lần chia ngẫu nhiên và một cấu hình ngưỡng.
2. Phần lớn “luật đặc trưng” là luật dưới ngưỡng ở cụm kia (468/489 luật chỉ có ở `engaged`) hoặc sát ngưỡng confidence (mục 4), không phải tổ hợp biến mất. Chỉ nên gọi một luật là đặc trưng cho cụm khi cả confidence/lift lẫn count khác biệt vượt khoảng tin cậy.
3. Với 78 luật có ở cả hai cụm, khoảng tin cậy của chênh lệch confidence loại trừ 0 ở 5/78 luật và của chênh lệch lift ở 18/78 luật (mục 4). Lift nhạy với tần suất của mặt hàng ở vế phải trong từng cụm, nên khác biệt lift cần đọc cùng count.
4. Đây là mô tả tương quan trong dữ liệu quan sát, không suy ra quan hệ nhân quả hay hiệu quả gợi ý sản phẩm.

## 8. Hạn chế

- Chỉ hai cụm, cụm thô; theo báo cáo clustering của Kiên Nguyễn, Silhouette khoảng 0,43 và ranh giới cụm không duy nhất (Agglomerative đồng thuận 87,29% khách).
- Nhãn cụm tính trên toàn kỳ quan sát nên không dùng được để dự đoán tương lai; phần này chỉ mô tả.
- 1,371 hóa đơn không ID bị loại khỏi phân tích theo cụm; đã đo ảnh hưởng ở mục 5.
- Một cấu hình tham chiếu (1%, 0,5, lift ≥ 1, vế phải một item); kết quả ở ngưỡng khác chưa được khảo sát theo cụm.
- Bootstrap theo khách chỉ phản ánh nhiễu lấy mẫu, không phản ánh ổn định theo thời gian; chưa kiểm tra ổn định theo thời gian cho luật theo cụm.
- Đánh giá khả năng gợi ý sản phẩm không thuộc phạm vi phần này (mục 8 AGENTS.md).
- So sánh ở mức hóa đơn bị ngưỡng chi phối; phân tích không phụ thuộc ngưỡng trên giỏ theo khách, có kiểm soát khối lượng mua và cơ hội mua, ở `reports/cluster_contrast_results.md`.

## 9. Tái lập

```powershell
python -m src.association.cluster_arm      # khai phá, so sánh, bootstrap, mốc ngẫu nhiên
python -m src.association.cluster_report   # biểu đồ và báo cáo này
python -m unittest discover -s tests -v
```

Tham số: `min_support` 0.01, `min_confidence` 0.5, `min_lift` 1.0, bootstrap 200 lần (seed 0), 5 hạt giống chia ngẫu nhiên. Môi trường: Python 3.13.7, pandas 2.3.3, numpy 2.5.4.
