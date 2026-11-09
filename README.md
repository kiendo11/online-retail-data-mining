# Online Retail — Data Mining

Đồ án khai phá dữ liệu giao dịch bán lẻ, tập trung vào **Clustering** và **Association Rule Mining**, sau đó kết hợp hai kết quả để phân tích hành vi mua sắm theo phân khúc khách hàng.

## Dataset

- **Nguồn:** [Online Retail — Kaggle (tunguz)](https://www.kaggle.com/datasets/tunguz/online-retail)
- **File nhóm sử dụng:** `data/raw/Online_Retail.csv`
- Dữ liệu gốc và dữ liệu đã làm sạch **không được commit lên GitHub**. Mỗi thành viên tải CSV từ Kaggle và chạy cùng pipeline tiền xử lý để tạo dữ liệu cục bộ.

## Bài toán

1. **Clustering:** Phân nhóm khách hàng theo đặc trưng RFM (Recency, Frequency, Monetary) bằng K-Means và Agglomerative Clustering.
2. **Association Rule Mining:** Phân tích giỏ hàng theo `InvoiceNo`, khai phá frequent itemsets và luật mua chung bằng Apriori và FP-Growth.
3. **Tích hợp:** So sánh luật kết hợp giữa các nhóm khách hàng được xác định bởi Clustering.

## Phân công & deadline

| Công việc | Phụ trách | Deadline |
|---|---|---|
| Data Processing (Data Understanding, EDA, Cleaning) | **Kiên Đỗ** | **28/10/2026** |
| Clustering | **Kiên Nguyễn** | **01/11/2026** |
| Association Rule Mining | **Quý** | **01/11/2026** |
| Clustering + Association Rule Mining | **Quý** | **05/11/2026** |
| Evaluation & tổng hợp kết quả | **Quân Văn** | **10/11/2026** |

## Cấu trúc thư mục

```text
ONL_RETAIL_DM/
├── data/
│   ├── raw/                 # Online_Retail.csv (không commit)
│   └── processed/           # Dữ liệu sinh từ preprocessing (không commit)
├── notebooks/               # EDA và thực nghiệm
├── src/                     # Mã nguồn xử lý, mô hình, đánh giá
│   ├── data/                # Data Processing
│   ├── clustering/          # RFM, thực nghiệm, chọn mô hình
│   └── association/         # ARM, luật theo cụm, đối chiếu, độ bền
├── tests/                   # Unit tests (python -m unittest discover -s tests)
├── results/
│   ├── figures/
│   └── metrics/
├── reports/
├── .gitignore
├── AGENTS.md
├── README.md
├── requirements.txt
└── requirements-lock.txt
```

## Thiết lập & làm việc nhóm

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

1. Tải `Online_Retail.csv` từ Kaggle vào `data/raw/` (không thay đổi file gốc).
2. Chạy bước Data Processing theo hướng dẫn/code do **Kiên Đỗ** bàn giao để tạo file trong `data/processed/`.
3. Clustering và Association Rule Mining sử dụng cùng phiên bản dữ liệu sạch; Quý tích hợp, Quân Văn đánh giá cuối kỳ.
4. Mỗi người làm việc trên branch riêng và tạo Pull Request vào `main`.

> Lệnh chạy Data Processing được trình bày bên dưới. Xem `AGENTS.md` để biết giao diện dữ liệu và quy tắc kỹ thuật.

## Chạy Data Processing

Từ thư mục gốc, sau khi kích hoạt môi trường:

```powershell
python -m src.data.preprocessing
python -m unittest discover -s tests -v
```

Notebook: `notebooks/01_data_processing.ipynb`. Dữ liệu mua hàng sạch:
`data/processed/cleaned_transactions.csv` (CSV fallback, không cần thêm engine Parquet).
Nhật ký: `results/metrics/cleaning_audit.csv`; thống kê: `results/metrics/data_profile.json`;
biểu đồ: `results/figures/`; kết quả thực tế: `reports/data_processing_results.md`.
Quy tắc, kiểu dữ liệu và giới hạn bàn giao: `reports/data_processing_methodology.md`.
Không commit các file giao dịch trong `data/`; pipeline chưa xây dựng RFM, ma trận giỏ hàng hoặc thuật toán khai phá.

## Xây dựng RFM cho Clustering

Sau khi chạy preprocessing, từ thư mục gốc:

```powershell
python -m src.clustering.rfm
```

Module đọc `data/processed/cleaned_transactions.csv`, chỉ dùng dòng có CustomerID,
và xuất `data/processed/customer_rfm.csv` gồm CustomerID, Recency, Frequency, Monetary.
Recency tính theo ngày lịch với ngày tham chiếu mặc định là ngày cuối trong toàn bộ
dữ liệu sạch + 1 ngày; Frequency đếm InvoiceNo khác nhau; Monetary cộng LineAmount,
không phải giá trị ròng sau hoàn trả. Chưa biến đổi log, chuẩn hóa hoặc phân cụm.

Tóm tắt kiểm tra và số dòng thiếu CustomerID lưu tại `.local-notes/rfm_summary.json`.
CLI hỗ trợ `--input`, `--output`, `--summary` và `--reference-date YYYY-MM-DD`.
Dữ liệu và tóm tắt cục bộ không commit. Chạy `python -m unittest discover -s tests -v`
sau khi tạo RFM để kiểm tra cả preprocessing và RFM trên dataset thực tế.

## Phân tích và chuẩn hóa RFM

```powershell
python -m src.clustering.features
```

Đọc `customer_rfm.csv`, giữ toàn bộ khách hàng và tạo hai phương án:
`data/processed/rfm_standardized.csv` và `data/processed/rfm_log1p_standardized.csv`.
CustomerID chỉ là khóa ghép, không đưa vào mô hình. Mỗi phương án fit StandardScaler
riêng (độ lệch chuẩn tổng thể, ddof=0). Không thay đổi bảng RFM gốc.

Notebook `notebooks/02_clustering.ipynb` trình bày thống kê, biểu đồ và nhận xét;
chọn kernel `.venv` để chạy lại. Thống kê và tham số lưu tại
`results/metrics/clustering_rfm_*` và `clustering_feature_config.json`.
Hình PNG 300 dpi và SVG lưu tại `results/figures/clustering_*`.
Module tự kiểm tra mean/std, biến đổi ngược, đọc lại CSV và hash đầu vào.
Chưa chọn phương án cuối cùng trước khi so sánh kết quả phân cụm.

## Thực nghiệm Clustering

Sau khi tạo cả hai bảng đặc trưng:

```powershell
python -m src.clustering.experiments
python -m unittest discover -s tests -v
```

Mặc định chạy 28 cấu hình: hai phương án đặc trưng, K-Means và Agglomerative
(Ward/Euclidean), k=2..8. Có thể giới hạn bằng `--k 2 3 4`; tests kiểm tra lưới
mặc định cần kết quả đủ 28 cấu hình. K-Means dùng n_init=20, seed=42, max_iter=300.
Silhouette tính trên toàn bộ khách, không lấy mẫu. Thời gian fit và metrics tách riêng;
đo một lần với một luồng tính toán, không xem là benchmark.

Kết quả chung nằm trong `results/metrics/clustering_experiments.csv`,
`clustering_cluster_profiles.csv`, `clustering_candidates.csv`,
`clustering_seed_stability.csv` và `clustering_experiment_config.json`.
Hình so sánh metrics, thời gian và hồ sơ ứng viên lưu PNG/SVG trong results/figures.
Notebook `02_clustering.ipynb` đọc các kết quả này và chỉ hiển thị dữ liệu tổng hợp.

`data/processed/clustering_assignments.csv` giữ nhãn từng khách cho từng cấu hình,
không commit. Bốn ứng viên được lấy theo Silhouette cao nhất trong từng cặp
phương án/thuật toán để xem xét, không tự chọn mô hình cuối cùng. Hai ứng viên
K-Means được kiểm tra thêm seed 0, 21, 84, so với seed 42 bằng adjusted Rand index.
Chưa xuất customer_segments.csv; cần xem kích thước, RFM gốc, metrics và hạn chế
trước khi chọn kết quả bàn giao. Mã cụm không có thứ hạng và không tương ứng trực
tiếp giữa các cấu hình. Đầu vào và tham số tiền xử lý được kiểm tra trước khi chạy.

## Chọn mô hình và xuất phân khúc

```powershell
python -m src.clustering.selection
python -m unittest discover -s tests -v
```

Lựa chọn được tài liệu hóa: log1p(RFM) → StandardScaler → K-Means k=2, seed=42.
Module đối chiếu với Agglomerative log k=2, ghép nhãn theo độ trùng khách lớn nhất,
refit hai ứng viên để kiểm chứng nhãn đã lưu và xuất
`data/processed/customer_segments.csv` (CustomerID,cluster; không commit).
Đây là lựa chọn cụ thể của dự án, không phải bộ chọn tự động cho mọi dataset.
Đọc lý do, đánh đổi và quy trình bàn giao tại `reports/clustering_results.md`.
Cấu hình cuối cùng ở `results/metrics/clustering_selection.json`;
config thực nghiệm cũ giữ nguyên trạng thái chưa chọn tại thời điểm chạy lưới.
Khi ghép dữ liệu, đọc CustomerID dạng string và dùng khóa, không dùng thứ tự dòng.

## Association Rule Mining

```powershell
python -m src.association.experiments      # lưới thuật toán/tham số (khoảng 10 phút)
python -m src.association.robustness       # support theo khách, ổn định theo thời gian
```

Giỏ hàng là `InvoiceNo`, item là `StockCode`. Phương pháp, tham số và kết quả ở
`reports/association_methodology.md` và `reports/association_results.md`;
notebook `notebooks/02_association_rules.ipynb`.

## Clustering + Association Rule Mining

```powershell
python -m src.association.cluster_arm      # luật theo cụm, so sánh, bootstrap, mốc ngẫu nhiên (vài giây)
python -m src.association.cluster_report   # biểu đồ và báo cáo
```

Cần `data/processed/customer_segments.csv` và `customer_rfm.csv` (tạo bằng pipeline clustering).
Nhãn được ghép với giao dịch theo `CustomerID`; hóa đơn không có `CustomerID` không có cụm.
Tên cụm (`engaged`, `occasional`) đặt theo hồ sơ RFM chứ không theo số nhãn. Kết quả ở
`reports/cluster_association_results.md` và `notebooks/03_cluster_association.ipynb`.

Phân tích bổ sung không phụ thuộc ngưỡng, trên giỏ theo khách (có kiểm soát số mã và cơ hội mua):

```powershell
python -m src.association.cluster_contrast         # vài giây
python -m src.association.cluster_contrast_report  # biểu đồ và reports/cluster_contrast_results.md
```

Kiểm tra độ bền với cách chia khác và chẩn đoán tần suất mua (chỉ để kiểm tra, cách chia chính vẫn là K-Means k=2):

```powershell
python -m src.association.cluster_robustness   # Agglomerative k=2 -> reports/cluster_robustness_results.md
python -m src.association.cluster_diagnostics  # phân tầng thêm theo số hóa đơn -> reports/cluster_diagnostics_results.md
```

Kết quả: với cách chia Agglomerative k=2, kết luận của phân tích theo khách **không bền** nếu chỉ kiểm soát số mã sản phẩm;
khi kiểm soát thêm số hóa đơn thì phần khác biệt biến mất ở cả hai cách chia (số hóa đơn gần với đặc trưng Frequency dùng để phân cụm).
Vì vậy chưa có bằng chứng vững rằng hai cụm khác nhau về xu hướng mua kèm; kết luận chỉ chắc với cách chia chính và là mô tả tương quan, không phải nhân quả.

### Đầu vào và đầu ra của phần tích hợp

| Bước | Đầu vào | Đầu ra |
|---|---|---|
| `cluster_arm` | `data/processed/cleaned_transactions.csv`, `customer_segments.csv`, `customer_rfm.csv` | `results/metrics/cluster_association/` (luật theo cụm, `rule_comparison.csv`, `overlap.csv`, `random_baseline.csv`) |
| `cluster_report` | kết quả `cluster_arm` | `results/figures/cluster_association/`, `reports/cluster_association_results.md` |
| `cluster_contrast` | như `cluster_arm`; đọc thêm `rule_comparison.csv` | `results/metrics/cluster_contrast/` (`itemset_contrast.csv`, `rule_contrast.csv`, độ nhạy) |
| `cluster_contrast_report` | kết quả `cluster_contrast` | `results/figures/cluster_contrast/`, `reports/cluster_contrast_results.md` |
| `cluster_robustness` | `clustering_assignments.csv` (mọi cấu hình của Clustering) | `results/metrics/cluster_robustness/`, `reports/cluster_robustness_results.md` |
| `cluster_diagnostics` | kết quả `cluster_robustness` | `results/metrics/cluster_diagnostics/`, `reports/cluster_diagnostics_results.md` |

Thứ tự chạy: pipeline Clustering đến `src.clustering.selection`, rồi `cluster_arm`, `cluster_report`, `cluster_contrast`, `cluster_contrast_report`, `cluster_robustness`, `cluster_diagnostics`.
Cụm được đặt tên theo hồ sơ RFM; nếu hồ sơ mơ hồ, mã dừng với lỗi thay vì đoán. Đây là các điểm Evaluation (Quân Văn) nên đọc trước:
giỏ theo hóa đơn (`cluster_arm`) và giỏ theo khách (`cluster_contrast`) là hai đơn vị khác nhau nên không so trực tiếp từng con số.

Lưu ý: hai bước trong `cluster_contrast` (chọn số tầng theo độ cân bằng, hiệu chỉnh cơ hội mua) được thêm **sau khi xem kết quả đầu tiên**,
còn tiêu chí ở `cluster_robustness` được đặt trước khi chạy cách chia thay thế; chi tiết ở các báo cáo tương ứng.
