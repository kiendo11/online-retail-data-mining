# So sánh phân khúc trên giỏ theo khách hàng

*Tài liệu được sinh tự động bởi `src/association/cluster_contrast_report.py` từ `results/metrics/cluster_contrast/`. Mọi số liệu là kết quả đo thực tế của lần chạy đã ghi.*

## 1. Vì sao cần phân tích này

[Phân tích theo hóa đơn](cluster_association_results.md) so sánh **tập luật vượt ngưỡng** của hai cụm. Kết quả bị ngưỡng chi phối: phần lớn luật “chỉ có ở một cụm” chỉ là dưới ngưỡng ở cụm kia.
Mỗi itemset và luật trong tập ứng viên được đo ở cả hai cụm, kể cả khi không đạt ngưỡng riêng của một cụm. Tập ứng viên vẫn được chọn bằng ngưỡng support trên dữ liệu khách gộp chung; các phép so sánh có thêm phân tầng và hiệu chỉnh cơ hội mua.

## 2. Thiết kế

- **Đơn vị: giỏ theo khách** (mỗi khách = tập mọi `StockCode` đã mua), 1,662 khách `engaged` và 2,672 khách `occasional`. Mỗi khách thuộc một cụm; tính độc lập giữa các quan sát vẫn là giả định khi diễn giải kiểm định.
  Đây **không phải** định nghĩa giao dịch của các phần trước (hóa đơn), nên kết quả không so trực tiếp được về support.
- **Tập đối tượng:** itemset độ dài 2 đến 3 phổ biến ở support khách ≥ 3% trên **toàn bộ khách có ID gộp chung** (không thiên về cụm nào), sau đó đo ở cả hai cụm. 1,254 itemset và 1,572 luật (confidence ≥ 0.5, lift ≥ 1.0, vế phải một item).
- **Chỉ số cho itemset:** tỷ lệ khách trong từng cụm có itemset và odds ratio. **Cho luật A ⇒ B:** trong số khách đã mua A, tỷ lệ mua thêm B (P(B | A)) ở từng cụm và odds ratio giữa hai cụm.
- **Kiểm soát nhiễu 1, khối lượng mua:** khách `engaged` mua nhiều mã hơn hẳn (mục 3), nên mọi itemset sẽ “phổ biến hơn” ở họ. Khách được chia thành tầng theo số mã khác nhau và hai cụm chỉ so sánh trong cùng tầng (ước lượng Mantel–Haenszel, kiểm định Cochran–Mantel–Haenszel, khoảng tin cậy Robins–Breslow–Greenland).
- **Kiểm soát nhiễu 2, cơ hội mua:** `occasional` là nhóm đã lâu không mua, nên nhiều khách đã ngừng mua **trước khi** một mặt hàng ra mắt (mục 5). Phân tích hiệu chỉnh chỉ giữ những khách còn hoạt động từ ngày mặt hàng mới nhất trong itemset bắt đầu bán.
- **Phân loại:** `engaged cao hơn` / `occasional cao hơn` khi q (Benjamini–Hochberg, trên từng nhóm itemset hoặc luật) < 0.05, khoảng tin cậy của odds ratio loại trừ 1 và odds ratio ≥ 1.5 (hoặc ≤ 1/1.5); `không đủ bằng chứng` khi một cụm có ít hơn 30 khách trong tập khách có A; còn lại là `không khác biệt rõ`.
  Ngưỡng odds ratio 1.5 và α = 0.05 là lựa chọn của người phân tích, đặt trong mã trước khi chạy lần đầu; dung sai cân bằng và hiệu chỉnh cơ hội mua thì không (xem mục 3).

## 3. Nhiễu do khối lượng mua và cách chọn số tầng

![Số mã và cân bằng](../results/figures/cluster_contrast/contrast_breadth.png)

Số mã khác nhau mỗi khách: `engaged` trung vị 86 (phân vị 10 đến 90: 26 đến 226), `occasional` trung vị 22 (5 đến 66).
Hai cụm vẫn chồng lấn đủ để so trong cùng tầng.

Số tầng được chọn **theo độ cân bằng của số mã**, không theo số luật hay itemset được xếp khác biệt: số tầng nhỏ nhất trong [5, 10, 20, 40, 80] làm độ lệch trung vị còn lại trong tầng ≤ 0.05. Với 5 tầng độ lệch còn 0.128; được chọn **20 tầng** (độ lệch 0.017).
**Minh bạch về thứ tự thực hiện:** bản chạy đầu dùng 5 tầng; sau khi thấy ở tầng trên cùng `engaged` vẫn có trung vị số mã cao hơn hẳn, tiêu chí cân bằng này và dung sai 0.05 mới được đặt ra (dung sai là lựa chọn của người phân tích). Hiệu chỉnh cơ hội mua (mục 5) cũng được thêm sau khi thấy các itemset dòng PAISLEY PARK có chênh lệch lớn nhất. Hai bước này vì vậy không phải thiết kế định trước.
Chọn số tầng quá ít để lại nhiễu: ở 10 tầng số itemset được xếp “engaged cao hơn” là 562, so với 336 ở 20 tầng.

| strata_requested | strata_used | balance_gap |
|---|---|---|
| 5 | 5 | 0.1277 |
| 10 | 10 | 0.0596 |
| 20 | 20 | 0.0169 |
| 40 | 40 | 0.0289 |
| 80 | 74 | 0.0058 |

## 4. Kết quả

![Các bước kiểm soát nhiễu](../results/figures/cluster_contrast/contrast_ladder.png)

| | Itemset (1,254) | Luật (1,572) |
|---|---:|---:|
| Odds ratio thô ≥ 1.5 (không kiểm định) | 1254 (100.0%) | 1404 (89.3%) |
| `engaged` cao hơn, sau phân tầng theo số mã | 336 (26.8%) | 7 (0.4%) |
| `occasional` cao hơn, sau phân tầng theo số mã | 4 | 0 |
| không khác biệt rõ | 914 | 1334 |
| không đủ bằng chứng | 0 | 231 |
| `engaged` cao hơn, thêm hiệu chỉnh cơ hội mua | 121 (9.6%) | 6 (0.4%) |
| `occasional` cao hơn, thêm hiệu chỉnh cơ hội mua | 2 | 0 |

- Odds ratio thô trung vị: itemset 8.98, luật 2.65; sau phân tầng: itemset 1.66, luật 1.59. Phần lớn khác biệt thô giữa hai cụm biến mất hoặc co lại khi so các khách có cùng số mã.
- Với **luật**, trong 1,341 luật đủ bằng chứng chỉ 7 luật (0.5%) có P(B | A) khác nhau rõ giữa hai cụm ở cùng mức số mã, và 0 luật theo chiều ngược lại. Nghĩa là khi một khách đã mua A, khả năng mua thêm B **nhìn chung giống nhau** giữa hai cụm.
- Với **itemset**, 336 itemset vẫn phổ biến hơn rõ ở `engaged` ở cùng mức số mã; sau khi hiệu chỉnh cơ hội mua còn 121 (tất cả 121 itemset này đã nằm trong nhóm trước hiệu chỉnh).
  Chẩn đoán theo số hóa đơn được trình bày trong [kết quả kiểm soát tần suất mua](cluster_diagnostics_results.md). Tập ứng viên lấy từ khách gộp chung vẫn có thể nghiêng về sản phẩm phổ biến ở nhóm mua nhiều.
  Tập đối tượng như vậy có thể cũng làm itemset “occasional cao hơn” hiếm theo cách chọn, nên không nên đọc số 0 ở chiều đó như bằng chứng rằng `occasional` không có sở thích riêng.

![Luật](../results/figures/cluster_contrast/contrast_volcano_rules.png)

### Luật có P(B | A) khác nhau rõ giữa hai cụm (sau phân tầng theo số mã)

| Vế trái | Vế phải | Confidence engaged | Confidence occasional | OR thô | OR hiệu chỉnh | KTC 95% | q | Khách có A (E / O) |
|---|---|---|---|---|---|---|---|---|
| ALARM CLOCK BAKELIKE GREEN | ALARM CLOCK BAKELIKE RED | 0.89 | 0.62 | 4.9 | 6.9 | 3.0 đến 15.8 | 0.007 | 241 / 81 |
| JUMBO STORAGE BAG SUKI | JUMBO BAG VINTAGE DOILY | 0.64 | 0.20 | 7.2 | 4.3 | 2.2 đến 8.4 | 0.018 | 238 / 95 |
| SET OF 60 PANTRY DESIGN CAKE CASES | PACK OF 72 RETROSPOT CAKE CASES | 0.68 | 0.26 | 6.0 | 4.1 | 2.1 đến 8.1 | 0.026 | 274 / 92 |
| ALARM CLOCK BAKELIKE RED | ALARM CLOCK BAKELIKE GREEN | 0.75 | 0.50 | 3.0 | 3.5 | 1.9 đến 6.5 | 0.026 | 287 / 101 |
| JUMBO BAG VINTAGE CHRISTMAS | JUMBO BAG RED RETROSPOT | 0.71 | 0.30 | 5.7 | 5.0 | 2.2 đến 11.1 | 0.030 | 217 / 69 |
| ALARM CLOCK BAKELIKE RED / ALARM CLOCK BA… | ALARM CLOCK BAKELIKE GREEN | 0.81 | 0.55 | 3.6 | 10.5 | 2.7 đến 40.4 | 0.030 | 166 / 33 |
| REGENCY SUGAR BOWL GREEN | REGENCY MILK JUG PINK | 0.95 | 0.71 | 7.5 | 15.1 | 2.6 đến 86.3 | 0.039 | 135 / 55 |

Khoảng tin cậy của các luật này rộng (cột `KTC 95%`) và dựa trên số khách có A của `occasional` còn nhỏ; coi đây là ứng viên để kiểm tra thêm, không phải kết luận.

### Itemset phổ biến hơn rõ ở engaged sau hiệu chỉnh số mã (sắp theo q, trước hiệu chỉnh cơ hội mua)

| Itemset | Khách engaged | Khách occasional | OR thô | OR hiệu chỉnh | KTC 95% | q | Chưa kịp mua (E / O) |
|---|---|---|---|---|---|---|---|
| JUMBO BAG RED RETROSPOT / JUMBO BAG PAISLEY PARK | 9.3% | 0.2% | 45.7 | 9.53 | 3.94 đến 23.08 | < 0.001 | 16% / 75% |
| JUMBO BAG VINTAGE DOILY / JUMBO BAG PAISLEY PARK | 9.0% | 0.2% | 44.1 | 7.55 | 3.18 đến 17.96 | < 0.001 | 16% / 75% |
| JUMBO SHOPPER VINTAGE RED PAISLEY / JUMBO BAG 50'S CHRISTMAS | 7.5% | 0.3% | 23.9 | 6.72 | 2.97 đến 15.19 | < 0.001 | 1% / 33% |
| ALARM CLOCK BAKELIKE RED / ALARM CLOCK BAKELIKE GREEN | 12.9% | 1.9% | 7.8 | 2.56 | 1.74 đến 3.77 | < 0.001 | 0% / 0% |
| LUNCH BAG CARS BLUE / LUNCH BAG PAISLEY PARK | 7.7% | 0.2% | 44.5 | 10.10 | 3.43 đến 29.75 | < 0.001 | 16% / 75% |
| ALARM CLOCK BAKELIKE RED / ALARM CLOCK BAKELIKE CHOCOLATE | 7.7% | 0.7% | 12.3 | 4.50 | 2.35 đến 8.60 | < 0.001 | 0% / 1% |

### Itemset phổ biến hơn rõ ở occasional

| Itemset | Khách engaged | Khách occasional | OR thô | OR hiệu chỉnh | KTC 95% | q | Chưa kịp mua (E / O) |
|---|---|---|---|---|---|---|---|
| PACK OF 60 SPACEBOY CAKE CASES / 60 CAKE CASES DOLLY GIRL DESIGN | 5.5% | 1.5% | 3.7 | 0.44 | 0.26 đến 0.72 | 0.013 | 0% / 0% |
| WHITE HANGING HEART T-LIGHT HOLDER / REX CASH+CARRY JUMBO SHOPPER | 6.2% | 1.8% | 3.7 | 0.50 | 0.32 đến 0.80 | 0.022 | 0% / 0% |
| PLASTERS IN TIN WOODLAND ANIMALS / PLASTERS IN TIN VINTAGE PAISLEY | 6.9% | 1.7% | 4.3 | 0.51 | 0.32 đến 0.81 | 0.036 | 0% / 0% |
| WHITE HANGING HEART T-LIGHT HOLDER / POPCORN HOLDER | 6.2% | 1.3% | 5.0 | 0.49 | 0.30 đến 0.83 | 0.038 | 0% / 0% |

## 5. Nhiễu do cơ hội mua

Với 1,254 itemset, tỷ lệ khách chưa có cơ hội mua (lần mua cuối trước ngày mặt hàng mới nhất của itemset bắt đầu bán) có trung vị 0.1% ở `engaged` và 3.3% ở `occasional`; ở các itemset được xếp “engaged cao hơn” trước hiệu chỉnh, trung bình là 0.8% và 19.8%.
Ngày bắt đầu bán lấy từ lần xuất hiện đầu tiên trong **toàn bộ** hóa đơn đã làm sạch, kể cả hóa đơn không có `CustomerID`, vì đó là lúc mặt hàng có thể được mua.
Nhiều itemset khác biệt lớn nhất chứa các mặt hàng ra mắt vào cuối kỳ quan sát (ví dụ dòng PAISLEY PARK), mà phần lớn khách `occasional` đã ngừng mua từ trước.

Chuyển nhóm giữa hai bước (itemset; hàng là trước, cột là sau hiệu chỉnh cơ hội mua):

| trước hiệu chỉnh / sau hiệu chỉnh | engaged cao hơn | không khác biệt rõ | occasional cao hơn |
|---|---|---|---|
| engaged cao hơn | 121 | 215 | 0 |
| không khác biệt rõ | 0 | 914 | 0 |
| occasional cao hơn | 0 | 2 | 2 |

## 6. So với kết quả theo hóa đơn và ngưỡng

Các luật cùng định danh (vế trái, vế phải) được đối chiếu giữa phân loại ở mức hóa đơn (báo cáo trước) và phân loại mới (hàng: phân loại cũ; cột: phân loại mới):

| Phân loại ở mức hóa đơn (báo cáo trước) | engaged cao hơn | occasional cao hơn | không khác biệt rõ | không đủ bằng chứng |
|---|---|---|---|---|
| Cả hai cụm | 1 | 0 | 73 | 0 |
| Chỉ engaged | 3 | 0 | 326 | 50 |
| Không thuộc hợp luật ở mức hóa đơn | 3 | 0 | 919 | 181 |
| Chỉ occasional | 0 | 0 | 16 | 0 |

Trong 379 luật “chỉ có ở engaged” theo ngưỡng ở mức hóa đơn, chỉ 3 luật còn khác biệt rõ khi đo trực tiếp ở cả hai cụm; 326 luật không khác biệt rõ và 50 luật không đủ bằng chứng (ít hơn 30 khách có vế trái ở `occasional`), nên với nhóm cuối chưa thể kết luận.
Hai phân tích dùng đơn vị khác nhau (hóa đơn và khách), nên đây là so sánh về kết luận, không phải về cùng một đại lượng.

## 7. Độ nhạy

| support | strata_requested | exposure_adjusted | itemsets_tested | itemsets_engaged_higher | itemsets_occasional_higher | rules_tested | rules_engaged_higher | rules_occasional_higher | rules_insufficient |
|---|---|---|---|---|---|---|---|---|---|
| 3% | 20 | không | 1254 | 336 | 4 | 1572 | 7 | 0 | 231 |
| 3% | 20 | có | 1254 | 121 | 2 | 1572 | 6 | 0 | 236 |
| 2% | 20 | không | 7187 | 1146 | 21 | 8332 | 1 | 0 | 4970 |
| 5% | 20 | không | 105 | 42 | 0 | 139 | 7 | 0 | 0 |
| 3% | 10 | không | 1254 | 562 | 3 | 1572 | 21 | 0 | 231 |
| 3% | 40 | không | 1254 | 323 | 4 | 1572 | 4 | 0 | 231 |

- Ở mọi cấu hình đã thử, luật khác biệt rõ luôn là thiểu số (0.0% đến 5.0% số luật đủ bằng chứng), nhưng số lượng cụ thể thay đổi theo số tầng và ngưỡng support. Ở support thấp hơn nhiều luật rơi vào “không đủ bằng chứng” vì số khách có A của `occasional` quá ít.
- Số itemset “engaged cao hơn” nhạy với số tầng khi tầng quá thô (xem mục 3), nên chỉ đọc cấu hình đạt cân bằng.

## 8. Nhận xét

1. Ở mức **luật** (xác suất mua thêm B khi đã mua A), hai cụm nhìn chung **không khác biệt rõ** khi so các khách có cùng số mã (7/1,341 luật khác biệt). Kết quả này phù hợp với việc khác biệt về tập luật ở báo cáo trước chủ yếu đến từ ngưỡng và khối lượng mua, nhưng hai phân tích dùng đơn vị khác nhau (hóa đơn và khách) nên chưa chứng minh được điều đó.
2. Ở mức **itemset** (mức độ phổ biến), khác biệt lớn phần lớn do khối lượng mua (100% itemset có odds ratio thô ≥ 1.5, còn 27% sau phân tầng, 10% sau khi thêm cơ hội mua). Phần còn lại cần kiểm tra thêm.
3. Kết quả không đủ để khái quát rằng hai cụm RFM có xu hướng mua kèm giống hoặc khác nhau trong mọi cách chia. Dữ liệu phù hợp với việc hai cụm khác nhau về **mua bao nhiêu** và **mua khi nào** nhiều hơn là về **mua gì cùng nhau**, nhưng 121 itemset vẫn phổ biến hơn rõ ở `engaged` khi chỉ kiểm soát số mã. Chẩn đoán bổ sung (`reports/cluster_diagnostics_results.md`) cho thấy phần này đi kèm với số hóa đơn mỗi khách, một biến gần với Frequency dùng để phân cụm, nên không loại trừ được khác biệt thật ở mức itemset. Đây là mô tả tương quan trong dữ liệu quan sát, không phải quan hệ nhân quả.

## 9. Hạn chế

- Chỉ hai cụm; nhãn tính trên toàn kỳ quan sát. Kết luận **không bền** với cách chia Agglomerative k=2 nếu chỉ phân tầng theo số mã (xem `reports/cluster_robustness_results.md`); số hóa đơn mỗi khách là biến gây nhiễu còn lại, và khi phân tầng thêm theo biến này phần khác biệt biến mất ở cả hai cách chia (`reports/cluster_diagnostics_results.md`). Vì số hóa đơn gần như là đặc trưng Frequency dùng để phân cụm, điều đó không chứng minh hai cụm mua kèm giống nhau.
- Giỏ theo khách gộp mọi hóa đơn nên mất thứ tự thời gian; hai itemset cùng xuất hiện ở một khách không có nghĩa được mua cùng lúc.
- Phân tầng theo số mã chỉ kiểm soát khối lượng mua gần đúng; giá trị mua và thời gian hoạt động chưa được kiểm soát đầy đủ; số hóa đơn được khảo sát riêng trong [chẩn đoán tần suất mua](cluster_diagnostics_results.md).
- Hiệu chỉnh cơ hội mua dùng lần mua cuối của khách, vốn liên quan đến Recency (đặc trưng dùng để phân cụm), nên là phân tích độ nhạy hơn là ước lượng không chệch.
- Tập đối tượng lấy từ khách gộp chung ở support 3%; mặt hàng hiếm hoặc đặc trưng riêng của `occasional` có thể không lọt vào.
- Nhiều phép thử đồng thời được hiệu chỉnh bằng Benjamini–Hochberg theo từng nhóm itemset hoặc luật; các luật chia sẻ vế trái hoặc vế phải nên không độc lập, và khoảng tin cậy dựa trên xấp xỉ chuẩn của logarit odds ratio.
- Ngưỡng odds ratio 1.5, α = 0.05, support 3% và dung sai cân bằng 0.05 là các lựa chọn phân tích; độ nhạy ở mục 7.
- Không đánh giá khả năng gợi ý sản phẩm (thuộc Evaluation, AGENTS.md mục 8).

## 10. Tái lập

```powershell
python -m src.association.cluster_contrast         # phân tích (vài giây)
python -m src.association.cluster_contrast_report  # biểu đồ và báo cáo này
python -m unittest discover -s tests -v
```

Môi trường: Python 3.13.7, pandas 2.3.3, numpy 2.5.4. Thời gian chạy phân tích: 6.5 giây.
