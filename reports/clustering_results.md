# Clustering khách hàng — phương pháp, kết quả và bàn giao

## Dữ liệu và phương pháp

Nguồn: https://www.kaggle.com/datasets/tunguz/online-retail.
Pipeline preprocessing của nhóm tạo 522.571 dòng giao dịch sạch. Clustering chỉ dùng
391.153 dòng có CustomerID, tạo RFM cho 4.334 khách; 131.418 dòng thiếu định danh
được giữ trong dữ liệu chung nhưng không dùng để phân cụm khách hàng.

Recency tính theo ngày lịch đến 10/12/2011, Frequency đếm InvoiceNo khác nhau,
Monetary cộng LineAmount của giao dịch mua hợp lệ, chưa trừ hoàn trả. CustomerID
chỉ là khóa. Không loại khách cực đoan, không cắt ngọn RFM.

So sánh StandardScaler(RFM) với StandardScaler(log1p(RFM)), fit riêng từng phương án.
Thử K-Means và Agglomerative với k=2..8: tổng cộng 28 cấu hình trên cùng khách.
K-Means: k-means++, n_init=20, seed=42, max_iter=300, tol=1e-4, Lloyd.
Agglomerative: Ward linkage, Euclidean. Silhouette tính trên toàn bộ khách, không lấy mẫu.
Thời gian fit tách thời gian tính metrics, một luồng tính toán, một lần đo;
không xem thời gian này là benchmark tổng quát.

Thống kê, mean/scale và hash đầu vào lưu trong results/metrics/clustering_feature_config.json;
kết quả đầy đủ tại clustering_experiments.csv, clustering_cluster_profiles.csv
và clustering_experiment_config.json. Chi tiết môi trường thực nghiệm nằm trong các JSON này.

## So sánh và lựa chọn

**Lựa chọn của dự án: log1p toàn bộ RFM, StandardScaler, K-Means, k=2, seed=42.**
Đây là lựa chọn phục vụ phân khúc tổng quát và khai phá luật theo nhóm,
không phải tuyên bố K-Means luôn tốt hơn Agglomerative.

| Log-RFM k=2 | Silhouette ↑ | Davies–Bouldin ↓ | Calinski–Harabasz ↑ | Số khách |
|---|---:|---:|---:|---|
| K-Means | 0,432769 | 0,890383 | 4373,793 | 2672 / 1662 |
| Agglomerative | 0,434259 | 0,848656 | 3847,445 | 3223 / 1111 |

Trong từng thuật toán trên log-RFM, k=2 tốt nhất cả ba metrics trong phạm vi
k=2..8 đã thử. Agglomerative nhỉnh hơn Silhouette và DBI; K-Means có CH cao hơn.
K-Means được chọn vì hồ sơ hai nhóm thể hiện khác biệt rõ về hành vi mua,
cả hai nhóm có quy mô đáng kể và kết quả ít nhạy với khởi tạo đã kiểm tra.
Tỷ lệ nhóm cân đối hơn chỉ là yếu tố hỗ trợ, không phải bằng chứng quyết định riêng.
Hiệu quả luật kết hợp trong từng nhóm chưa được kiểm chứng ở bước này.

RFM chuẩn hóa không log đạt Silhouette cao hơn (K-Means k=2: 0,897762),
nhưng chia 25/4309 khách. Cách chia nhóm nhỏ đặc biệt có thể hữu ích cho mục tiêu khác;
dự án ưu tiên phân biệt hành vi của toàn bộ khách. Metrics ở các không gian đặc trưng
khác nhau không đủ để kết luận phương án nào tốt hơn về nghiệp vụ.

## Hồ sơ phân khúc cuối cùng

Các mô tả dưới đây chỉ nói về hành vi trong kỳ dữ liệu, không phải nhãn giá trị vĩnh viễn.

| Cụm | Số khách | Tỷ lệ khách | R trung bình / trung vị (ngày) | F trung bình / trung vị (hóa đơn) | M trung bình / trung vị | Tỷ lệ tổng M |
|---|---:|---:|---|---|---|---:|
| 0 | 2672 | 61,65% | 134,84 / 97 | 1,66 / 1 | 492,82 / 356,915 | 15,07% |
| 1 | 1662 | 38,35% | 26,33 / 17 | 8,40 / 6 | 4464,75 / 2041,33 | 84,93% |

Cụm 0: mua thưa hơn, lâu chưa quay lại hơn và giá trị mua thấp hơn.
Cụm 1: mua gần đây hơn, thường xuyên hơn và giá trị mua cao hơn.
Đây là so sánh giữa nhóm, không phải mọi khách đều có đặc điểm bằng trung vị.
Tổng M là giá trị mua hàng trong tập có định danh, không phải doanh thu ròng hay lợi nhuận.
Mã 0/1 chỉ là nhãn và có thể hoán đổi khi tái huấn luyện.

## Đối chiếu ranh giới hai thuật toán

Nhãn được đối sánh bằng phép ghép tối đa số khách trùng, không giả định mã giống nhau
có cùng ý nghĩa. Với lần chạy này, phép ghép là AG0→KM0, AG1→KM1.

| | Agglomerative 0 | Agglomerative 1 |
|---|---:|---:|
| K-Means 0 | 2672 | 0 |
| K-Means 1 | 551 | 1111 |

Hai cách chia đồng thuận 3783/4334 khách (87,29%), bất đồng 551 khách (12,71%).
Nhóm bất đồng có median R/F/M = 25 ngày / 4 hóa đơn / 1132,03;
nhóm cùng được gán cụm 1 có median 11 ngày / 7 hóa đơn / 2780,66.
Trong tập dữ liệu này, Agglomerative chọn nhóm mua gần đây/thường xuyên/giá trị cao
hẹp hơn; 551 khách chuyển nhóm có hồ sơ trung gian về các trung vị quan sát được.
Điều này cho thấy ranh giới phân khúc không duy nhất, không chứng minh thuật toán nào đúng tuyệt đối.

K-Means log k=2 chạy thêm seed 0,21,84 có ARI khoảng 0,99907 so với seed 42;
không có cảnh báo fit hoặc chạm giới hạn vòng lặp trong các lần chạy đã ghi nhận.
Kiểm tra seed không thay thế kiểm tra ổn định theo thời gian hoặc lấy mẫu dữ liệu.

## Hình dùng cho báo cáo

Các hình trong results/figures có PNG 300 dpi và SVG, mã tạo trong src/clustering:

- clustering_rfm_log1p_comparison: lý do xem xét biến đổi; hai hàng có thang x khác nhau.
- clustering_experiment_metrics: metrics theo k, đọc riêng từng không gian đặc trưng.
- clustering_final_profiles: số khách và mean/median RFM gốc của hai ứng viên.
- clustering_final_overlap: bảng chéo nhãn trên cùng khách.
- clustering_final_overlap_profiles: hồ sơ các nhóm đồng thuận/bất đồng sau đối sánh nhãn.

## Tái lập và bàn giao

Từ thư mục gốc, trong môi trường đã cài requirements:

```powershell
python -m src.data.preprocessing
python -m src.clustering.rfm
python -m src.clustering.features
python -m src.clustering.experiments
python -m src.clustering.selection
python -m unittest discover -s tests -v
```

Notebook notebooks/02_clustering.ipynb trình bày kết quả tổng hợp. Bước selection
kiểm tra hash đầu vào, refit hai ứng viên để đối chiếu phân hoạch, kiểm tra độ phủ
khách hàng và đọc lại file nhãn đã xuất. Quyết định được ghi riêng trong
results/metrics/clustering_selection.json; final_selection=null ở config thực nghiệm
là trạng thái lịch sử của bước chạy lưới, không phải quyết định cuối.

Kiểm chứng trên dữ liệu cục bộ: 13/13 unittest đạt; notebook đã thực thi và
xác thực định dạng. Tests bao gồm độ phủ mọi khách, RFM/profile đối chiếu dữ liệu,
metrics tính lại, nhãn bàn giao khớp cấu hình và phép so sánh không đổi khi đảo mã cụm.
ARI giữa hai thuật toán là 0,55024: dù đồng thuận 87,29%, ranh giới vẫn khác đáng kể.

File cục bộ data/processed/customer_segments.csv gồm CustomerID,cluster,
mỗi khách một dòng. Không commit hoặc push file dữ liệu. Quý tái tạo bằng code
cùng phiên bản và đọc CustomerID dạng string, ghép giao dịch với nhãn bằng
many-to-one. Giao dịch thiếu CustomerID không có nhãn; không tự gán cụm hoặc loại
chúng khỏi khai phá luật toàn cục. Nhãn cụm không được ghép theo thứ tự dòng.

## Hạn chế

Chỉ ba đặc trưng RFM, một cửa sổ quan sát kết thúc 09/12/2011; kỳ cuối không trọn tháng.
Không biết nhãn khách thực, không xác minh hiệu quả kinh doanh hoặc khả năng gợi ý.
Các lựa chọn cleaning, mã hàng nghiệp vụ và giữ outlier ảnh hưởng kết quả.
Không suy ra lòng trung thành, nguyên nhân ngừng mua hay quan hệ nhân quả từ phân cụm.
Hai nhóm mô tả tổng quát có thể chưa đáp ứng nhu cầu phân khúc chi tiết hơn.
