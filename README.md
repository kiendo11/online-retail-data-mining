# Retail Lens — Online Retail Data Mining

Phân tích dữ liệu bán lẻ trực tuyến: tiền xử lý và EDA, phân khúc khách hàng theo RFM bằng K-Means/Agglomerative, Apriori/FP-Growth, luật theo phân khúc, đánh giá kết quả và dashboard Streamlit.

## Bắt đầu

Môi trường kiểm tra bàn giao: **Python 3.12, Windows 64-bit**. Các lệnh bên dưới chạy từ thư mục gốc repository.

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dashboard-lock.txt
python -m pip check
```

Nếu PowerShell không cho kích hoạt, dùng trực tiếp `.\.venv\Scripts\python.exe` thay cho `python`. Trên Linux/macOS kích hoạt bằng `source .venv/bin/activate`; các lệnh Python giống nhau, nhưng kết quả kiểm tra bàn giao không xác nhận mọi hệ điều hành.

Nếu đã có `.venv` dùng cho công việc khác, tạo môi trường mới với tên khác (ví dụ `.venv-retail`) và đổi đường dẫn kích hoạt tương ứng, thay vì trộn các bộ thư viện.

### Xem dashboard với kết quả đã lưu

```powershell
python -m streamlit run app.py
```

Mở Local URL trong terminal. Dashboard gồm tổng quan, phân cụm k = 2–8, sản phẩm mua kèm và so sánh phân khúc. Các bảng kết quả tổng hợp và danh mục tên sản phẩm được cung cấp sẵn trên Git; tra cứu từng khách cần kết quả pipeline cục bộ.

Dashboard không huấn luyện lại khi chuyển trang hoặc thay bộ lọc. Nhãn cụm không có thứ hạng và không tương ứng giữa các cấu hình. Tên mô tả chỉ phản ánh đặc điểm chung; Monetary chưa trừ hoàn trả. Luật mua kèm dùng K-Means k = 2 đã chọn cho dự án.

Trang Phân khúc khách hàng có bảng đối chiếu K-Means và Agglomerative tại cùng k đang chọn (2–8), trên log-RFM đã chuẩn hóa: Silhouette, Davies–Bouldin, Calinski–Harabasz và thời gian phân cụm đã lưu. Thời gian không bao gồm tiền xử lý hay tính metric và phụ thuộc môi trường thực nghiệm.

Trang So sánh phân khúc dùng ngưỡng support đang chọn ở Sản phẩm mua kèm (mặc định 1%, theo cấu hình khai phá đã lưu), hiển thị đường ngưỡng và trạng thái đạt/chưa đạt cho từng phạm vi. Đây là đối chiếu support của các luật đã đếm lại, không khai phá lại hoặc xác nhận luật đạt cả confidence và lift.

Tên sản phẩm đọc từ `results/metrics/product_names.csv`, được cung cấp sẵn trong repository. Không cần chạy `python -m src.dashboard.catalog` để mở UI từ bản clone. Khi dữ liệu sạch thay đổi, chạy lệnh này để cập nhật danh mục; mỗi mã dùng mô tả xuất hiện nhiều nhất, hòa thì chọn theo thứ tự chữ cái. Danh mục chỉ chứa mã và tên sản phẩm, không chứa giao dịch hoặc định danh khách.

## Dữ liệu và chạy toàn bộ pipeline

Tải CSV từ [Online Retail trên Kaggle](https://www.kaggle.com/datasets/tunguz/online-retail). Tạo thư mục nếu chưa có:

```powershell
New-Item -ItemType Directory -Force data/raw
```

Đặt đúng tệp tại `data/raw/Online_Retail.csv`. Đây là dữ liệu gốc không chỉnh sửa, đọc bằng CP1252; không thay bằng dữ liệu giả hoặc tệp Excel đổi đuôi. Dữ liệu đã xử lý trong `data/processed/` được tạo bằng mã nguồn.

```powershell
python -m src.pipeline
python -m src.dashboard.catalog
```

Lệnh chạy tuần tự các module hiện có, dừng ngay khi một bước thất bại. Bước khai phá luật chạy nhiều ngưỡng, có thể mất nhiều phút. Không cần tạo trước dữ liệu trung gian. Đầu ra gồm CSV, biểu đồ, báo cáo Markdown và kết quả Evaluation; pipeline không biên dịch LaTeX.

| Bước | Lệnh riêng | Đầu ra chính |
|---|---|---|
| Làm sạch, EDA | `python -m src.data.preprocessing` | `data/processed/cleaned_transactions.csv`, nhật ký và biểu đồ |
| Cập nhật danh mục tên sau tiền xử lý | `python -m src.dashboard.catalog` | `results/metrics/product_names.csv` |
| Tạo RFM | `python -m src.clustering.rfm` | `customer_rfm.csv` |
| Biến đổi, chuẩn hóa | `python -m src.clustering.features` | Hai bảng đặc trưng RFM |
| Phân cụm | `python -m src.clustering.experiments` | 28 cấu hình, nhãn từng khách, bảng chỉ số |
| Chọn mô hình | `python -m src.clustering.selection` | `customer_segments.csv` và đối chiếu hai mô hình |
| Apriori/FP-Growth | `python -m src.association.experiments` | Tập phổ biến, luật, benchmark |
| Độ ổn định luật | `python -m src.association.robustness` | Đối chiếu theo khách và thời gian |
| Luật theo cụm | `python -m src.association.cluster_arm` | Luật toàn cục, theo cụm, bootstrap, so sánh |
| Hình/báo cáo tích hợp | `python -m src.association.cluster_report` | Biểu đồ và báo cáo Markdown |
| Đối chiếu theo khách | `python -m src.association.cluster_contrast` | Khác biệt mua chung có kiểm soát độ rộng giỏ |
| Báo cáo đối chiếu | `python -m src.association.cluster_contrast_report` | Biểu đồ và báo cáo Markdown |
| Độ bền phân khúc | `python -m src.association.cluster_robustness` | Đối chiếu với Agglomerative |
| Chẩn đoán tần suất | `python -m src.association.cluster_diagnostics` | Kiểm soát thêm số hóa đơn |
| Evaluation | `python -m src.evaluation.run_all` | Tái tính và kiểm tra kết quả |

Có thể tiếp tục từ một bước sau khi đã tạo đủ đầu vào, ví dụ:

```powershell
python -m src.pipeline --from-step src.association.experiments
```

Để chuẩn bị riêng dữ liệu tra cứu khách trước khi chạy ARM:

```powershell
python -m src.pipeline --to-step src.clustering.selection
```

Kết quả theo từng khách và giao dịch nằm cục bộ. Nếu có đủ cặp RFM/nhãn tiêu chuẩn, dashboard đọc trực tiếp; nếu chưa có, có thể dùng cặp đã tái tạo trong `data/processed/evaluation/`, sau khi đối chiếu với bảng đặc điểm cụm.

## Kiểm thử và chuẩn hóa mã

Chạy sau khi hoàn thành pipeline; nhiều kiểm thử cần CSV gốc và dữ liệu trung gian thực:

```powershell
python -m unittest discover -s tests -v
```

Chạy riêng dashboard bằng các kết quả đã lưu:

```powershell
python -m unittest discover -s tests -p test_dashboard.py -v
```

Kiểm thử tra cứu khách cần dữ liệu cục bộ. Kết quả test bị bỏ qua do thiếu dữ liệu không được xem là đã xác nhận nghiệp vụ đó hoạt động.

```powershell
python -m pip install -r requirements-dev.txt
python -m ruff format --check app.py src tests
python -m ruff check app.py src tests
```

`requirements-dashboard-lock.txt` khóa bộ thư viện bàn giao, bao gồm dashboard và pipeline. `requirements-lock.txt` trỏ đến bộ phiên bản pipeline đã được kiểm tra trong `requirements-evaluation-verified.txt`. `requirements.txt` và `requirements-dashboard.txt` dành cho phát triển với khoảng phiên bản, không phải lựa chọn ưu tiên để tái lập.

## Cấu trúc và tài liệu

- `app.py`: điểm vào Streamlit.
- `src/data/`, `src/clustering/`, `src/association/`, `src/evaluation/`: các nghiệp vụ phân tích.
- `src/pipeline.py`: chạy các module theo thứ tự phụ thuộc.
- `src/dashboard/data.py`: đọc và đối chiếu kết quả; không huấn luyện lại.
- `src/dashboard/ui.py`, `styles.css`: component và giao diện.
- `src/dashboard/icons/`: SVG Lucide cục bộ kèm giấy phép; không dùng CDN.
- `notebooks/`: notebook phân tích; chạy bằng kernel của cùng môi trường Python, sau khi chuẩn bị dữ liệu cần thiết.
- `results/metrics/`, `results/figures/`: bảng tổng hợp và biểu đồ.
- `reports/*_methodology.md`: phương pháp và quy ước đầu vào/đầu ra.
- [Kết quả tiền xử lý](reports/data_processing_results.md), [phân cụm](reports/clustering_results.md), [Association](reports/association_results.md), [luật theo phân khúc](reports/cluster_association_results.md).
- [Đánh giá tổng hợp](reports/evaluation_results.md), [phụ lục kỹ thuật](reports/evaluation_technical_appendix.md), [kiểm chứng bàn giao](reports/handoff_verification.md).
- Phân tích theo khách: [đối chiếu](reports/cluster_contrast_results.md), [độ bền](reports/cluster_robustness_results.md), [tần suất mua](reports/cluster_diagnostics_results.md).
- `reports/final_report/main.pdf`: báo cáo cuối kỳ; nguồn LaTeX chỉ giữ cục bộ.
- `AGENTS.md`: quy định làm việc và phân công nhóm.

Dữ liệu gốc, dữ liệu đã xử lý, môi trường ảo, `.review/`, `.local-notes/`, nguồn LaTeX và ZIP LaTeX không được commit. Một bản clone không có dữ liệu cá nhân là có chủ ý; người chạy phải tải CSV và tạo lại đầu vào trước khi tra cứu khách.

## Giới hạn diễn giải

- Mỗi hóa đơn là một giỏ; Quantity không nhân số lần xuất hiện khi tính support.
- Hóa đơn thiếu CustomerID được giữ cho ARM toàn cục nhưng không tự gán phân khúc.
- Luật theo hóa đơn và phân tích bổ sung theo khách dùng mẫu số khác nhau.
- Support theo cụm phụ thuộc quy mô nhóm; không đồng nhất “không đạt ngưỡng” với “không xuất hiện”.
- Lift cao chưa xác nhận chất lượng gợi ý hay tác động doanh thu.
- Các bước bootstrap, kiểm tra seed và chia theo thời gian không phải K-fold cross-validation.
- Thời gian chạy và mã băm tệp kết quả có thể thay đổi theo môi trường; đọc cảnh báo provenance của Evaluation thay vì bỏ qua hoặc sửa số liệu để khớp.
