# PHỤ LỤC KỸ THUẬT: KIỂM CHỨNG VÀ PHÂN TÍCH BỔ SUNG

## 1. Dữ liệu và cơ sở đối chiếu

Phụ lục trình bày các thông tin phục vụ kiểm chứng kết quả, phân tích độ ổn định và giới hạn của những phép suy luận bổ sung. Các phân tích chính sử dụng giỏ hóa đơn; phân tích theo khách hàng được xác định riêng theo đơn vị một khách hàng trong toàn bộ cửa sổ quan sát.

Tệp dữ liệu gốc có mã SHA-256 `5c1b5517919301b1da060b3dc486614f487da43515a9b2a52709e2b04d5da575`. Quá trình tiền xử lý tái tạo 522.571 dòng hợp lệ, 19.773 giỏ hàng, 3.913 mã sản phẩm và 4.334 khách hàng có định danh. Tệp dữ liệu sạch tái tạo có cùng mã băm với tệp được sử dụng cho khai phá luật kết hợp.

Việc đối chiếu phân cụm xác nhận 28/28 cấu hình khớp chỉ số và hồ sơ cụm. Các kiểm tra về luật kết hợp và phân tích tích hợp thỏa mãn 71/71 điều kiện. Bộ kiểm thử đánh giá được ghi nhận có 24 trường hợp, với trạng thái thành công. Các chỉ số chất lượng mô hình được phân tích riêng trong báo cáo kết quả chính.

## 2. Quy ước tính khoảng cách và SSE

Các khoảng cách dùng để so sánh hai mô hình cuối được tính trong không gian log-RFM chuẩn hóa, trên toàn bộ 4.334 khách hàng. Dunn sử dụng khoảng cách Euclidean nhỏ nhất giữa các cụm chia cho đường kính Euclidean lớn nhất trong một cụm.

SSE tính tại các tâm của mô hình K-Means được khớp lại là 6.469,80636, trùng với inertia đã lưu trong sai số số học của phép đối chiếu. Khi lấy trung bình các điểm thuộc từng nhóm theo nhãn cuối để tính lại tâm, SSE là 6.469,791339.

Chênh lệch nhỏ giữa hai giá trị liên quan quy ước tâm sử dụng sau khi thuật toán dừng theo ngưỡng hội tụ. Hai giá trị được lưu riêng tại `results/evaluation/course_metrics/status.json`. SSE trong báo cáo chính lấy theo inertia của mô hình; các giá trị thuộc những không gian biến đổi khác nhau được phân tích riêng.

Tỷ lệ đồng thuận sau ghép nhãn giữa K-Means và Agglomerative là 3.783/4.334 khách hàng; ARI đạt 0,55024. ARI nhỏ nhất qua các khởi tạo K-Means được khảo sát là 0,999074. Các giá trị này mô tả sự tương đồng của phân hoạch; dữ liệu chưa có nhãn chuẩn để xác định độ chính xác phân khúc.

## 3. Phép đo hiệu năng khai phá tập phổ biến

### 3.1. Kết quả đo theo ngưỡng support

**Bảng PL1. Thời gian khai phá tập phổ biến trong phép đo gốc của nhóm, đơn vị giây**

| Ngưỡng support | Apriori (bitmap) | Apriori (classic) | FP-Growth |
| --- | --- | --- | --- |
| 0,003 | 6,820824 | 68,913103 | 25,085167 |
| 0,005 | 1,53881 | 12,60327 | 6,952194 |
| 0,0075 | 0,972495 | 6,755494 | 4,017399 |
| 0,01 | 0,492141 | 3,510938 | 2,770555 |
| 0,015 | 0,276494 | 0,877654 | 1,632837 |
| 0,02 | 0,195768 | 0,404197 | 0,848662 |
| 0,03 | 0,163482 | 0,123556 | 0,359421 |

Thời gian chỉ bao gồm bước khai phá tập phổ biến. Apriori bitmap và FP-Growth được đo ba lần tại mỗi ngưỡng. Apriori truyền thống được đo một lần tại support 0,3% do quy tắc dừng lặp khi lần đầu vượt 15 giây; các ngưỡng còn lại được đo ba lần. Giá trị tổng hợp là trung vị của các lượt đo hiện có.

Các cách triển khai trả cùng tập phổ biến và số giỏ hỗ trợ khi dùng cùng ngưỡng. Apriori bitmap có thời gian thấp hơn FP-Growth ở các ngưỡng đã đo; tại support 3%, Apriori truyền thống có thời gian thấp nhất trong bảng. Kết quả phản ánh đặc điểm của cách biểu diễn dữ liệu và mã triển khai trong môi trường đo.

### 3.2. Phạm vi đo bộ nhớ và lần chạy lại

Chỉ số `peak_mb` được thu thập bằng `tracemalloc`, phản ánh đỉnh cấp phát bộ nhớ Python được theo dõi. Một số ô không có phép đo và được giữ ở trạng thái thiếu. Bộ dữ liệu kết quả chưa có phép đo tổng bộ nhớ thường trú của tiến trình.

Các thời gian đo lại trong phần đánh giá được lưu tại `results/evaluation/team_audit/benchmark_recomputed.csv`: ba lần ở support 1% và một lần ở các ngưỡng còn lại. Với một lần đo, khoảng tứ phân vị bằng 0 không cung cấp thông tin về biến động thời gian. Các mẫu thời gian từng lượt của phép đo gốc chưa được lưu đầy đủ, do đó chưa thể phục dựng toàn bộ phân bố thời gian của lần đo này.

Trạng thái và cấu hình của lượt đánh giá được lưu tại `results/evaluation/overall_status.json`, `evaluation_status.json` và `team_audit/status.json`. Những phép đo ở môi trường khác nhau được lưu riêng và không gộp để tính tỷ lệ tăng tốc.

## 4. Độ ổn định của luật theo khách hàng và thời gian

### 4.1. Số khách hàng hỗ trợ luật

Trong 882 luật tham chiếu, số khách hàng có định danh hỗ trợ mỗi luật ít nhất là 22, trung vị là 103; có 86 luật được hỗ trợ bởi dưới 50 khách hàng xác định được. Có 229 luật mà hơn một nửa số giỏ hỗ trợ thiếu `CustomerID`.

Những kết quả này cho thấy số hóa đơn hỗ trợ và số khách hàng hỗ trợ cung cấp thông tin khác nhau. Một khách hàng có thể phát sinh nhiều hóa đơn, còn các hóa đơn thiếu định danh chưa thể quy về từng người mua. Vì vậy, độ phổ biến theo giỏ cần được xem xét cùng độ bao phủ theo khách hàng.

### 4.2. Khảo sát theo thời gian

Dữ liệu được chia theo thứ tự thời gian thành 9.886 và 9.887 giỏ. Thời điểm cuối của phần đầu là 2011-07-07 12:51:00. Hai tập lần lượt tạo ra 927 và 2.552 luật; Jaccard đạt 0,1455.

Tỷ lệ luật đầu kỳ tiếp tục vượt toàn bộ ngưỡng ở cuối kỳ là 47,68%. Khi đánh giá lại chính tập luật đầu kỳ trên cuối kỳ, 90,08% còn đạt confidence tối thiểu 0,5 và 100% có lift lớn hơn 1.

Hai cách đánh giá trả lời các câu hỏi khác nhau: mức trùng lặp của danh sách luật vượt ngưỡng và mức duy trì liên hệ của tập luật đã chọn. Một luật có thể tiếp tục có confidence và lift cao nhưng không đạt support. Tham số đã được khảo sát trong quá trình nghiên cứu nên phép chia này được sử dụng cho phân tích độ ổn định mô tả, chưa phải một phép đánh giá triển khai hoàn toàn độc lập.

## 5. Phân tích bổ sung giữa các phân khúc

### 5.1. Bootstrap và phân hoạch ngẫu nhiên

Bootstrap được thực hiện theo khách hàng với 200 lượt lấy mẫu để bảo toàn quan hệ giữa các hóa đơn của cùng khách hàng. Trong 78 luật chung giữa hai phân khúc, 5 luật có khoảng tin cậy riêng lẻ của chênh lệch confidence không chứa 0. Các khoảng này chưa được hiệu chỉnh cho nhiều phép so sánh, nên được sử dụng như bằng chứng khám phá.

Jaccard giữa hai tập luật của phân khúc thực tế khoảng 0,1338, thấp hơn trung bình 0,3453 của năm cách chia khách hàng ngẫu nhiên được khảo sát. Số lần phân hoạch đối chứng còn ít; phép so sánh này chưa cung cấp một kiểm định ngẫu nhiên hóa đầy đủ.

### 5.2. Phân tích theo giỏ khách hàng

Trong phân tích bổ sung, một giỏ gồm toàn bộ mã hàng mà một khách đã mua trong cửa sổ quan sát. Đơn vị này đo sự có mặt của sản phẩm trong lịch sử mua của khách, khác với việc xuất hiện cùng một hóa đơn. Các giá trị support theo hai đơn vị được báo cáo riêng.

Tập ứng viên được khai phá từ toàn bộ khách có định danh với support tối thiểu 3%, độ dài tập tối đa 3, confidence tối thiểu 0,5 và lift tối thiểu 1. Cấu hình chính phân tầng theo số mã hàng đã mua, sử dụng 20 tầng, mức alpha 0,05, ngưỡng odds ratio từ 1,5 trở lên hoặc không quá 1/1,5, cùng điều kiện ít nhất 30 khách ở mỗi nhóm cho phép so sánh luật.

Với K-Means, có 7 trong số 1.341 luật đủ điều kiện đáp ứng bộ tiêu chí khác biệt khi chỉ kiểm soát số mã hàng; sau điều chỉnh cơ hội mua, kết quả là 6 trong số 1.336 luật. Với Agglomerative, có 133 trong số 1.564 luật đáp ứng tiêu chí trước điều chỉnh cơ hội mua. Kết quả nhạy với cách phân hoạch; hai thuật toán chuyển nhóm tương ứng đối với 551 khách hàng sau ghép nhãn.

### 5.3. Hiệu chỉnh nhiều phép thử và kiểm soát tần suất mua

Các bảng tương phản sử dụng hiệu chỉnh Benjamini–Hochberg theo mô-đun phân tích của dự án. Việc đối chiếu tái lập xác nhận kết quả tính toán khớp các bảng nguồn; các giả định về p-value và sự phụ thuộc giữa nhiều phép thử vẫn cần được xem xét khi suy luận.

Khi phân tầng đồng thời theo số mã hàng và số hóa đơn, không còn luật nào đáp ứng bộ tiêu chí khác biệt ở hai cách phân cụm trong các cấu hình đã khảo sát. Điều này phù hợp với khả năng một phần khác biệt ban đầu gắn với mức độ mua sắm. Tuy nhiên, Frequency đồng thời là biến đầu vào của phân cụm; kiểm soát biến này có thể làm giảm chính sự khác biệt dùng để hình thành nhóm. Các tầng ít quan sát cũng có thể hạn chế khả năng phát hiện khác biệt.

Cụm và luật đều được xác định từ cùng dữ liệu, còn một số tiêu chí khảo sát được lựa chọn sau khi quan sát kết quả. Các phân tích trên vì vậy có vai trò khám phá; việc suy luận xác nhận cần được thực hiện trên dữ liệu độc lập với thiết kế định trước.

## 6. Tính nhất quán của thông tin phiên bản

Thông tin đầu vào tại `clustering_selection.json` có 4 mã băm chưa trùng với các tệp được đối chiếu:

- `results/metrics/clustering_feature_config.json`.
- `results/metrics/clustering_experiment_config.json`.
- `results/metrics/clustering_experiments.csv`.
- `results/metrics/clustering_seed_stability.csv`.

Kết quả chạy lại từ dữ liệu gốc vẫn khớp các chỉ số và hồ sơ cụm. Lượt tái tạo đầy đủ chuỗi phân cụm tạo ra bộ thông tin phiên bản nhất quán. Điều này phân biệt khả năng tái tạo số liệu với tính đồng bộ của mã băm trong bộ kết quả đã lưu.

Các giá trị mã băm kỳ vọng, mã băm thực tế và trạng thái so sánh được lưu trong `results/evaluation/team_audit/selection_hash_provenance.csv`. Trạng thái tổng hợp vẫn ghi nhận cảnh báo nguồn gốc tệp; cảnh báo chưa được xem là đã xử lý chỉ dựa trên việc số liệu trùng khớp.

## 7. Giới hạn của bằng chứng

Các phép đếm lại và đối chiếu xác nhận tính nhất quán của kết quả tính toán trong phạm vi dữ liệu hiện có. Việc tái chạy các phân tích thống kê chưa xác nhận đầy đủ các giả định độc lập, tính đại diện của mẫu hoặc khả năng khái quát hóa.

Nghiên cứu chưa có nhãn phân khúc chuẩn, đánh giá gợi ý ngoài mẫu hoặc thử nghiệm tác động kinh doanh. Những kết luận về sở thích ổn định, quan hệ nhân quả, tăng doanh thu hoặc lợi nhuận cần thêm bằng chứng tương ứng. Thiết kế thực nghiệm, đơn vị phân tích và các tiêu chí đo lường được trình bày trong [phương pháp đánh giá thực nghiệm](evaluation_methodology.md).
