# Association Rule Mining — phương pháp, tham số và giới hạn

Phạm vi: khai phá luật kết hợp trên toàn bộ hóa đơn bằng ba cài đặt tự viết: Apriori bitmap, Apriori cổ điển và FP-Growth. Phần kết hợp với Clustering (theo cụm khách hàng) chưa thực hiện; giao diện bàn giao được mô tả ở mục 8.
Mọi số liệu dưới đây lấy từ lần chạy thực tế `python -m src.association.experiments` (xem `results/metrics/association/` và `reports/association_results.md`). Notebook: `notebooks/02_association_rules.ipynb`.

## 1. Đầu vào

- `data/processed/cleaned_transactions.csv` do `python -m src.data.preprocessing` tạo ra (522.571 dòng, 19.773 hóa đơn, 3.913 `StockCode`). Hash SHA-256 của file dùng cho lần chạy cuối được ghi trong `association_summary.json`.
- Môi trường chạy: Python 3.13.7, pandas 2.3.3, numpy 2.5.4. Code không dùng tính năng riêng của pandas 3.
- Đọc bằng `dtype` string cho `InvoiceNo`, `StockCode`, `CustomerID` và `parse_dates=['InvoiceDate']`, đúng quy ước của `reports/data_processing_methodology.md`.

## 2. Dựng giỏ hàng (`src/association/transactions.py`)

| Quy tắc | Cách thực hiện |
|---|---|
| Một giỏ = một `InvoiceNo` | `groupby('InvoiceNo')` |
| Một sản phẩm = một `StockCode` | mỗi `StockCode` chỉ xuất hiện một lần trong giỏ (loại các dòng lặp trong cùng hóa đơn) |
| Không dùng `Quantity` | support đếm số giỏ, không nhân số lượng |
| Giữ hóa đơn thiếu `CustomerID` | giữ theo AGENTS.md; `CustomerID` của giỏ được lưu kèm (null nếu thiếu) |
| Giữ `InvoiceDate` | lấy thời điểm sớm nhất của hóa đơn (42 hóa đơn có nhiều timestamp) |
| Giỏ một mặt hàng | giữ trong mẫu số (mặc định); có tham số `min_items` để loại |
| Lấy mẫu | `sample_invoices` chọn theo toàn bộ hóa đơn, không chọn từng dòng |

Mã sản phẩm được đánh số nguyên theo tần suất giảm dần (id 0 là sản phẩm phổ biến nhất; hòa thì xếp theo `StockCode`). Nhãn hiển thị là `Description` xuất hiện nhiều nhất của mã đó, vì 217 mã có nhiều mô tả; mô tả chỉ dùng để đọc kết quả, không dùng làm khóa.

Số liệu giỏ hàng thực tế: 1.500 giỏ chỉ có một mặt hàng; 2.007 hóa đơn có `StockCode` lặp ở nhiều dòng; số mặt hàng mỗi giỏ có trung vị 15, 95% là 75, tối đa 1.109. Sản phẩm phổ biến nhất (`85123A`) có support 11,12%.

## 3. Thuật toán

**Ngưỡng.** `min_count = ceil(min_support × n_baskets)`, với n là số giỏ của tập đang khai phá. Mọi itemset có `count ≥ min_count` là phổ biến. Cả ba cài đặt nhận cùng `min_support` và `max_len`, trả về cùng kiểu kết quả `{tuple id đã sắp xếp: số giỏ}`.

**Apriori bitmap (`apriori.py`, hàm `apriori`).** Đếm theo từng mức:
1. Mức 1: giữ các mặt hàng có `count ≥ min_count`.
2. Sinh ứng viên mức k bằng join hai itemset mức k−1 có chung k−2 phần tử đầu (nhóm theo tiền tố).
3. Tỉa: loại ứng viên có tập con (k−1) không phổ biến.
4. Đếm support bằng bitmap dọc: mỗi mặt hàng là một số nguyên Python, bit i bật nếu giỏ i chứa nó; support của ứng viên là `popcount(bitmap_a & bitmap_b)`.

Đây là Apriori với cách đếm bằng bitmap theo chiều dọc (cùng ý tưởng đếm của Eclat). Biểu diễn thưa, không tạo ma trận one-hot dense.

**Apriori cổ điển (`apriori.py`, hàm `apriori_classic`).** Cùng cách sinh ứng viên (join theo tiền tố + tỉa bằng tập con) nhưng đếm theo chiều ngang: với mỗi mức, quét toàn bộ giỏ; với mỗi giỏ (đã lọc về các mặt hàng xuất hiện trong ứng viên) chọn cách rẻ hơn trong hai cách: liệt kê các tập con cỡ k của giỏ rồi tra trong tập ứng viên, hoặc kiểm tra từng ứng viên có nằm trong giỏ không. Không dùng hash-tree. Hàm có tham số `max_seconds`: quá thời gian thì ném `TimeBudgetExceeded`, để thực nghiệm ghi nhận mức support nào không chạy nổi.

**FP-Growth (`fpgrowth.py`).**
1. Quét một lần để chọn các mặt hàng phổ biến; chèn mỗi giỏ (đã lọc, sắp theo thứ tự tần suất toàn cục) vào FP-tree, có liên kết header cho từng mặt hàng.
2. Với mỗi mặt hàng (từ ít phổ biến đến nhiều), lấy conditional pattern base theo đường lên gốc, dựng conditional FP-tree và đệ quy.
3. Khi cây chỉ còn một nhánh, liệt kê mọi tổ hợp của nhánh đó (support là count nhỏ nhất trong tổ hợp), có tôn trọng `max_len`.

FP-tree được cài đặt bằng Python thuần (`__slots__`), không dùng thư viện.

## 4. Sinh luật và chỉ số (`rules.py`)

Luật `A ⇒ B` sinh từ các itemset phổ biến bằng cách tra support của A và B trong chính kết quả khai phá (tính chất đóng xuống dưới), không quét lại dữ liệu. Với n giỏ:

- `support(A⇒B) = count(A∪B) / n`
- `confidence = support(A∪B) / support(A)`
- `lift = confidence / support(B)`
- `leverage = support(A∪B) − support(A)·support(B)`
- `conviction = (1 − support(B)) / (1 − confidence)`, bằng `+inf` khi `confidence = 1`

Mặc định vế phải chỉ có một mặt hàng (`max_consequent_len=1`) để tránh số luật bùng nổ; `None` liệt kê mọi cách tách. Bộ lọc: `min_confidence` và tùy chọn `min_lift`. Mỗi luật lưu `n_baskets` để mẫu số luôn rõ khi so sánh giữa các tập giỏ khác nhau.

## 5. Tham số thực nghiệm

| Tham số | Giá trị |
|---|---|
| `min_support` | 0,3%; 0,5%; 0,75%; 1%; 1,5%; 2%; 3% |
| `min_confidence` (chỉ đếm số luật) | 0,3; 0,4; 0,5; 0,6; 0,7 |
| Cấu hình tham chiếu | `min_support = 1%`, `min_confidence = 0,5`, `lift > 1`, vế phải một mặt hàng |
| Số lần lặp thời gian | 3, lấy trung vị (min/max được lưu trong `benchmark.csv`); Apriori cổ điển không lặp lại khi một lần chạy đã quá 15 giây (ở 0,3% chỉ chạy 1 lần) |
| Giới hạn thời gian Apriori cổ điển | 300 giây mỗi mức support (`--classic-budget`); tất cả các mức đã hoàn thành trong giới hạn |

Lưới support được chọn sau khi đo: sản phẩm phổ biến nhất chỉ có support 11,12%; ở 5% chỉ còn 36 mặt hàng đơn lẻ và không có cặp nào, nên ngưỡng cao hơn không còn gì để tạo luật; dưới 0,3% chưa thử.

## 6. Cách đo

- **Thời gian:** `time.perf_counter`, tính từ lúc có `TransactionDB` đến khi có kết quả. Bitmap của Apriori được dựng lại trong mỗi lần đo (xóa cache) và FP-Growth tính cả thời gian dựng cây, nên mỗi thuật toán trả chi phí cấu trúc dữ liệu của chính nó. Không tính thời gian đọc CSV và dựng giỏ.
- **Bộ nhớ:** `tracemalloc`, đỉnh trong một lần chạy riêng (vì `tracemalloc` làm chậm). Chỉ đo bộ nhớ Python đã cấp phát trong lúc chạy thuật toán, không đo bộ nhớ của `TransactionDB`. Với Apriori cổ điển chỉ đo khi lần chạy thời gian dưới 15 giây, nên thiếu ô ở 0,3% (lần chạy 68,9 s).
- **Độ biến động giữa các lần chạy:** lưới đã được chạy đầy đủ bốn lần trong quá trình làm. Ở 0,3%, Apriori bitmap mất 6,8–9,9 s và FP-Growth 24,6–31,6 s; trong đó một lần (không do mình chủ động khởi chạy) diễn ra đúng lúc notebook đang thực thi nên số liệu lần đó bị nhiễu (có mức 3% chậm hơn mức 2%). Thứ tự bitmap < FP-Growth không đổi ở mọi lần chạy. Bảng dưới là lần chạy cuối, không chạy tiến trình nặng nào khác cùng lúc. Không nên đọc chênh lệch dưới khoảng 30% giữa các mức support gần nhau là khác biệt thực.

## 7. Kết quả

### 7.1. Tính đúng đắn

- Ba cài đặt trả về cùng tập itemset và cùng count ở cả 7 mức support (`identical_to_fpgrowth = True` trong `benchmark.csv`).
- Với mỗi mức support, 150 itemset ngẫu nhiên được đếm lại bằng cách quét trực tiếp các giỏ, độc lập với cả ba cài đặt; tất cả đều khớp (`sampled_recount_ok = True`).
- `tests/test_association.py` (8 test): ví dụ giỏ hàng nhỏ tính tay (count, support, confidence, lift, leverage, conviction); so với brute force trên 25 bộ dữ liệu ngẫu nhiên, mỗi bộ với `max_len` không giới hạn và `max_len=2`, cho cả ba cài đặt; kiểm tra giới hạn thời gian của Apriori cổ điển; kiểm tra dựng giỏ (khử trùng, bỏ qua `Quantity`), ngưỡng `ceil`, lấy mẫu theo hóa đơn; và so khớp ba cài đặt trên dữ liệu thật ở 2%.
- Chưa so sánh với thư viện ngoài (`mlxtend` chưa cài trong môi trường).

### 7.2. Thời gian, bộ nhớ và số itemset (lần chạy cuối)

| `min_support` | Itemsets | Thời gian (s): bitmap / cổ điển / FP-Growth | Bộ nhớ đỉnh (MB): bitmap / cổ điển / FP-Growth |
|---|---|---|---|
| 3% | 142 | 0,16 / 0,12 / 0,36 | 8,6 / 1,4 / 22,4 |
| 2% | 389 | 0,20 / 0,40 / 0,85 | 8,8 / 8,4 / 43,5 |
| 1,5% | 757 | 0,28 / 0,88 / 1,63 | 9,3 / 18,5 / 60,5 |
| 1% | 2.007 | 0,49 / 3,51 / 2,77 | 11,7 / 52,2 / 86,6 |
| 0,75% | 4.506 | 0,97 / 6,76 / 4,02 | 17,2 / 82,9 / 110,0 |
| 0,5% | 17.080 | 1,54 / 12,60 / 6,95 | 43,9 / 166,4 / 148,2 |
| 0,3% | 174.563 | 6,82 / 68,91 / 25,09 | 288,8 / — / 173,2 |

Nhận xét:
- Apriori bitmap nhanh nhất ở 6/7 mức support (trừ 3%, nơi bản cổ điển nhanh hơn 0,04 s, nằm trong sai số đo); FP-Growth chậm hơn bitmap 2,2–5,9 lần. Lý do nằm ở cài đặt: bitmap đếm bằng một phép AND, còn FP-Growth là cây Python thuần.
- Giữa Apriori cổ điển và FP-Growth có điểm đảo chiều: bản cổ điển nhanh hơn ở 1,5%, 2%, 3% và chậm hơn ở 1% trở xuống, khoảng cách tăng dần khi giảm ngưỡng (ở 0,3% là 68,9 s so với 25,1 s). Chênh lệch ở 1% (3,51 s so với 2,77 s, khoảng 27%) nằm trong mức dao động giữa các lần chạy, nên điểm đảo chiều chỉ xác định được là nằm giữa 1% và 1,5%. Hướng này giống kỳ vọng sách giáo khoa (FP-Growth có lợi khi ngưỡng thấp, nhiều ứng viên), nhưng chưa đủ dữ liệu để khái quát.
- Bộ nhớ: Apriori bitmap chỉ vượt FP-Growth ở 0,3% vì phải giữ bitmap của cả một mức ứng viên. Apriori cổ điển dùng ít bộ nhớ hơn FP-Growth đến 0,75% và nhiều hơn một chút ở 0,5% (166,4 MB so với 148,2 MB); không có số đo ở 0,3%.
- Số itemset tăng nhanh khi giảm ngưỡng: từ 2.007 (1%) lên 17.080 (0,5%) và 174.563 (0,3%); độ dài itemset tối đa là 5 ở 1% và 10 ở 0,3%.
- Các con số thuộc về từng cài đặt Python cụ thể (bitmap, quét giỏ, FP-tree thuần Python), không nên dùng để kết luận về các thuật toán nói chung.

### 7.3. Số luật (vế phải một mặt hàng)

| `min_support` \ `min_confidence` | 0,3 | 0,4 | 0,5 | 0,6 | 0,7 |
|---|---|---|---|---|---|
| 3% | 20 | 16 | 14 | 9 | 4 |
| 2% | 160 | 128 | 58 | 29 | 12 |
| 1,5% | 442 | 328 | 206 | 109 | 48 |
| 1% | 1.628 | 1.245 | 882 | 540 | 276 |
| 0,75% | 4.746 | 3.753 | 2.867 | 2.000 | 1.136 |
| 0,5% | 25.754 | 21.534 | 17.206 | 12.495 | 7.883 |
| 0,3% | 526.056 | 484.013 | 430.858 | 361.555 | 279.282 |

Dưới 0,5% số luật quá lớn để đọc; vùng phân tích thực tế là `min_support` 0,75–2%. Số luật còn bao gồm cả luật `lift ≤ 1` (cột `rules_lift_gt_1` trong `rule_counts.csv`).

### 7.4. Luật tham chiếu

Ở cấu hình tham chiếu có 2.007 frequent itemsets và 882 luật; lift từ 4,7 đến 78,8 (trung vị 11,3). Các luật lift cao nhất đều thuộc bộ HERB MARKER (rosemary, thyme, parsley, basil; lift 74–79, confidence trên 0,89); các luật có nhiều giỏ nhất là các cặp biến thể cùng dòng sản phẩm (JUMBO BAG, REGENCY TEACUP AND SAUCER, LUNCH BAG, ALARM CLOCK BAKELIKE). Chỉ 3,3% luật có hai vế cùng phần số của mã sản phẩm; đây là cận dưới, vì nhiều biến thể cùng dòng có mã số khác hẳn nhau, nên không đủ để định lượng "luật cùng họ sản phẩm". Tỷ lệ này chưa được đo bằng cách khác.

56,7% số luật có số giỏ không quá 1,25 lần ngưỡng tối thiểu (198 giỏ), nên phần lớn luật nằm sát ngưỡng và có thể thay đổi khi ngưỡng hoặc tập giỏ thay đổi. Nhóm 10% luật có lift cao nhất không có support thấp hơn đáng kể so với các luật còn lại (số giỏ trung vị 219 so với 236).

### 7.5. Độ nhạy theo cách định nghĩa giỏ (cấu hình tham chiếu)

| Biến thể | Số giỏ | Itemsets | Luật | Jaccard luật so với toàn bộ hóa đơn |
|---|---|---|---|---|
| Toàn bộ hóa đơn | 19.773 | 2.007 | 882 | 1,00 |
| Chỉ giỏ từ 2 mặt hàng | 18.273 | 2.493 | 1.234 | 0,71 |
| Chỉ hóa đơn có `CustomerID` | 18.402 | 1.041 | 325 | 0,35 |

Chỉ 1.371 giỏ (6,9%) không có `CustomerID`, nhưng việc bỏ chúng làm 968/2.007 itemset toàn cục không còn đạt ngưỡng; trong các itemset đó, trung bình 42,9% số lần xuất hiện đến từ các giỏ này. Giỏ không có `CustomerID` lớn hơn nhiều (trung bình 95,5 mặt hàng so với 21,0), nên giải thích khả dĩ là chúng đẩy các itemset sát ngưỡng vượt ngưỡng. Nguyên nhân thực tế của các hóa đơn này chưa được kiểm chứng.

### 7.6. Support theo khách hàng (`robustness.py`)

Với mỗi luật tham chiếu, `customers` là số khách khác nhau có ít nhất một hóa đơn chứa cả hai vế; `customer_support = customers / 4.334` (số khách đã biết). Hóa đơn không có `CustomerID` không quy được cho khách nên không tính vào `customers`, nhưng vẫn nằm trong `invoices`; cột `unknown_id_invoice_share` là tỷ lệ hóa đơn hỗ trợ luật không có `CustomerID`.

- Mỗi luật có trung vị 103 khách (ít nhất 22); 86/882 luật có dưới 50 khách.
- Số hóa đơn trên mỗi khách (chỉ hóa đơn có ID) có trung vị 1,75 và lớn nhất 2,20; hệ số Spearman giữa số hóa đơn và số khách là 0,94. Trong dữ liệu này, khách mua lặp không phải nguồn lệch chính của support theo hóa đơn.
- Điều đáng chú ý hơn: hóa đơn không có `CustomerID` chỉ chiếm 6,9% số giỏ, nhưng chiếm trung vị 27,7% số hóa đơn hỗ trợ mỗi luật; 229/882 luật có hơn một nửa hóa đơn hỗ trợ không có `CustomerID`. Ví dụ "SUKI SHOULDER BAG ⇒ JUMBO BAG RED RETROSPOT": 282 hóa đơn, chỉ 37 trong đó có `CustomerID` (22 khách), tức 87% hóa đơn hỗ trợ không có ID. Kết quả này củng cố phát hiện ở mục 7.5 và có hệ quả trực tiếp cho phần tích hợp cluster.

Mình đã đối chiếu số khách của 8 luật ngẫu nhiên bằng cách quét trực tiếp các giỏ; tất cả khớp.

### 7.7. Độ ổn định theo thời gian (`robustness.py`)

Chia 19.773 hóa đơn thành hai nửa theo `InvoiceDate` với cùng số giỏ (nửa đầu 9.886 giỏ đến 07/07/2011, nửa sau 9.887 giỏ). Mỗi nửa được khai phá riêng ở cấu hình tham chiếu (1% số giỏ mỗi nửa, tức 99 giỏ). Luật của nửa đầu sau đó được đo support, confidence, lift trên nửa sau; luật chỉ được khai phá từ nửa đầu nên không rò rỉ dữ liệu.

| Chỉ số | Giá trị |
|---|---|
| Itemsets nửa đầu / nửa sau | 1.993 / 3.582 (Jaccard 0,27) |
| Luật nửa đầu / nửa sau | 927 / 2.552 (Jaccard 0,15) |
| Luật nửa đầu cũng là luật của nửa sau | 47,7% |
| Luật nửa đầu có lift > 1 trên nửa sau | 100% |
| Luật nửa đầu có confidence ≥ 0,5 trên nửa sau | 90,1% |
| Luật nửa đầu không xuất hiện trong giỏ nào của nửa sau | 0 |
| Spearman giữa lift hai nửa | 0,95 |
| Lift trung vị (đầu → sau) | 13,2 → 14,8 |
| Confidence trung vị (đầu → sau) | 0,68 → 0,69 |

Cách đọc:
- **Hướng của luật khá ổn định, nhưng tập luật vượt ngưỡng thì không.** Gần như mọi luật nửa đầu vẫn có lift > 1 ở nửa sau và thứ hạng lift gần như giữ nguyên, trong khi Jaccard của tập luật chỉ 0,15. Một phần lớn do nửa sau có nhiều luật hơn gấp 2,75 lần (giỏ trung bình 27,7 so với 24,6 mặt hàng; hóa đơn không có `CustomerID` 5,0% so với 8,8%); chưa kiểm chứng đây có phải do mùa vụ hay không. Với phần luật nằm sát ngưỡng (mục 7.4), việc vượt hay không vượt ngưỡng dễ thay đổi.
- **Lift rất cao có thể đến từ sản phẩm trở nên hiếm hơn.** Ở nửa sau có 186 luật lift > 100, tất cả chỉ gồm HERB MARKER; số giỏ trung vị của chúng giảm từ 136 xuống 42 trong khi lift tăng từ 51 lên 157. Lift tăng vì support của vế phải giảm, không phải vì luật mạnh hơn.
- Hai nửa không tương đương (nửa sau gồm mùa cao điểm và tháng 12/2011 chưa đủ tháng), và chỉ có một điểm cắt thời gian, nên đây là chỉ báo về độ ổn định chứ không phải kiểm định.

Mình đã đối chiếu các chỉ số trên nửa sau của 8 luật ngẫu nhiên bằng cách quét trực tiếp các giỏ; tất cả khớp.

## 8. Giao diện cho bước kết hợp Clustering

- Đầu vào cần từ Clustering: `data/processed/customer_segments.csv` với `CustomerID` (đọc dạng string) và `cluster`.
- Dùng `TransactionDB.subset(mask)` để lấy giỏ của từng cụm theo `db.customers`; id mặt hàng được giữ nguyên giữa các tập con nên luật so sánh được trực tiếp.
- Hóa đơn không có `CustomerID` không gán được cụm. Vì kết quả toàn cục nhạy với nhóm này (mục 7.5), khi so sánh luật theo cụm với luật toàn cục phải dùng baseline "toàn cục chỉ gồm hóa đơn có `CustomerID`" bên cạnh baseline toàn bộ hóa đơn.
- Theo mục 7.6, một phần đáng kể hóa đơn hỗ trợ các luật toàn cục không có `CustomerID`; luật theo cụm (chỉ gồm khách đã biết) sẽ khác luật toàn cục một phần vì lý do này chứ không chỉ vì hành vi của cụm. Cột `unknown_id_invoice_share` cho biết luật nào chịu ảnh hưởng nhiều nhất.
- Khi so support giữa các cụm phải dùng mẫu số của từng cụm (cột `n_baskets`) và một ngưỡng sàn theo số giỏ tuyệt đối; không kết luận từ luật lift cao nhưng ít giỏ.
- Phần kết hợp đã được thực hiện: xem `reports/cluster_association_results.md` (mã `src/association/segments.py`, `cluster_arm.py`, `cluster_report.py`; notebook `notebooks/03_cluster_association.ipynb`).

## 9. Giới hạn

- Support, confidence và lift tính theo hóa đơn; chỉ số theo khách (mục 7.6) chỉ có cho các luật tham chiếu và chỉ tính các hóa đơn có `CustomerID`.
- Luật chỉ thể hiện đồng xuất hiện trong cùng hóa đơn, không phải quan hệ nhân quả.
- Item là `StockCode`; chưa gộp theo họ sản phẩm, nên nhiều luật là các biến thể trong cùng dòng sản phẩm.
- Dataset là dữ liệu bán sỉ của một nhà bán lẻ, chủ yếu ở Anh (90,5% hóa đơn), kéo dài đến 09/12/2011 (tháng 12/2011 chưa đủ tháng); kết quả không nên khái quát ra nơi khác.
- Apriori cổ điển không dùng hash-tree và FP-Growth là Python thuần; chưa có đối chứng với cài đặt trong thư viện ngoài, nên chưa thể nói chênh lệch thời gian đến từ thuật toán hay từ cài đặt.
- Độ ổn định theo thời gian (mục 7.7) chỉ dùng một điểm cắt và chỉ đo support, confidence, lift của luật trên giai đoạn sau; chưa đánh giá khả năng gợi ý sản phẩm (hit rate).
- Dữ liệu chưa xử lý trùng nghĩa giữa các `StockCode`, và nhãn mô tả có thể không duy nhất cho một mã.

## 10. Chạy lại

```powershell
python -m src.data.preprocessing
python -m src.association.experiments            # lưới đầy đủ, khoảng 10 phút trên máy phát triển
python -m src.association.robustness              # support theo khách + độ ổn định theo thời gian (khoảng 15 giây)
python -m src.association.cluster_arm             # luật theo cụm (cần customer_segments.csv và customer_rfm.csv)
python -m src.association.cluster_report          # biểu đồ và reports/cluster_association_results.md
python -m src.association.cluster_contrast        # so sánh cụm không phụ thuộc ngưỡng, giỏ theo khách
python -m src.association.cluster_contrast_report # biểu đồ và reports/cluster_contrast_results.md
python -m src.association.cluster_robustness      # độ bền với cách chia khác (Agglomerative k=2)
python -m src.association.cluster_diagnostics     # chẩn đoán tần suất mua (số hóa đơn)
python -m unittest discover -s tests -v
```

Tùy chọn: `--supports`, `--confidences`, `--repeats`, `--classic-budget`, `--input`. Đầu ra:

| File | Nội dung |
|---|---|
| `results/metrics/association/benchmark.csv` | thời gian, bộ nhớ, số itemset, kiểm tra tương đương (cột `completed` cho Apriori cổ điển) |
| `results/metrics/association/rule_counts.csv` | số luật theo `min_support` × `min_confidence` |
| `results/metrics/association/frequent_itemsets_reference.csv` | frequent itemsets ở cấu hình tham chiếu |
| `results/metrics/association/association_rules_reference.csv` | luật ở cấu hình tham chiếu (kèm mô tả) |
| `results/metrics/association/basket_sensitivity.csv` | độ nhạy theo cách định nghĩa giỏ |
| `results/metrics/association/association_summary.json` | tham số, hash đầu vào, phiên bản thư viện |
| `results/metrics/association/rules_customer_support.csv` | số khách và tỷ lệ hóa đơn không có ID của từng luật tham chiếu |
| `results/metrics/association/rules_temporal_holdout.csv` | luật nửa đầu đo trên nửa sau |
| `results/metrics/association/robustness_summary.json` | tóm tắt mục 7.6 và 7.7 |
| `results/figures/association/*.png` | thời gian, bộ nhớ, số itemset, heatmap số luật, lift theo số giỏ, số khách, lift hai nửa |
| `reports/association_results.md` | báo cáo tự sinh của lần chạy cuối |
