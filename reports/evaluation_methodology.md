# PHƯƠNG PHÁP ĐÁNH GIÁ THỰC NGHIỆM

## 1. Mục tiêu nghiên cứu

Đánh giá thực nghiệm được thực hiện nhằm xác định chất lượng phân cụm khách hàng, tính nhất quán và hiệu năng của các thuật toán khai phá luật kết hợp, đồng thời phân tích khả năng mô tả hành vi mua hàng khi kết hợp hai phương pháp. Ba câu hỏi nghiên cứu được xem xét gồm:

1. Các nhóm khách hàng hình thành từ đặc trưng RFM có mức độ gắn kết, phân tách và khả năng diễn giải như thế nào?
2. Các cách triển khai Apriori và FP-Growth có tạo ra kết quả nhất quán trên cùng dữ liệu và ngưỡng khai phá hay không, và chi phí thực thi khác nhau ra sao?
3. Luật kết hợp theo phân khúc khác luật toàn cục ở mức nào, và kết luận chịu ảnh hưởng như thế nào bởi quy mô nhóm, ngưỡng hỗ trợ và thời gian quan sát?

Nghiên cứu sử dụng đánh giá định lượng kết hợp phân tích hồ sơ khách hàng và ý nghĩa của các luật. Khả năng tái tạo kết quả tính toán được xem xét riêng với chất lượng mô hình và giá trị ứng dụng.

## 2. Dữ liệu và đơn vị phân tích

Bộ dữ liệu ban đầu có 541.909 dòng và 8 thuộc tính. Sau tiền xử lý, tập dữ liệu mua hàng hợp lệ gồm 522.571 dòng, 19.773 hóa đơn, 3.913 mã sản phẩm và 4.334 khách hàng có định danh.

**Bảng 1. Đơn vị phân tích trong từng nội dung đánh giá**

| Nội dung | Đơn vị phân tích | Biểu diễn |
|---|---|---|
| Phân cụm khách hàng | Một khách hàng có định danh | Ba đặc trưng Recency, Frequency và Monetary |
| Luật kết hợp toàn cục | Một hóa đơn | Tập các mã sản phẩm xuất hiện trong hóa đơn |
| Luật kết hợp theo phân khúc | Một hóa đơn ghép được nhãn khách hàng | Tập sản phẩm, phân theo nhãn cụm |
| Phân tích bổ sung theo khách hàng | Một khách hàng có định danh | Tập sản phẩm từng được khách mua trong cửa sổ quan sát |

Recency được tính bằng số ngày từ lần mua gần nhất đến ngày tham chiếu 10/12/2011. Frequency là số hóa đơn khác nhau của khách hàng; Monetary là tổng giá trị mua hàng hợp lệ được giữ lại sau làm sạch. Monetary chưa trừ các khoản hoàn trả.

Khi xây dựng giỏ hàng, mỗi mã sản phẩm chỉ được tính một lần trong một hóa đơn. Các hóa đơn thiếu định danh vẫn tham gia khai phá toàn cục nhưng không được gán phân khúc. Phân tích theo giỏ khách hàng được báo cáo riêng vì phản ánh sự có mặt trong lịch sử mua, khác với đồng mua trong cùng hóa đơn.

## 3. Thiết kế thực nghiệm

### 3.1. Phân cụm khách hàng

Hai phương án biểu diễn đặc trưng được khảo sát là chuẩn hóa trực tiếp RFM và biến đổi `log1p` trước khi chuẩn hóa. Mỗi phương án được áp dụng cho K-Means và Agglomerative Clustering với số cụm từ 2 đến 8. Lưới thực nghiệm gồm 28 cấu hình.

K-Means sử dụng khởi tạo `k-means++`, 20 lần khởi tạo, hạt giống ngẫu nhiên 42, tối đa 300 vòng lặp và ngưỡng hội tụ 10⁻⁴. Agglomerative sử dụng liên kết Ward và khoảng cách Euclidean. Mã khách hàng chỉ đóng vai trò khóa liên kết, không tham gia tính khoảng cách.

Chất lượng được phân tích đồng thời theo chỉ số nội tại, kích thước cụm và hồ sơ RFM. Các chỉ số được đối chiếu giữa hai thuật toán trên cùng không gian đặc trưng. SSE theo số cụm được khảo sát riêng cho từng phương án biến đổi dữ liệu.

Độ ổn định khởi tạo của cấu hình K-Means được chọn được kiểm tra thêm với các hạt giống 0, 21 và 84, lấy kết quả tại hạt giống 42 làm mốc. Nhãn cụm được ghép theo mức tương ứng trước khi so sánh do các giá trị nhãn không mang thứ hạng cố định.

### 3.2. Khai phá luật kết hợp

Ba cách triển khai được đối chiếu gồm Apriori sử dụng bitmap, Apriori truyền thống và FP-Growth. Cùng tập giỏ hàng và cùng ngưỡng support được sử dụng khi so sánh tập phổ biến.

**Bảng 2. Tham số khảo sát luật kết hợp**

| Tham số | Giá trị |
|---|---|
| Support tối thiểu | 0,3%; 0,5%; 0,75%; 1%; 1,5%; 2%; 3% |
| Confidence tối thiểu | 0,3; 0,4; 0,5; 0,6; 0,7 |
| Cấu hình tham chiếu | Support ≥ 1%, confidence ≥ 0,5, lift ≥ 1 |
| Độ dài vế kết luận | Một sản phẩm |
| Độ dài tập phổ biến trong thực nghiệm chính | Không áp dụng giới hạn |

Lưới support và confidence gồm 35 cặp tham số. Tính nhất quán được kiểm tra trên nội dung từng tập phổ biến, từng luật và số giỏ hỗ trợ. Việc so sánh không chỉ dựa trên tổng số kết quả vì hai tập khác nhau vẫn có thể có cùng số phần tử.

### 3.3. Kết hợp phân cụm và luật kết hợp

Nhãn cụm được liên kết với giao dịch bằng `CustomerID`. Bốn phạm vi dữ liệu được sử dụng là toàn bộ hóa đơn, hóa đơn có định danh, nhóm mua tích cực và nhóm mua không thường xuyên. Phạm vi hóa đơn có định danh đóng vai trò đối chiếu để phân biệt ảnh hưởng của việc thiếu mã khách hàng với ảnh hưởng của phân cụm.

Luật được khai phá bằng hai cách đặt ngưỡng hỗ trợ: support tương đối 1% trong từng phạm vi và số giỏ hỗ trợ tuyệt đối tối thiểu 185. Confidence tối thiểu 0,5, lift tối thiểu 1 và vế kết luận gồm một sản phẩm được giữ cố định. Hợp các luật tìm được ở các phạm vi tiếp tục được tính lại chỉ số trên từng phạm vi để phân tích cả những luật chỉ vượt ngưỡng trong một nhóm.

## 4. Các tiêu chí đánh giá

**Bảng 3. Vai trò của các thước đo**

| Nhóm | Thước đo | Ý nghĩa sử dụng |
|---|---|---|
| Phân cụm | SSE và đường Elbow | Khảo sát độ phân tán quanh tâm theo số cụm |
| Phân cụm | Silhouette | Kết hợp mức gắn kết trong cụm và phân tách với cụm gần nhất |
| Phân cụm | Dunn | So sánh khoảng cách cực tiểu giữa cụm với đường kính cực đại trong cụm |
| Phân cụm | Davies–Bouldin và Calinski–Harabasz | Bổ sung góc nhìn về độ phân tán và tách biệt |
| Phân cụm | ARI và tỷ lệ đồng thuận | So sánh phân hoạch giữa khởi tạo hoặc thuật toán |
| Luật kết hợp | Số giỏ hỗ trợ và support | Đo mức phổ biến của tổ hợp |
| Luật kết hợp | Confidence và lift | Đo liên hệ có hướng và mức đồng xuất hiện so với giả thiết độc lập |
| Luật kết hợp | Kulczynski và Imbalance Ratio | Xem xét liên hệ hai chiều và chênh lệch độ phổ biến giữa hai vế |
| Tích hợp | Độ bao phủ nhãn | Xác định phần hóa đơn tham gia phân tích theo cụm |
| Tích hợp | Jaccard giữa các tập luật | Đo mức trùng lặp của danh sách luật vượt ngưỡng |

Do chưa có nhãn phân khúc chuẩn, đánh giá phân cụm chủ yếu dựa trên cấu trúc nội tại và khả năng diễn giải. Tỷ lệ đồng thuận giữa hai thuật toán được sử dụng để mô tả mức tương đồng của phân hoạch; độ chính xác theo nhãn thực tế chưa xác định được.

Đối với luật kết hợp, các chỉ số được phân tích cùng số giỏ và mẫu số tương ứng. Lift cao chưa đủ để xác định giá trị ứng dụng nếu mức hỗ trợ thấp hoặc hai vế có độ phổ biến chênh lệch lớn.

## 5. Kiểm chứng kết quả và đo hiệu năng

### 5.1. Kiểm chứng tính nhất quán

Kết quả được tái tạo từ dữ liệu gốc bằng các hàm tiền xử lý và thuật toán đã sử dụng trong nghiên cứu. Mã băm được dùng để xác định dữ liệu đầu vào và ghi nhận tính nhất quán của các tệp cấu hình, kết quả.

Các phép đối chiếu phân biệt dữ liệu đếm với số thực. Số giỏ hỗ trợ và tập mã sản phẩm được so sánh chính xác. Các chỉ số số thực được so sánh với ngưỡng sai số số học đã khai báo. Riêng các chỉ số phân cụm tổng hợp sử dụng sai số tương đối 10⁻⁷ và sai số tuyệt đối 10⁻⁸; việc đối chiếu các chỉ số luật được đếm lại sử dụng sai số tương đối 10⁻⁵ và sai số tuyệt đối 10⁻⁸.

Các bảng được ghép theo khóa định danh cấu hình hoặc nội dung luật, thay vì dựa trên thứ tự dòng. Bản ghi trùng khóa hoặc thiếu cấu hình được phát hiện trước khi tổng hợp. Các kiểm tra phần mềm xác nhận logic tính toán và trạng thái thực thi; chất lượng mô hình được xem xét bằng các tiêu chí ở mục 4.

### 5.2. Thời gian và bộ nhớ

Phép đo hiệu năng chính sử dụng kết quả đo của cùng môi trường thực nghiệm. Thời gian khai phá tập phổ biến được tách khỏi thời gian sinh luật. Các lần đo lại trong môi trường đánh giá được lưu riêng và không gộp với phép đo nguồn để tính tỷ lệ tăng tốc.

Thời gian được tổng hợp bằng trung vị các lượt đo hiện có. Apriori bitmap và FP-Growth trong phép đo nguồn được lặp ba lần ở mỗi ngưỡng. Apriori truyền thống được đo một lần tại support 0,3% theo quy tắc dừng lặp khi lần đầu vượt 15 giây; các ngưỡng còn lại được đo ba lần.

Lượng bộ nhớ được ghi nhận bằng `tracemalloc`, phản ánh đỉnh cấp phát bộ nhớ Python trong phạm vi theo dõi. Nghiên cứu chưa có phép đo toàn bộ bộ nhớ thường trú của tiến trình. Những ô chưa có phép đo được giữ ở trạng thái thiếu.

## 6. Khảo sát độ ổn định

Độ ổn định theo thời gian được khảo sát bằng cách sắp xếp hóa đơn theo thời điểm và chia thành hai phần gồm 9.886 và 9.887 giỏ. Thời điểm cuối của phần đầu là 12 giờ 51 phút ngày 07/07/2011. Hai nội dung được phân tích riêng là mức trùng lặp của các tập luật vượt ngưỡng và chỉ số của tập luật đầu kỳ khi được tính lại trên cuối kỳ.

Đối với phân tích theo phân khúc, bootstrap theo khách hàng và phân hoạch khách hàng ngẫu nhiên được dùng bổ sung để khảo sát biến động của kết quả. Phân tích theo giỏ khách hàng tiếp tục xem xét số mã hàng đã mua và số hóa đơn. Các phân tích này mang tính khám phá do cụm, luật và một số lựa chọn đánh giá cùng dựa trên dữ liệu quan sát.

## 7. Môi trường thực nghiệm và giới hạn thiết kế

Môi trường đánh giá được ghi nhận sử dụng Python 3.11.9, NumPy 2.4.1, pandas 2.3.3, SciPy 1.17.0 và scikit-learn 1.8.0. Cấu hình thuật toán, các bảng thực nghiệm và thông tin phiên bản được lưu cùng kết quả nhằm hỗ trợ đối chiếu.

Bộ dữ liệu chưa cung cấp nhãn phân khúc chuẩn, thông tin tồn kho, giá vốn hoặc mức tiếp xúc với chiến dịch. Các kết quả do đó hỗ trợ mô tả hành vi và hình thành giả thuyết ứng dụng. Hiệu quả của hệ thống gợi ý, tác động đến doanh thu hoặc lợi nhuận cần được đánh giá bằng thiết kế ngoài mẫu hoặc thử nghiệm có đối chứng.

Kết quả thực nghiệm được trình bày trong [báo cáo đánh giá](evaluation_results.md); các phân tích bổ sung và giới hạn suy luận được trình bày trong [phụ lục kỹ thuật](evaluation_technical_appendix.md).
