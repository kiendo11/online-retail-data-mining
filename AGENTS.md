
# AGENTS.md — Dự án Data Mining Online Retail

Tài liệu này quy định cách làm việc của Codex và các trợ lý lập trình trong repository.

Luôn kiểm tra trạng thái thực tế của dự án. Không mặc định một file, chương trình hoặc kết quả thực nghiệm đã tồn tại chỉ vì được nhắc đến trong tài liệu.

## 1. Tổng quan dự án

- **Tên dự án:** Online Retail Data Mining
- **Dataset:** https://www.kaggle.com/datasets/tunguz/online-retail
- **File dữ liệu:** `data/raw/Online_Retail.csv`
- **Ngôn ngữ:** Python

Dự án tập trung vào hai bài toán Data Mining:

### 1.1. Clustering

Phân khúc khách hàng dựa trên hành vi mua sắm.

- Xây dựng đặc trưng RFM.
- K-Means Clustering.
- Agglomerative Clustering.
- Đánh giá và diễn giải các cụm khách hàng.

### 1.2. Association Rule Mining

Khai phá những sản phẩm thường được mua cùng nhau.

- Xây dựng dữ liệu giỏ hàng.
- Apriori.
- FP-Growth.
- Đánh giá Support, Confidence và Lift.

### 1.3. Clustering kết hợp Association Rule Mining

Sử dụng kết quả phân cụm khách hàng để khai phá luật kết hợp riêng cho từng nhóm.

Mục tiêu là so sánh hành vi mua chung sản phẩm giữa các phân khúc khách hàng khác nhau.

Không tự ý bổ sung bài toán, mô hình hoặc dataset khác khi chưa được yêu cầu.

---

## 2. Phân công công việc

| Công việc | Phụ trách | Deadline |
|---|---|---|
| Data Processing | Kiên Đỗ | 28/10/2026 |
| Clustering | Kiên Nguyễn | 01/11/2026 |
| Association Rule Mining | Quý | 01/11/2026 |
| Clustering + Association | Quý | 05/11/2026 |
| Evaluation | Quân Văn | 10/11/2026 |

### Quy định

- Mỗi thành viên chịu trách nhiệm chính cho công việc đã được phân công.
- Không tự ý thay đổi deadline hoặc người phụ trách.
- Các module cần có đầu vào và đầu ra rõ ràng.
- Clustering và Association Rule Mining được triển khai song song sau khi hoàn thành Data Processing.
- Evaluation của từng thuật toán được thực hiện trong quá trình phát triển.
- Quân Văn phụ trách tổng hợp và đánh giá kết quả cuối cùng.

---

## 3. Cấu trúc dự án

Cấu trúc thư mục dự kiến:

```text
ONL_RETAIL_DM/
├── data/
│   ├── raw/
│   │   └── Online_Retail.csv
│   └── processed/
├── notebooks/
├── reports/
├── results/
│   ├── figures/
│   └── metrics/
├── src/
│   ├── data/
│   ├── clustering/
│   ├── association/
│   └── evaluation/
├── tests/
├── .gitignore
├── AGENTS.md
├── README.md
├── requirements.txt
└── requirements-lock.txt
```

Các thư mục hoặc file chưa tồn tại chỉ được tạo khi cần thiết.

### Quy định về thư mục

- `data/raw/`: Chứa dữ liệu gốc, không chỉnh sửa trực tiếp.
- `data/processed/`: Chứa dữ liệu sau tiền xử lý.
- `notebooks/`: Phân tích, trực quan hóa và thực nghiệm.
- `src/`: Mã nguồn Python có thể tái sử dụng.
- `results/figures/`: Biểu đồ kết quả.
- `results/metrics/`: Các chỉ số đánh giá.
- `reports/`: Tài liệu và báo cáo nghiên cứu.
- `tests/`: Unit tests.

Không commit `.venv/`, dữ liệu gốc, dữ liệu đã xử lý hoặc thông tin bí mật lên GitHub.

---

## 4. Data Processing

**Phụ trách:** Kiên Đỗ  
**Deadline:** 28/10/2026

Giai đoạn Data Processing bao gồm:

1. Data Understanding.
2. Exploratory Data Analysis (EDA).
3. Data Cleaning.
4. Chuẩn bị dữ liệu cho hai bài toán.

### 4.1. Data Understanding

Đọc và phân tích dữ liệu Online Retail.

Các thuộc tính dự kiến:

- `InvoiceNo`
- `StockCode`
- `Description`
- `Quantity`
- `InvoiceDate`
- `UnitPrice`
- `CustomerID`
- `Country`

Cần kiểm tra:

- Số dòng và số cột.
- Kiểu dữ liệu.
- Missing values.
- Duplicated records.
- Khoảng thời gian giao dịch.
- Số khách hàng, hóa đơn và sản phẩm.

Không tự giả định cấu trúc dữ liệu nếu chưa đọc file CSV thực tế.

### 4.2. Exploratory Data Analysis

Thực hiện các thống kê và trực quan hóa:

- Phân bố số lượng sản phẩm.
- Phân bố đơn giá.
- Phân bố giá trị hóa đơn.
- Số giao dịch theo thời gian.
- Những sản phẩm được mua nhiều.
- Số lượng sản phẩm trong mỗi giỏ hàng.
- Phân bố khách hàng theo quốc gia.
- Các giá trị bất thường.

Mỗi biểu đồ phải có tiêu đề, nhãn trục và nhận xét phù hợp.

### 4.3. Data Cleaning

Xem xét và xử lý:

- Missing values.
- Duplicate records.
- Canceled invoices.
- Returned products.
- `Quantity <= 0`.
- `UnitPrice <= 0`.
- Các mã sản phẩm không phù hợp.
- Kiểu dữ liệu không chính xác.

Lưu ý:

- Không xóa dữ liệu một cách tùy tiện.
- Không mặc định tất cả outlier đều là lỗi.
- Không tự động loại mọi hóa đơn thiếu `CustomerID` khỏi Association Rule Mining.
- Ghi lại số bản ghi trước và sau xử lý.
- Giải thích các quyết định làm sạch.

### 4.4. Đầu ra

Tạo dữ liệu giao dịch sạch:

`data/processed/cleaned_transactions.parquet`

Có thể sử dụng CSV nếu môi trường chưa hỗ trợ Parquet.

Giữ nguyên các cột quan trọng:

- `InvoiceNo`
- `StockCode`
- `Description`
- `Quantity`
- `InvoiceDate`
- `UnitPrice`
- `CustomerID`
- `Country`

Có thể bổ sung:

`LineAmount = Quantity * UnitPrice`

Phải cung cấp script xử lý dữ liệu có thể chạy lại từ file gốc.

---

## 5. Clustering

**Phụ trách:** Kiên Nguyễn  
**Deadline:** 01/11/2026

### 5.1. Mục tiêu

Phân nhóm khách hàng có hành vi mua sắm tương đồng dựa trên RFM.

### 5.2. Feature Engineering

Tính ba đặc trưng:

- **Recency:** Khoảng thời gian từ lần mua gần nhất đến thời điểm tham chiếu.
- **Frequency:** Số hóa đơn mua hàng hợp lệ, phân biệt theo `InvoiceNo`.
- **Monetary:** Tổng giá trị mua hàng.

Mỗi khách hàng được biểu diễn bằng một dòng dữ liệu.

### 5.3. Thuật toán

Triển khai:

1. K-Means.
2. Agglomerative Clustering.

Yêu cầu:

- Phân tích phân bố các đặc trưng.
- Thử các phép biến đổi phù hợp.
- Chuẩn hóa dữ liệu.
- Thử nhiều giá trị số cụm.
- So sánh các thuật toán trên cùng dữ liệu.

### 5.4. Evaluation

Sử dụng các chỉ số:

- Silhouette Score.
- Davies–Bouldin Index.
- Calinski–Harabasz Index nếu phù hợp.

Phân tích:

- Kích thước từng cụm.
- Giá trị RFM của từng cụm.
- Sự khác biệt giữa các nhóm khách hàng.
- Khả năng diễn giải kết quả.

### 5.5. Đầu ra

`data/processed/customer_segments.csv`

Tối thiểu gồm:

- `CustomerID`
- `cluster`

Lưu bảng metrics và biểu đồ vào `results/`.

Không tự đặt tên hoặc mô tả đặc điểm các cụm khi chưa có kết quả thực nghiệm.

---

## 6. Association Rule Mining

**Phụ trách:** Quý  
**Deadline:** 01/11/2026

### 6.1. Mục tiêu

Khám phá những sản phẩm thường được khách hàng mua cùng nhau trong một hóa đơn.

### 6.2. Transaction Construction

- Mỗi `InvoiceNo` đại diện cho một giỏ hàng.
- Mỗi `StockCode` đại diện cho một sản phẩm.
- Một sản phẩm chỉ xuất hiện một lần trong mỗi itemset.
- Không sử dụng `Quantity` để nhân số lần xuất hiện của sản phẩm khi tính Support.

Giữ thông tin `CustomerID` và `InvoiceDate` khi có thể.

### 6.3. Thuật toán

Triển khai:

1. Apriori.
2. FP-Growth.

Sử dụng cùng tập dữ liệu và cùng tham số để so sánh công bằng.

### 6.4. Association Rules

Khai phá các luật dạng:

`A => B`

Các chỉ số:

- Support.
- Confidence.
- Lift.

Có thể bổ sung:

- Leverage.
- Conviction.

### 6.5. Thực nghiệm

- Thay đổi `min_support`.
- Thay đổi `min_confidence`.
- So sánh số lượng frequent itemsets.
- So sánh số lượng luật.
- So sánh thời gian thực thi.
- So sánh mức sử dụng bộ nhớ nếu đo được.
- Phân tích những luật có ý nghĩa.

Ưu tiên biểu diễn dữ liệu thưa, tránh tạo ma trận dense quá lớn.

Nếu lấy mẫu dữ liệu, phải lấy theo toàn bộ hóa đơn, không lấy từng dòng sản phẩm riêng lẻ.

### 6.6. Đầu ra

- Danh sách frequent itemsets.
- Danh sách association rules.
- Metrics thực nghiệm.
- Biểu đồ so sánh Apriori và FP-Growth.

---

## 7. Clustering + Association Rule Mining

**Phụ trách:** Quý  
**Deadline:** 05/11/2026

### 7.1. Mục tiêu

Khám phá sự khác biệt về các tổ hợp sản phẩm được mua chung giữa các nhóm khách hàng.

### 7.2. Các bước thực hiện

1. Đọc dữ liệu giao dịch đã xử lý.
2. Đọc kết quả phân cụm khách hàng.
3. Ghép hai tập dữ liệu bằng `CustomerID`.
4. Xây dựng giỏ hàng riêng cho từng cluster.
5. Khai phá luật kết hợp trong từng cluster.
6. So sánh các luật giữa các cluster.
7. So sánh với các luật toàn cục.

### 7.3. Phân tích kết quả

Tập trung vào:

- Các luật phổ biến trong từng cluster.
- Những luật xuất hiện ở nhiều cluster.
- Những luật đặc trưng cho một cluster.
- Sự khác biệt về Support, Confidence và Lift.
- Số lượng giao dịch của từng cluster.

Khi so sánh Support giữa các cluster, cần chú ý đến mẫu số và số lượng giỏ hàng.

Không kết luận luật có Lift cao chắc chắn hữu ích nếu Support quá thấp.

### 7.4. Đầu ra

- Association Rules theo cluster.
- Bảng so sánh các cluster.
- Biểu đồ và nhận xét kết quả.

---

## 8. Evaluation

**Phụ trách:** Quân Văn  
**Deadline:** 10/11/2026

### 8.1. Mục tiêu

Tổng hợp, kiểm tra và đánh giá kết quả của toàn bộ dự án.

### 8.2. Clustering Evaluation

Tổng hợp:

- Silhouette Score.
- Davies–Bouldin Index.
- Số lượng cụm.
- Phân bố khách hàng.
- Đặc trưng từng cụm.

Đánh giá ưu điểm và hạn chế của từng thuật toán.

### 8.3. Association Rule Mining Evaluation

Tổng hợp:

- Thời gian chạy Apriori và FP-Growth.
- Số frequent itemsets.
- Số luật kết hợp.
- Support, Confidence và Lift.
- Độ nhạy với các tham số.

### 8.4. Integrated Evaluation

Đánh giá:

- Sự khác biệt giữa luật toàn cục và luật theo cluster.
- Chất lượng của các luật theo phân khúc.
- Độ ổn định của kết quả.
- Ý nghĩa thực tế và hạn chế của phương pháp.

Nếu triển khai đánh giá khả năng gợi ý sản phẩm, cần tránh rò rỉ dữ liệu từ tập kiểm tra vào quá trình huấn luyện.

### 8.5. Yêu cầu

- Chỉ sử dụng kết quả thực nghiệm thực tế.
- Ghi rõ các tham số được sử dụng.
- Thống nhất dữ liệu đầu vào khi so sánh.
- Không tự tạo số liệu đánh giá.
- Phân biệt tương quan với quan hệ nhân quả.

---

## 9. Quy trình chia sẻ dữ liệu

Dữ liệu gốc và dữ liệu đã xử lý không được commit trực tiếp lên GitHub.

Quy trình làm việc:

1. Mỗi thành viên tải cùng dataset từ Kaggle.
2. Đặt file tại `data/raw/Online_Retail.csv`.
3. Kiên Đỗ hoàn thành và commit mã nguồn Data Processing.
4. Các thành viên pull mã nguồn mới.
5. Chạy script preprocessing để tạo dữ liệu sạch trên máy cá nhân.
6. Kiểm tra kết quả dựa trên cùng phiên bản code và cấu hình.

Nếu cần chia sẻ dữ liệu đã xử lý trực tiếp, có thể sử dụng Google Drive chung của nhóm và ghi rõ phiên bản dữ liệu.

Không sử dụng đường dẫn tuyệt đối phụ thuộc vào máy của một thành viên.

---

## 10. Quy tắc làm việc với Codex

### 10.1. Trước khi lập trình

Codex phải:

1. Đọc `AGENTS.md`.
2. Đọc `README.md`.
3. Kiểm tra cấu trúc repository.
4. Xác định công việc hiện tại.
5. Kiểm tra dữ liệu và mã nguồn đã tồn tại.

### 10.2. Khi lập trình

- Chỉ thực hiện phạm vi được yêu cầu.
- Không tự ý chỉnh sửa module của thành viên khác.
- Ưu tiên mã nguồn Python đơn giản, dễ đọc.
- Sử dụng các thư viện đã khai báo trong requirements.
- Tách logic có thể tái sử dụng vào `src/`.
- Sử dụng notebook cho EDA, trực quan hóa và thực nghiệm.
- Không hardcode đường dẫn tuyệt đối.
- Không tự ý thay đổi cấu trúc dữ liệu dùng chung.
- Không ghi đè dữ liệu gốc.
- Không tạo dataset giả để thay thế dữ liệu thực nghiệm.

### 10.3. Sau khi lập trình

Codex cần báo cáo:

- Các file đã tạo.
- Các file đã chỉnh sửa.
- Chức năng đã triển khai.
- Lệnh chạy.
- Kết quả kiểm thử thực tế.
- Các vấn đề chưa giải quyết.

Không được tuyên bố code chạy thành công nếu chưa thực sự kiểm thử.

### 10.3.1. Kiểm tra khả năng chạy từ bản clone sạch

- Trước khi bàn giao, kiểm tra pipeline trong bản clone hoặc checkout sạch và môi trường Python mới, chỉ dùng các tệp đã được Git theo dõi và dữ liệu gốc tải riêng.
- Không dựa vào dữ liệu trung gian, môi trường ảo hoặc script cục bộ chưa có trên Git để kết luận người khác có thể chạy dự án.
- README phải ghi rõ phiên bản Python, tệp requirements dùng để cài đặt, cách tải và đặt dữ liệu, thứ tự chạy các module, đầu ra cần có và cách chạy kiểm thử.
- Phân biệt kiểm thử độc lập với kiểm thử cần dữ liệu hoặc kết quả trung gian. Nêu rõ bước chưa chạy và các kiểm thử bị bỏ qua.
- Chỉ xác nhận khả năng tái lập trong phạm vi đã thực sự kiểm tra; không xem kết quả có sẵn trên Git là bằng chứng pipeline đã chạy thành công trên môi trường mới.

### 10.4. Git Workflow

- Mỗi thành viên sử dụng branch riêng khi phát triển.
- Commit theo từng nhiệm vụ.
- Sử dụng Pull Request để tích hợp.
- Không force push lên `main`.
- Không commit môi trường ảo hoặc dữ liệu lớn.
- Không sửa những file không liên quan đến nhiệm vụ.

---

## 11. Báo cáo BTL

Báo cáo tuân theo cấu trúc năm chương:

1. Mở đầu.
2. Cơ sở lý thuyết.
3. Phương pháp nghiên cứu.
4. Kết quả và thảo luận.
5. Kết luận và hướng phát triển.

Nội dung báo cáo phải dựa trên mã nguồn, dữ liệu và kết quả thực nghiệm thực tế.

### 11.1. Tệp báo cáo trên Git

- Với báo cáo LaTeX cuối kỳ, chỉ commit bản PDF tại `reports/final_report/main.pdf`.
- Giữ các tệp `.tex`, công cụ dựng báo cáo, tài nguyên LaTeX và gói ZIP chứa bản LaTeX ở máy cá nhân; không đưa lên Git khi chưa có yêu cầu mới.
- Không commit các tệp biên dịch trung gian như `.aux`, `.toc`, `.lof`, `.lot`, `.out`, `.xdv` và `.log`.
- Quy định này áp dụng cho bộ báo cáo LaTeX cuối kỳ; các tài liệu Markdown hướng dẫn và báo cáo kết quả của dự án vẫn được quản lý bằng Git.
- Khi cập nhật PDF, biên dịch và kiểm tra nội dung, bố cục, liên kết mục lục trước khi commit.

Nguồn dataset sử dụng trong tài liệu dự án:

https://www.kaggle.com/datasets/tunguz/online-retail

---

## 12. Nguyên tắc chung

- Ưu tiên tính đúng đắn và khả năng tái lập.
- Không giả định kết quả trước khi thực nghiệm.
- Không tự ý thay đổi phân công công việc.
- Mọi bước xử lý phải có thể giải thích.
- Mọi thuật toán cần được đánh giá phù hợp.
- Code phải có khả năng tích hợp giữa các thành viên.
- Không thực hiện công việc ngoài phạm vi được yêu cầu.

---

## 13. Dashboard trình bày kết quả

### 13.1. Phạm vi

- Dashboard phục vụ trình bày dữ liệu, phân khúc khách hàng theo RFM, luật mua chung sản phẩm và so sánh luật giữa các phân khúc với luật toàn cục.
- Có thể sử dụng Streamlit hoặc công cụ phù hợp khác; việc bổ sung quy định này không đồng nghĩa dashboard đã được triển khai hoặc thư viện đã được cài đặt.
- Không tự bổ sung bài toán, thuật toán hoặc dataset ngoài phạm vi dự án.

### 13.2. Dữ liệu và cách triển khai

- Ưu tiên đọc kết quả đã lưu của pipeline để giao diện phản hồi nhanh. Chỉ chạy lại thuật toán khi người dùng chủ động yêu cầu.
- Nêu rõ bộ lọc đang lọc danh sách luật đã có hay thực sự khai phá lại với tham số mới. Không cho phép diễn giải kết quả lọc như kết quả khai phá đầy đủ ở ngưỡng chưa chạy.
- Dùng lại logic trong `src/`; không viết lại thuật toán phân cụm hoặc khai phá luật trong mã giao diện.
- Đọc cấu hình và kết quả thực tế để xác định mô hình, tham số và ý nghĩa phân khúc; không mặc định mã cụm 0/1 có cùng ý nghĩa giữa các thuật toán.
- Khi thiếu tệp đầu vào, hiển thị tên tệp và hướng dẫn chạy module tạo tệp đó; không tự thay bằng dữ liệu giả.
- Không đưa dữ liệu giao dịch hoặc định danh khách hàng lên Git để phục vụ dashboard. Ghi rõ cách tạo dữ liệu cục bộ từ pipeline.
- Khai báo các thư viện giao diện bổ sung trong tệp requirements phù hợp và hướng dẫn lệnh chạy trong README.

### 13.3. Trình bày và diễn giải

- Hiển thị rõ support, confidence, lift và số giỏ hỗ trợ của luật; khi so sánh giữa các nhóm, hiển thị số giỏ hàng của từng phạm vi.
- Phân biệt số khách hàng, số hóa đơn và số dòng sản phẩm; ghi đơn vị cho các chỉ số và biểu đồ.
- Cho phép xem đặc điểm RFM và phân khúc của khách hàng, tra cứu luật theo sản phẩm và đối chiếu luật theo phân khúc với luật toàn cục khi có dữ liệu phù hợp.
- Mô tả kết quả là liên hệ mua chung trong dữ liệu lịch sử. Không khẳng định khả năng gợi ý tốt hơn hoặc tăng doanh thu khi chưa có đánh giá tương ứng.
- Đối chiếu số liệu trên dashboard với các tệp kết quả dùng cho báo cáo; giải thích rõ nếu khác phiên bản dữ liệu hoặc cấu hình.
