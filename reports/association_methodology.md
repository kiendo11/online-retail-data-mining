# Phương pháp khai phá luật kết hợp

Ba cài đặt được đối chiếu trên cùng giỏ hàng: Apriori bitmap, Apriori cổ điển và FP-Growth. Kết quả toàn cục nằm trong [báo cáo Association](association_results.md); phần tích hợp đã triển khai được trình bày tại [luật theo phân khúc](cluster_association_results.md).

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
| Cấu hình tham chiếu | `min_support = 1%`, `min_confidence = 0,5`, `lift ≥ 1`, vế phải một mặt hàng |
| Số lần lặp thời gian | 3, lấy trung vị (min/max được lưu trong `benchmark.csv`); Apriori cổ điển không lặp lại khi một lần chạy đã quá 15 giây (ở 0,3% chỉ chạy 1 lần) |
| Giới hạn thời gian Apriori cổ điển | 300 giây mỗi mức support (`--classic-budget`); tất cả các mức đã hoàn thành trong giới hạn |

Lưới support được chọn sau khi đo: sản phẩm phổ biến nhất chỉ có support 11,12%; ở 5% chỉ còn 36 mặt hàng đơn lẻ và không có cặp nào, nên ngưỡng cao hơn không còn gì để tạo luật; dưới 0,3% chưa thử.

## 6. Cách đo

- **Thời gian:** `time.perf_counter`, tính từ lúc có `TransactionDB` đến khi có kết quả. Bitmap của Apriori được dựng lại trong mỗi lần đo (xóa cache) và FP-Growth tính cả thời gian dựng cây, nên mỗi thuật toán trả chi phí cấu trúc dữ liệu của chính nó. Không tính thời gian đọc CSV và dựng giỏ.
- **Bộ nhớ:** `tracemalloc`, đỉnh trong một lần chạy riêng (vì `tracemalloc` làm chậm). Chỉ đo bộ nhớ Python đã cấp phát trong lúc chạy thuật toán, không đo bộ nhớ của `TransactionDB`. Với Apriori cổ điển chỉ đo khi lần chạy thời gian dưới 15 giây, nên thiếu ô ở 0,3% (lần chạy 68,9 s).

## 7. Tích hợp với phân cụm và dashboard

- Ghép giao dịch với `data/processed/customer_segments.csv` bằng CustomerID dạng chuỗi; không ghép theo thứ tự dòng.
- Giữ mã sản phẩm nhất quán khi tạo tập con bằng `TransactionDB.subset(mask)`.
- Hóa đơn thiếu CustomerID tham gia tập toàn cục, không được tự gán cụm. Đối chiếu cả `all` và `known_id` để phân biệt ảnh hưởng thiếu định danh.
- Khai phá theo cụm dùng Apriori bitmap tại `src.association.cluster_arm`. Dashboard đọc `results/metrics/cluster_association/rules_relative.csv`; không chạy lại thuật toán khi lọc.

## 8. Giới hạn

- Chỉ số theo hóa đơn và theo khách dùng đơn vị, mẫu số khác nhau; không so trực tiếp support giữa hai đơn vị.
- Mối liên hệ mua chung không xác định quan hệ nhân quả hoặc hiệu quả gợi ý. Nhiều luật là biến thể của cùng dòng sản phẩm; chưa gộp họ sản phẩm.
- Kết quả thời gian thuộc các cài đặt Python cụ thể, chưa có đối chứng với thư viện ngoài. Bộ nhớ `tracemalloc` không phải tổng bộ nhớ tiến trình.
- Phân tích thời gian chỉ có một điểm cắt; dữ liệu chủ yếu tại Anh và kỳ cuối không trọn tháng.

## 9. Chạy lại

Sau bước tiền xử lý, chạy `python -m src.association.experiments` và `python -m src.association.robustness`. Để chạy toàn bộ chuỗi phụ thuộc, dùng `python -m src.pipeline` theo [README](../README.md). Kết quả toàn cục nằm trong `results/metrics/association/`, gồm `benchmark.csv`, `rule_counts.csv`, `frequent_itemsets_reference.csv`, `association_rules_reference.csv`, các bảng độ ổn định và JSON cấu hình.
