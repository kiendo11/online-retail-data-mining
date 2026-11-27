"""Explain the existing preprocessing outputs without changing the pipeline."""

import streamlit as st

from src.dashboard import data, ui


# Descriptions follow the order and conditions in src.data.preprocessing.
CLEANING_STEPS = {
    "exact_duplicate": (
        "Dòng trùng hoàn toàn",
        "So sánh cả tám cột sau chuẩn hóa và giữ lần xuất hiện đầu tiên. "
        "Hai dòng chỉ trùng mã hóa đơn và sản phẩm chưa đủ để loại, vì có thể khác số lượng hoặc đơn giá. "
        "Dữ liệu không có mã riêng cho từng dòng hóa đơn, nên việc coi các dòng giống hệt là ghi lặp vẫn là một giả định.",
    ),
    "invalid_required_fields": (
        "Thiếu trường bắt buộc hoặc giá trị không hợp lệ",
        "Kiểm tra mã hóa đơn, mã sản phẩm, ngày mua, số lượng và đơn giá; đồng thời kiểm tra "
        "Quantity, UnitPrice và LineAmount là số hữu hạn. Thiếu những thông tin này làm mất khả năng "
        "dựng giỏ, tính thời gian mua hoặc giá trị mua. CustomerID không thuộc điều kiện loại ở bước này.",
    ),
    "cancellation_invoice": (
        "Hóa đơn hủy hoặc điều chỉnh có tiền tố C",
        "Tách các dòng có InvoiceNo bắt đầu bằng C, không phân biệt chữ hoa và chữ thường. "
        "Chúng không được xem như lần mua thêm sản phẩm. Bước này chưa ghép hóa đơn C với hóa đơn mua gốc để trừ giá trị hoàn trả.",
    ),
    "nonpositive_quantity": (
        "Số lượng không dương",
        "Tách các dòng Quantity ≤ 0 còn lại sau bước hóa đơn C. Chúng có thể liên quan đến hoàn trả "
        "hoặc điều chỉnh nghiệp vụ, không mặc định đều là lỗi nhập liệu. Tập phân tích chỉ giữ số lượng mua dương.",
    ),
    "nonpositive_price": (
        "Đơn giá không dương",
        "Tách các dòng UnitPrice ≤ 0. Giá bằng 0 có thể là hàng tặng hoặc nghiệp vụ khác, "
        "nhưng nằm ngoài phạm vi mua hàng hóa có thanh toán của nghiên cứu; không có nghĩa mọi giao dịch giá 0 đều sai.",
    ),
    "non_product_code": (
        "Mã dịch vụ và kế toán đã xác định",
        "Tách các mã POST, DOT, M/m, C2, D, S, BANK CHARGES, AMAZONFEE, CRUK và B để hạn chế "
        "luật phản ánh phí, giảm giá hoặc điều chỉnh thay vì hàng hóa. Không loại mọi mã chứa chữ: "
        "nhiều mã sản phẩm hợp lệ có hậu tố chữ.",
    ),
}


def number(value):
    return f"{int(value):,}".replace(",", ".")


def render_processing(profile):
    """Render explanations using the same saved profile and audit as the report."""
    audit = data.csv(data.METRICS + "cleaning_audit.csv")
    raw, clean = profile["raw"], profile["clean"]
    ui.note(
        "Mỗi dòng là một mặt hàng trong hóa đơn, không phải một lần mua hay một khách hàng. "
        "Một hóa đơn có thể chứa nhiều dòng; một khách có thể có nhiều hóa đơn.",
        title="Đọc đúng đơn vị dữ liệu",
        icon="info",
    )
    for col, label, value in zip(
        st.columns(3),
        ["Dòng ban đầu", "Dòng được tách", "Dòng được giữ"],
        [raw["rows"], audit.removed.sum(), clean["rows"]],
    ):
        col.metric(label, number(value))

    process, retained, outputs = st.tabs(
        ["Quy trình làm sạch", "Dữ liệu được giữ lại", "Chuẩn bị cho hai bài toán"]
    )
    with process:
        st.markdown("#### 1. Chuẩn hóa trước khi lọc")
        st.write(
            "Giữ nguyên CSV gốc, xử lý trên bản sao: bỏ khoảng trắng đầu và cuối chuỗi, "
            "đổi chuỗi rỗng thành giá trị thiếu; đọc Quantity và UnitPrice dưới dạng số, "
            "InvoiceDate theo tháng/ngày/năm kèm giờ và phút. Giá trị không chuyển đổi được "
            "trở thành thiếu để kiểm tra ở bước tiếp theo."
        )
        st.write(
            "Mã hóa đơn và mã sản phẩm được giữ dạng chuỗi. CustomerID được chuẩn hóa thành "
            "chuỗi số nguyên dương (ví dụ 12346.0 → 12346); mã không hợp lệ được xem là thiếu. "
            "LineAmount = Quantity × UnitPrice, không làm tròn từng dòng trước khi cộng."
        )
        st.markdown("#### 2. Lọc tuần tự và ghi nhận lý do")
        ui.note(
            "Mỗi dòng chỉ được tính vào lý do loại đầu tiên phù hợp. Các điều kiện có thể "
            "chồng lặp, nên không cộng số dòng bất thường trong dữ liệu thô để suy ra tổng bị loại. "
            "Ví dụ, nhiều dòng có số lượng âm đã được tách ở bước hóa đơn C.",
            title="Cách đọc số dòng bị loại",
        )
        readable = audit.rename(
            columns={
                "step": "Bước xử lý",
                "before": "Trước bước",
                "removed": "Bị loại",
                "after": "Còn lại",
            }
        ).copy()
        readable["Bước xử lý"] = audit.step.map(
            lambda step: CLEANING_STEPS.get(step, (step, ""))[0]
        )
        st.dataframe(readable, hide_index=True, use_container_width=True, row_height=40)
        for index, row in enumerate(audit.itertuples(), 1):
            title, reason = CLEANING_STEPS.get(
                row.step, (row.step, "Chưa có mô tả cho bước xử lý này.")
            )
            with st.container(border=True, key=f"cleaning_step_{index}"):
                st.markdown(f"**{index}. {title} · Tách {number(row.removed)} dòng**")
                st.write(reason)
                st.caption(
                    f"{number(row.before)} dòng trước bước → {number(row.after)} dòng còn lại"
                )

    with retained:
        st.markdown("#### Thiếu mã khách vẫn có thể dùng để tìm sản phẩm mua chung")
        missing = clean["missing"]["CustomerID"]
        st.write(
            f"Sau làm sạch, {number(missing)} dòng thiếu CustomerID vẫn được giữ cho luật toàn cục. "
            "Một giỏ hàng được xác định bằng InvoiceNo, nên không nhất thiết phải biết người mua. "
            "Các dòng này không được dùng tính RFM và không được tự gán vào một phân khúc."
        )
        ui.note(
            "Không điền tất cả CustomerID thiếu bằng một mã chung, vì cách đó sẽ gộp nhiều người "
            "thành một khách giả và làm lệch Frequency, Monetary. Description và Country thiếu "
            "cũng không phải lý do loại độc lập; StockCode là khóa xác định sản phẩm.",
            title="Không suy đoán thông tin còn thiếu",
            icon="info",
        )
        st.markdown("#### Giá trị lớn chưa chắc là dữ liệu sai")
        st.write(
            "Các đơn số lượng hoặc giá trị lớn vẫn được giữ nếu đáp ứng điều kiện giao dịch mua. "
            "Đó có thể là mua sỉ. Quy trình không tự cắt ngọn hay loại mọi điểm vượt ngưỡng thống kê. "
            "Ở bước phân cụm, biến đổi log và chuẩn hóa giúp xem xét ảnh hưởng của phân bố lệch; "
            "chúng không sửa số lượng hoặc đơn giá trong giao dịch sạch."
        )
        ui.warning(
            "Tách hóa đơn hủy chưa đồng nghĩa đã trừ hoàn trả khỏi lần mua gốc. "
            "Monetary và LineAmount đang phản ánh giá trị mua trước đối soát hoàn trả, "
            "không phải doanh thu ròng hoặc lợi nhuận. Giá trị mua lớn cũng chưa chứng minh khách mua thường xuyên."
        )

    with outputs:
        st.markdown("#### Một tập giao dịch sạch, hai cách tổng hợp")
        left, right = st.columns(2)
        with left, st.container(border=True):
            st.subheader("Phân cụm khách hàng")
            st.write(
                f"Dùng {number(clean['rows'] - clean['missing']['CustomerID'])} dòng có mã khách "
                f"để tổng hợp {number(clean['customers'])} khách thành bảng RFM, mỗi khách một dòng."
            )
            st.markdown(
                "- **Recency:** số ngày từ lần mua gần nhất đến ngày tham chiếu.\n"
                "- **Frequency:** số InvoiceNo phân biệt, không phải số dòng sản phẩm.\n"
                "- **Monetary:** tổng LineAmount của các lần mua được giữ lại, chưa trừ hoàn trả."
            )
        with right, st.container(border=True):
            st.subheader("Luật mua chung")
            st.write(
                f"Dùng toàn bộ {number(clean['rows'])} dòng sạch để dựng "
                f"{number(clean['invoices'])} giỏ theo InvoiceNo, kể cả hóa đơn thiếu mã khách."
            )
            st.markdown(
                "- Mỗi StockCode chỉ hiện diện **một lần trong giỏ**.\n"
                "- Quantity không nhân số lần xuất hiện khi tính support.\n"
                "- Luật theo phân khúc chỉ dùng các giỏ ghép được với nhãn khách qua CustomerID."
            )
        ui.note(
            "Một đơn mua số lượng lớn có thể làm Monetary tăng mạnh, nhưng vẫn chỉ đóng góp "
            "một giỏ cho support của một tổ hợp sản phẩm. Vì vậy, giá trị mua và mức phổ biến "
            "của sản phẩm trong các giỏ là hai góc nhìn khác nhau.",
            title="Vì sao hai bài toán dùng dữ liệu khác nhau?",
        )
        st.markdown("#### Kiểm tra trước khi phân tích")
        st.write(
            "Tập mua được kiểm tra không còn thiếu trường bắt buộc, hóa đơn C, mã nghiệp vụ "
            "trong danh sách loại hoặc dòng trùng hoàn toàn; Quantity và UnitPrice đều dương, "
            "LineAmount hữu hạn và khớp phép nhân. Đây là kiểm tra theo phạm vi nghiên cứu, "
            "không xác nhận mọi giao dịch còn lại đều đã được đối soát về nghiệp vụ."
        )
        st.caption(
            "Đầu ra: cleaned_transactions.csv giữ tám cột gốc và LineAmount; "
            "excluded_transactions.csv lưu các dòng bị tách, lý do đầu tiên và vị trí trong CSV gốc."
        )
