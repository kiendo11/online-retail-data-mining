# ĐÁNH GIÁ KẾT QUẢ KHAI PHÁ DỮ LIỆU ONLINE RETAIL

## 1. Mục tiêu và phương pháp đánh giá

Phần đánh giá tập trung vào ba nội dung: chất lượng phân khúc khách hàng dựa trên đặc trưng RFM; tính nhất quán và hiệu năng của các thuật toán khai phá luật kết hợp; sự khác biệt giữa luật toàn cục và luật theo từng phân khúc. Các thuật toán được so sánh trên cùng dữ liệu và cùng điều kiện thực nghiệm. Kết quả được phân tích đồng thời theo chỉ số định lượng, khả năng diễn giải và giới hạn ứng dụng.

### 1.1. Dữ liệu sử dụng

Bộ dữ liệu ban đầu gồm 541.909 dòng và 8 thuộc tính. Sau tiền xử lý, dữ liệu mua hàng hợp lệ được sử dụng cho đánh giá có quy mô như Bảng 1.

**Bảng 1. Quy mô dữ liệu sau tiền xử lý**

| Thành phần | Số lượng |
|---|---:|
| Dòng dữ liệu mua hàng hợp lệ | 522.571 |
| Hóa đơn | 19.773 |
| Mã sản phẩm | 3.913 |
| Khách hàng có định danh | 4.334 |
| Hóa đơn ghép được nhãn phân khúc | 18.402 |

Đối với phân cụm, mỗi khách hàng có định danh được biểu diễn bằng ba đặc trưng: Recency là số ngày từ lần mua gần nhất đến ngày tham chiếu; Frequency là số hóa đơn khác nhau; Monetary là tổng giá trị mua hàng hợp lệ. Monetary phản ánh giá trị mua được giữ lại sau làm sạch, chưa trừ các khoản hoàn trả.

Đối với khai phá luật kết hợp, mỗi hóa đơn tương ứng với một giỏ hàng và mỗi mã sản phẩm chỉ được tính một lần trong giỏ. Các hóa đơn thiếu `CustomerID` vẫn được sử dụng để khai phá luật toàn cục, nhưng không tham gia phân cụm và khai phá theo phân khúc. Cách xử lý này bảo toàn thông tin đồng mua, đồng thời bảo đảm việc gán cụm dựa trên khách hàng xác định được.

### 1.2. Tiêu chí đánh giá

Phân cụm được đánh giá bằng SSE, Silhouette, Dunn, Davies–Bouldin và Calinski–Harabasz, kết hợp với kích thước cụm, hồ sơ RFM và độ ổn định khi thay đổi khởi tạo. Do dữ liệu không có nhãn phân khúc chuẩn, đánh giá tập trung vào cấu trúc nội tại và khả năng diễn giải của kết quả.

Luật kết hợp được đánh giá bằng số lần đồng xuất hiện, support, confidence và lift. Kulczynski và Imbalance Ratio được sử dụng bổ sung để xem xét mối liên hệ hai chiều và mức chênh lệch độ phổ biến giữa hai vế luật. Hiệu năng thuật toán được đánh giá thông qua thời gian khai phá tập phổ biến và lượng cấp phát bộ nhớ Python được ghi nhận trong thực nghiệm.

Đánh giá tích hợp xem xét độ bao phủ khi ghép nhãn, số luật, mức trùng lặp giữa các tập luật và ảnh hưởng của ngưỡng hỗ trợ. Kiểm tra theo thời gian được sử dụng để khảo sát sự thay đổi của các luật giữa hai giai đoạn quan sát.

## 2. Đánh giá phân cụm khách hàng

### 2.1. Thiết kế thực nghiệm

Thực nghiệm phân cụm gồm hai phương án biểu diễn RFM: chuẩn hóa trực tiếp bằng `StandardScaler` và biến đổi `log1p` trước khi chuẩn hóa. Mỗi phương án được áp dụng cho K-Means và Agglomerative Clustering với số cụm từ 2 đến 8, tạo thành 28 cấu hình. Agglomerative sử dụng liên kết Ward và khoảng cách Euclidean. K-Means sử dụng `n_init=20`, `random_state=42`, `max_iter=300` và `tol=10⁻⁴`. `CustomerID` chỉ đóng vai trò khóa liên kết và không tham gia tính khoảng cách.

Cấu hình được sử dụng cho bước phân tích theo phân khúc là K-Means với hai cụm trên dữ liệu RFM đã biến đổi log và chuẩn hóa. Việc đánh giá cấu hình này được thực hiện đồng thời với Agglomerative trên cùng không gian đặc trưng.

### 2.2. Ảnh hưởng của số cụm

SSE là tổng bình phương khoảng cách từ các điểm dữ liệu đến tâm cụm tương ứng. Bảng 2 trình bày SSE và Silhouette của K-Means trên log-RFM chuẩn hóa.

**Bảng 2. SSE và Silhouette theo số cụm**

| Số cụm k | SSE | Silhouette |
| --- | --- | --- |
| 2 | 6.469,80636 | 0,432769 |
| 3 | 4.850,075073 | 0,338221 |
| 4 | 3.918,818624 | 0,336101 |
| 5 | 3.262,383182 | 0,318184 |
| 6 | 2.835,922148 | 0,313363 |
| 7 | 2.528,028614 | 0,304095 |
| 8 | 2.326,661817 | 0,297009 |

![Hình 1. SSE của K-Means theo số cụm trên log-RFM chuẩn hóa](../results/evaluation/course_metrics/sse_elbow.png)

SSE giảm từ 6.469,81 tại k = 2 xuống 2.326,66 tại k = 8. Đây là xu hướng phù hợp với việc tăng số tâm đại diện. Tuy nhiên, đường cong trong phạm vi khảo sát chưa thể hiện một điểm gấp đủ rõ để xác định riêng k = 2 là lựa chọn tối ưu theo phương pháp Elbow.

Trong cùng không gian log-RFM chuẩn hóa, Silhouette của K-Means đạt giá trị cao nhất trong lưới khảo sát tại k = 2, sau đó giảm khi tăng số cụm. Kết hợp với quy mô và khả năng diễn giải của hai nhóm, kết quả này hỗ trợ lựa chọn phân khúc ở mức khái quát. Lựa chọn vẫn phụ thuộc mục tiêu ứng dụng và phạm vi số cụm đã khảo sát.

### 2.3. So sánh chất lượng nội tại

Silhouette của một điểm được xác định bởi `s = (b − a) / max(a, b)`, trong đó a là khoảng cách trung bình đến các điểm cùng cụm và b là khoảng cách trung bình nhỏ nhất đến một cụm khác. Silhouette lớn hơn thể hiện sự gắn kết và phân tách thuận lợi hơn theo thước đo này. Dunn được tính bằng khoảng cách nhỏ nhất giữa hai cụm chia cho đường kính lớn nhất trong một cụm. Dunn lớn hơn thể hiện sự phân tách tốt hơn theo các khoảng cách cực trị.

**Bảng 3. So sánh hai thuật toán tại k = 2 trên log-RFM chuẩn hóa**

| Thuật toán | Silhouette | Dunn | Davies–Bouldin | Calinski–Harabasz |
| --- | --- | --- | --- | --- |
| K-Means | 0,432769 | 0,002844 | 0,890383 | 4.373,792977 |
| Agglomerative | 0,434259 | 0,01062 | 0,848656 | 3.847,444737 |

Agglomerative có Silhouette cao hơn K-Means khoảng 0,00149, đồng thời có Dunn cao hơn và Davies–Bouldin thấp hơn. K-Means đạt Calinski–Harabasz cao hơn. Như vậy, kết quả xếp hạng thay đổi theo chỉ số được sử dụng; chưa có một thuật toán vượt trội trên tất cả tiêu chí.

Giá trị Dunn của cả hai phương pháp đều nhỏ, cho thấy khoảng cách cực tiểu giữa các cụm còn nhỏ so với độ phân tán lớn nhất trong cụm. Do Dunn nhạy với điểm ngoại lệ và các cặp điểm gần ranh giới, chỉ số này được diễn giải cùng Silhouette và hồ sơ RFM. Chênh lệch Silhouette giữa hai thuật toán chưa được kiểm định về ý nghĩa thống kê.

### 2.4. Quy mô và đặc điểm các phân khúc

**Bảng 4. Hồ sơ RFM của hai cụm K-Means**

| Phân khúc | Số khách | Tỷ lệ | Recency trung vị (ngày) | Frequency trung vị (hóa đơn) | Monetary trung vị |
|---|---:|---:|---:|---:|---:|
| Mua không thường xuyên (`occasional`) | 2.672 | 61,65% | 97 | 1 | 356,915 |
| Mua tích cực (`engaged`) | 1.662 | 38,35% | 17 | 6 | 2.041,33 |

Nhóm mua tích cực có thời gian từ lần mua gần nhất ngắn hơn, số hóa đơn cao hơn và tổng giá trị mua lớn hơn. Nhóm mua không thường xuyên chiếm tỷ trọng khách hàng lớn hơn nhưng có mức độ mua thấp hơn trong thời gian quan sát. Sự khác biệt đồng thời trên cả ba đặc trưng giúp kết quả phân cụm có thể diễn giải theo hành vi mua sắm.

Tên gọi hai nhóm phản ánh hồ sơ RFM trong bộ dữ liệu. Việc xác định lòng trung thành, nguy cơ rời bỏ hoặc giá trị lâu dài của khách hàng cần thêm thông tin và thời gian quan sát.

### 2.5. Độ ổn định và mức độ chồng lấn

Khi thay đổi hạt giống khởi tạo sang 0, 21 và 84, chỉ số Adjusted Rand Index (ARI) nhỏ nhất so với kết quả tại hạt giống 42 đạt 0,999074. Cấu hình K-Means được chọn do đó có mức ổn định cao đối với các khởi tạo đã khảo sát.

Giữa K-Means và Agglomerative, 3.783 trong số 4.334 khách hàng được ghép vào các nhóm tương ứng, đạt tỷ lệ đồng thuận 87,29%; ARI giữa hai phân hoạch là 0,550240. Đây là mức tương đồng giữa hai kết quả phân cụm. Độ chính xác so với nhãn thực tế chưa xác định được do thiếu nhãn chuẩn.

Có 35 khách hàng có Silhouette âm, đều thuộc nhóm mua tích cực, tương ứng khoảng 2,11% số khách của nhóm này. Các điểm trên cho thấy ranh giới phân khúc còn chồng lấn. Độ ổn định theo khởi tạo và mức đồng thuận giữa thuật toán cần được xem xét riêng với độ ổn định khi dữ liệu thay đổi theo thời gian.

## 3. Đánh giá khai phá luật kết hợp

### 3.1. Điều kiện thực nghiệm

Các cách triển khai được so sánh gồm Apriori sử dụng bitmap, Apriori truyền thống và FP-Growth. Việc khai phá sử dụng cùng tập 19.773 giỏ hàng và bảy ngưỡng support: 0,3%; 0,5%; 0,75%; 1%; 1,5%; 2% và 3%. Ngưỡng confidence gồm 0,3; 0,4; 0,5; 0,6 và 0,7, tạo thành 35 cặp tham số.

Cấu hình tham chiếu sử dụng support tối thiểu 1%, confidence tối thiểu 0,5 và lift tối thiểu 1. Vế kết luận của luật gồm một sản phẩm; độ dài tập phổ biến không bị giới hạn trong thực nghiệm chính. Tại cấu hình này, kết quả gồm 2.007 tập phổ biến và 882 luật.

### 3.2. Tính nhất quán và hiệu năng thuật toán

Các cách triển khai cho kết quả trùng khớp về tập phổ biến và số giỏ hỗ trợ khi sử dụng cùng dữ liệu và ngưỡng. Điều này cho phép so sánh hiệu năng trong cùng một nhiệm vụ khai phá.

**Bảng 5. Kết quả đo hiệu năng tại support tối thiểu 1%**

| Thuật toán | Thời gian (giây) | Số lần đo | Số tập phổ biến | Đỉnh cấp phát Python (MB) |
| --- | --- | --- | --- | --- |
| Apriori (bitmap) | 0,492141 | 3 | 2.007 | 11,703041 |
| FP-Growth | 2,770555 | 3 | 2.007 | 86,633873 |
| Apriori (classic) | 3,510938 | 3 | 2.007 | 52,147179 |

Nguồn: bảng đo hiệu năng của nhóm tại `results/metrics/association/benchmark.csv`. Thời gian trong bảng là trung vị của ba lần đo, chỉ bao gồm khai phá tập phổ biến.

Apriori sử dụng bitmap có thời gian khoảng 0,492 giây, thấp hơn FP-Growth và Apriori truyền thống trong cấu hình này. Lợi thế ghi nhận được gắn với cách biểu diễn và triển khai cụ thể: phép toán bitmap, cấu trúc FP-tree bằng Python và cách quét giỏ truyền thống. Kết quả thực nghiệm chưa đủ để suy rộng thứ hạng tốc độ cho mọi bộ dữ liệu hoặc mọi cách cài đặt.

Lượng bộ nhớ được đo bằng `tracemalloc`, phản ánh đỉnh cấp phát bộ nhớ Python trong phạm vi theo dõi. Chỉ số này chưa đại diện cho toàn bộ bộ nhớ của tiến trình. Các phép đo lặp lại trong môi trường đánh giá được lưu riêng để tránh trộn thời gian thu được ở các môi trường khác nhau.

### 3.3. Độ nhạy đối với ngưỡng khai phá

**Bảng 6. Số tập phổ biến và số luật theo ngưỡng support tại confidence tối thiểu 0,5**

| Ngưỡng support | Số tập phổ biến | Số luật |
| --- | --- | --- |
| 0,003 | 174.563 | 430.858 |
| 0,005 | 17.080 | 17.206 |
| 0,0075 | 4.506 | 2.867 |
| 0,01 | 2.007 | 882 |
| 0,015 | 757 | 206 |
| 0,02 | 389 | 58 |
| 0,03 | 142 | 14 |

Khi giảm support từ 3% xuống 0,3%, số tập phổ biến tăng từ 142 lên 174.563 và số luật tăng từ 14 lên 430.858. Ngưỡng thấp làm xuất hiện thêm nhiều tổ hợp ít phổ biến, đồng thời làm tăng chi phí tính toán và khối lượng kết quả cần phân tích. Vì vậy, số luật lớn cần được đánh giá cùng số giỏ hỗ trợ, độ tin cậy và mục đích sử dụng.

Ngưỡng support 1% tạo ra một tập kết quả nhỏ hơn đáng kể so với các ngưỡng thấp, thuận lợi cho việc khảo sát và đối chiếu trong phạm vi đề tài. Đây là cấu hình tham chiếu của thực nghiệm; việc xác định ngưỡng phù hợp trong triển khai thực tế còn phụ thuộc quy mô giao dịch và yêu cầu nghiệp vụ.

### 3.4. Phân tích các luật tiêu biểu

Với N giỏ hàng, gọi n(A), n(B) và n(A ∪ B) lần lượt là số giỏ chứa đầy đủ các sản phẩm thuộc A, B và cả hai vế. Các thước đo được xác định như sau:

- `support(A ⇒ B) = n(A ∪ B) / N`.
- `confidence(A ⇒ B) = n(A ∪ B) / n(A)`.
- `lift(A ⇒ B) = confidence(A ⇒ B) / [n(B) / N]`.

Support thể hiện tỷ lệ giỏ hỗ trợ luật; confidence thể hiện tỷ lệ giỏ có B trong số các giỏ có A; lift so sánh mức đồng xuất hiện với mức kỳ vọng theo giả thiết độc lập.

**Bảng 7. Một số luật có số giỏ hỗ trợ cao trong tập tham chiếu**

| Tiền đề | Kết luận | Số giỏ hỗ trợ | Support | Confidence | Lift |
| --- | --- | --- | --- | --- | --- |
| 22386 | 85099B | 825 | 0,041724 | 0,67734 | 6,411222 |
| 22697 | 22699 | 767 | 0,03879 | 0,757157 | 14,057525 |
| 22699 | 22697 | 767 | 0,03879 | 0,720188 | 14,057525 |
| 21931 | 85099B | 724 | 0,036616 | 0,611486 | 5,7879 |
| 22411 | 85099B | 680 | 0,03439 | 0,578723 | 5,477787 |

Luật `22386 ⇒ 85099B` được hỗ trợ bởi 825 giỏ, có support khoảng 4,17%, confidence 67,73% và lift 6,41. Trong các giỏ chứa sản phẩm 22386, khoảng 67,73% đồng thời chứa sản phẩm 85099B. Lift lớn hơn 1 cho thấy mối liên hệ đồng mua dương trong dữ liệu quan sát.

Hai luật `22697 ⇒ 22699` và `22699 ⇒ 22697` có cùng số giỏ hỗ trợ và lift, nhưng confidence khác nhau do số giỏ chứa mỗi sản phẩm khác nhau. Ví dụ này cho thấy hướng của luật ảnh hưởng đến cách diễn giải khả năng mua kèm.

Các luật trên cung cấp ứng viên để khảo sát bố trí sản phẩm hoặc bán chéo. Việc áp dụng cần xem xét thêm tính sẵn có của hàng hóa, biên lợi nhuận và kết quả thử nghiệm thực tế.

### 3.5. Giao dịch null và các thước đo bổ sung

Đối với một luật A ⇒ B, giao dịch null là giỏ không chứa đầy đủ tập A và cũng không chứa đầy đủ tập B. Số giỏ này được xác định bởi `N − n(A) − n(B) + n(A ∪ B)`. Trong 882 luật tham chiếu, trung vị tỷ lệ giỏ null là 93,60%; có 773 luật có tỷ lệ này lớn hơn 90%.

Lift phụ thuộc tổng số giỏ, do đó có thể thay đổi khi bổ sung các giao dịch null. Hai thước đo bổ sung được sử dụng là:

- `Kulczynski = 0,5 × [P(B | A) + P(A | B)]`, biểu thị trung bình của hai xác suất có điều kiện.
- `IR = |n(A) − n(B)| / [n(A) + n(B) − n(A ∪ B)]`, biểu thị mức bất cân bằng về độ phổ biến giữa hai vế.

Cả Kulczynski và IR đều bất biến khi chỉ bổ sung giao dịch null. Trung vị Kulczynski của tập luật tham chiếu là 0,4436 và trung vị IR là 0,5289.

**Bảng 8. Các thước đo bổ sung của những luật tiêu biểu**

| Tiền đề | Kết luận | Kulczynski | IR | Tỷ lệ giỏ null |
| --- | --- | --- | --- | --- |
| 22386 | 85099B | 0,536133 | 0,350927 | 0,874475 |
| 22697 | 22699 | 0,738672 | 0,039664 | 0,933697 |
| 22699 | 22697 | 0,738672 | 0,039664 | 0,933697 |
| 21931 | 85099B | 0,479032 | 0,355041 | 0,871087 |
| 22411 | 85099B | 0,452119 | 0,353715 | 0,869317 |

![Hình 2. Phân bố tỷ lệ giỏ null, Kulczynski và Imbalance Ratio của tập luật tham chiếu](../results/evaluation/course_metrics/null_kulc_ir.png)

Cặp sản phẩm 22697 và 22699 có Kulczynski khoảng 0,739 và IR khoảng 0,040, thể hiện mối liên hệ hai chiều tương đối cân bằng. Trong khi đó, luật `22386 ⇒ 85099B` có Kulczynski khoảng 0,536 và IR khoảng 0,351. Việc kết hợp các thước đo giúp phân biệt mức đồng mua với ảnh hưởng của độ phổ biến từng vế, thay vì chỉ dựa trên lift.

## 4. Đánh giá kết hợp phân cụm và luật kết hợp

### 4.1. Độ bao phủ và cơ sở so sánh

Sau khi ghép dữ liệu theo `CustomerID`, có 18.402 trong số 19.773 hóa đơn được gán nhãn phân khúc, tương ứng 93,07%. Có 1.371 hóa đơn thiếu định danh không được gán cụm nhưng vẫn tham gia tập toàn cục.

Bốn phạm vi được đối chiếu gồm toàn bộ hóa đơn (`all`), các hóa đơn có định danh (`known_id`), nhóm mua tích cực (`engaged`) và nhóm mua không thường xuyên (`occasional`). Phạm vi `known_id` giúp phân biệt ảnh hưởng của việc loại hóa đơn thiếu định danh với ảnh hưởng của việc chia khách hàng thành các cụm.

**Bảng 9. Kết quả khai phá theo phạm vi dữ liệu và cách đặt ngưỡng hỗ trợ**

| Phạm vi | Số hóa đơn | Số khách định danh | Số giỏ tối thiểu (1%) | Số luật (1%) | Số luật (≥185 giỏ) |
| --- | --- | --- | --- | --- | --- |
| Toàn bộ hóa đơn | 19.773 | 4.334 | 198 | 882 | 1.188 |
| Hóa đơn có định danh | 18.402 | 4.334 | 185 | 325 | 325 |
| Mua tích cực | 13.964 | 1.662 | 140 | 567 | 220 |
| Mua không thường xuyên | 4.438 | 2.672 | 45 | 94 | 0 |

Trong bảng, số khách của phạm vi toàn cục là số khách xác định được từ các hóa đơn có `CustomerID`; các khách không có định danh chưa thể đếm riêng. Các luật đều sử dụng confidence tối thiểu 0,5, lift tối thiểu 1 và vế kết luận gồm một sản phẩm. Hai cột số luật tương ứng với support tối thiểu 1% trong từng phạm vi và số giỏ hỗ trợ cố định tối thiểu 185.

### 4.2. Khác biệt giữa các tập luật

Ở support tối thiểu 1%, nhóm mua tích cực có 567 luật và nhóm mua không thường xuyên có 94 luật. Hai nhóm có 78 luật chung; 489 luật chỉ vượt ngưỡng trong nhóm mua tích cực và 16 luật chỉ vượt ngưỡng trong nhóm mua không thường xuyên. Hợp hai tập gồm 583 luật, với chỉ số Jaccard khoảng 0,1338.

Kết quả phản ánh khác biệt về các tổ hợp đủ phổ biến trong từng nhóm. Một luật chỉ vượt ngưỡng trong một cụm vẫn có thể có giao dịch hỗ trợ ở cụm còn lại. Vì vậy, việc xác định một luật đặc trưng cần dựa trên các chỉ số được tính lại trên cả hai phạm vi, thay vì chỉ dựa vào sự có mặt trong danh sách kết quả.

### 4.3. Ảnh hưởng của quy mô và ngưỡng hỗ trợ

Support 1% tương ứng với ít nhất 140 giỏ ở nhóm mua tích cực và 45 giỏ ở nhóm mua không thường xuyên. Khi cố định cùng mức hỗ trợ tối thiểu 185 giỏ, số luật còn lại lần lượt là 220 và 0. Số luật do đó chịu tác động đáng kể của quy mô dữ liệu và cách lựa chọn ngưỡng.

Hợp 1.003 luật được khai phá từ bốn phạm vi đã được tính lại số giỏ hỗ trợ và các thước đo trên từng phạm vi. Cách đối chiếu này giúp giữ lại cả các luật chỉ đạt ngưỡng trong một nhóm. Kết quả cho thấy khai phá theo cụm cung cấp mô tả chi tiết hơn về hành vi mua hàng, trong khi việc đánh giá lợi ích gợi ý sản phẩm cần thêm một thiết kế thực nghiệm theo nhiệm vụ đó.

## 5. Khảo sát độ ổn định theo thời gian

Dữ liệu được sắp theo thời gian hóa đơn và chia thành hai phần gồm 9.886 và 9.887 giỏ. Thời điểm cuối của phần đầu là 12 giờ 51 phút ngày 07/07/2011. Với cùng bộ ngưỡng khai phá, hai phần lần lượt tạo ra 927 và 2.552 luật; Jaccard giữa hai tập luật đạt 0,1455.

Trong các luật tìm được ở giai đoạn đầu, 47,68% tiếp tục vượt toàn bộ ngưỡng ở giai đoạn sau. Khi tính lại các chỉ số của chính tập luật đầu kỳ trên dữ liệu cuối kỳ, 90,08% vẫn có confidence tối thiểu 0,5 và toàn bộ có lift lớn hơn 1.

Sự khác biệt giữa hai kết quả cho thấy một luật có thể duy trì liên hệ đồng mua nhưng không còn đạt ngưỡng support. Danh sách luật vì thế cần được cập nhật khi cơ cấu giỏ hàng thay đổi. Đây là khảo sát độ ổn định trên dữ liệu lịch sử; hiệu quả của hệ thống gợi ý trong triển khai tương lai chưa được đo trong thực nghiệm này.

## 6. Các ràng buộc thực tế ngoài dữ liệu

### 6.1. Tồn kho và khả năng cung ứng

Bộ dữ liệu không cung cấp số lượng tồn kho hoặc thời điểm hết hàng. Một tổ hợp có mức đồng mua cao chỉ có thể được sử dụng cho bán chéo khi các sản phẩm liên quan còn sẵn. Bên cạnh đó, việc không ghi nhận một sản phẩm trong giỏ có thể liên quan đến khả năng cung ứng. Thông tin giao dịch hiện tại chưa đủ để phân biệt ảnh hưởng này với nhu cầu của khách hàng.

### 6.2. Chi phí và biên lợi nhuận

Đơn giá bán chưa phản ánh đầy đủ giá vốn, chi phí lưu kho, vận chuyển và khuyến mãi. Vì vậy, luật có lift hoặc confidence cao chưa đủ để xác định tổ hợp mang lại lợi nhuận cao. Ứng dụng thực tế cần kết hợp mức liên hệ mua kèm với giá trị kinh tế của từng phương án bán hàng.

### 6.3. Khuyến mãi và mức tiếp xúc chiến dịch

Dữ liệu không có thông tin về chiến dịch khuyến mãi, sản phẩm từng được gợi ý hoặc mức tiếp xúc của khách hàng. Một số mối liên hệ đồng mua có thể chịu ảnh hưởng của hoạt động bán hàng tại thời điểm quan sát. Để xác định tác động của gợi ý hoặc khuyến mãi, cần bổ sung thông tin chiến dịch và thực nghiệm có nhóm đối chứng.

## 7. Hạn chế và hướng phát triển

Về dữ liệu, nghiên cứu sử dụng lịch sử giao dịch từ một nguồn và chỉ biểu diễn khách hàng bằng ba đặc trưng RFM. Các giá trị ngoại lệ được giữ lại; Monetary chưa trừ hoàn trả; một phần giao dịch thiếu định danh. Việc loại bản ghi trùng dựa trên giả định ghi lặp do dữ liệu không có mã định danh riêng cho từng dòng. Những đặc điểm này có thể ảnh hưởng đến hồ sơ khách hàng và khả năng khái quát hóa kết quả.

Về thực nghiệm, số cụm và ngưỡng khai phá mới được khảo sát trong một lưới hữu hạn. Kiểm tra khởi tạo chưa bao quát biến động dữ liệu, còn xu hướng phân cụm chưa được kiểm tra trực tiếp bằng một phương pháp chuyên biệt. Các phân tích khác biệt giữa phân khúc mang tính khám phá do cụm và luật cùng được xác định từ dữ liệu quan sát. Kiểm tra tái lập xác nhận tính nhất quán của kết quả tính toán, còn chất lượng ứng dụng cần được đánh giá theo mục tiêu sử dụng.

Hướng phát triển gồm mở rộng đặc trưng khách hàng, khảo sát cửa sổ thời gian khác nhau và bổ sung dữ liệu tồn kho, chi phí, khuyến mãi. Nếu phát triển hệ thống gợi ý, cần xây dựng mô hình đối chứng, chia dữ liệu theo thời gian trước các bước học và lựa chọn tham số, sau đó đánh giá trên dữ liệu ngoài mẫu. Thử nghiệm kinh doanh có đối chứng là bước cần thiết để đo ảnh hưởng đến tỷ lệ mua hoặc lợi nhuận.

## 8. Kết luận

K-Means trên log-RFM chuẩn hóa tạo ra hai phân khúc có quy mô đủ lớn và hồ sơ hành vi khác nhau rõ ràng về trung vị RFM. Kết quả ổn định đối với các khởi tạo đã thử, đồng thời vẫn tồn tại các điểm chồng lấn ở ranh giới. Agglomerative đạt kết quả thuận lợi hơn trên một số chỉ số nội tại, cho thấy lựa chọn thuật toán cần gắn với nhiều tiêu chí.

Các cách triển khai Apriori và FP-Growth cho kết quả nhất quán khi sử dụng cùng dữ liệu và ngưỡng. Apriori dùng bitmap đạt thời gian thấp hơn trong cấu hình tham chiếu của đề tài. Số lượng và đặc điểm luật thay đổi đáng kể theo ngưỡng support; việc diễn giải cần kết hợp số giỏ hỗ trợ, confidence, lift và các thước đo bổ sung.

Khai phá theo phân khúc giúp làm rõ các tổ hợp vượt ngưỡng ở từng nhóm khách hàng. Tuy nhiên, quy mô nhóm, tần suất mua và cách chọn ngưỡng có ảnh hưởng lớn đến kết quả so sánh. Các phát hiện hiện tại hỗ trợ phân tích hành vi và xây dựng giả thuyết ứng dụng; lợi ích về chất lượng gợi ý, doanh thu hoặc lợi nhuận cần được xác minh bằng thực nghiệm tiếp theo.

## 9. Nguồn số liệu và tài liệu tham chiếu

Các bảng số liệu được tổng hợp từ kết quả thực nghiệm trong `results/metrics/` và kết quả kiểm chứng trong `results/evaluation/`. Thiết kế đánh giá được mô tả trong [phương pháp đánh giá thực nghiệm](evaluation_methodology.md). Cấu hình, cách đo và các phân tích bổ sung được trình bày trong [phụ lục kỹ thuật](evaluation_technical_appendix.md).

Tài liệu lý thuyết sử dụng gồm *Chap2 – Data*, *Chap4 – Pattern Mining Basic* và *Chap8 – Cluster Analysis* trong bộ bài giảng môn Khai phá dữ liệu do giảng viên cung cấp.
