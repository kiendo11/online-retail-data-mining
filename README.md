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
