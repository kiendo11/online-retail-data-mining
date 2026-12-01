"""Run with: python -m streamlit run app.py."""

import html

import pandas as pd
import streamlit as st

from src.dashboard import data, ui
from src.dashboard import icons
from src.dashboard.processing import render_processing

st.set_page_config(page_title="Retail Lens · Online Retail", layout="wide")
ui.setup()


def heading(kicker, title, description):
    st.markdown(f'<div class="eyebrow">{kicker}</div>', unsafe_allow_html=True)
    st.title(title)
    st.markdown(f'<div class="intro">{description}</div>', unsafe_allow_html=True)


def count(value):
    return f"{int(value):,}".replace(",", ".")


def table(frame):
    st.dataframe(frame, hide_index=True, use_container_width=True, row_height=40)


def chart(
    frame,
    x,
    y,
    mark="bar",
    color=None,
    height=290,
    xtype="nominal",
    horizontal=False,
    threshold=None,
):
    axis = {"labelAngle": -15 if x == "Tháng" else 0, "labelLimit": 180, "titlePadding": 15}
    if x in ("Nhóm khách hàng", "Phạm vi"):
        axis.update(
            labelExpr="datum.label === 'Mức mua thấp hơn' ? ['Mua không', 'thường xuyên'] : "
            "datum.label === 'Khách có định danh' ? ['Khách có', 'định danh'] : "
            "datum.label === 'Toàn bộ giao dịch' ? ['Toàn bộ', 'giao dịch'] : datum.label",
            labelLineHeight=16,
        )
    encoding = {
        "x": {"field": x, "type": xtype, "axis": axis},
        "y": {"field": y, "type": "quantitative"},
        "tooltip": [{"field": c} for c in frame.columns],
    }
    if horizontal:
        encoding["x"] = {"field": y, "type": "quantitative"}
        encoding["y"] = {
            "field": x,
            "type": xtype,
            "sort": "-x",
            "axis": {"labelLimit": 320, "title": None},
        }
    if color:
        encoding["color"] = {
            "field": color,
            "type": "nominal",
            "legend": {"orient": "bottom", "columns": 2, "title": None, "labelLimit": 230},
            "scale": {
                "range": [
                    "#087f75",
                    "#e7a34d",
                    "#6366f1",
                    "#e879a0",
                    "#0284c7",
                    "#84a338",
                    "#a855f7",
                    "#64748b",
                ]
            },
        }
    spec = {
        "mark": {"type": mark, "color": "#087f75", "tooltip": True},
        "encoding": encoding,
        "height": height,
        "config": {
            "axis": {
                "labelFontSize": 13,
                "titleFontSize": 14,
                "labelColor": "#475569",
                "titleColor": "#334155",
                "gridColor": "#E2E8F0",
            },
            "legend": {"labelFontSize": 13, "labelColor": "#334155"},
        },
    }
    if threshold is not None:
        spec["layer"] = [
            {"mark": spec.pop("mark"), "encoding": spec.pop("encoding")},
            {
                "data": {"values": [{"Ngưỡng support (%)": threshold}]},
                "mark": {"type": "rule", "color": "#B45309", "strokeDash": [6, 4], "size": 2},
                "encoding": {
                    "y": {"field": "Ngưỡng support (%)", "type": "quantitative", "title": y},
                    "tooltip": [{"field": "Ngưỡng support (%)", "type": "quantitative"}],
                },
            },
        ]
    st.vega_lite_chart(frame, spec, use_container_width=True)


page = ui.sidebar()
ui.workspace_header(page)


def overview():
    heading(
        "01 / TỔNG QUAN",
        "Từ giao dịch đến hành vi mua hàng",
        "Khám phá quy mô dữ liệu trước khi tìm hiểu khách hàng và những sản phẩm thường được mua cùng nhau.",
    )
    profile = data.metadata(data.METRICS + "data_profile.json")
    clean = profile["clean"]
    for col, key, name in zip(
        st.columns(4),
        ["rows", "invoices", "customers", "products"],
        ["Dòng giao dịch sạch", "Hóa đơn", "Khách có định danh", "Sản phẩm"],
    ):
        col.metric(name, count(clean[key]))
    ui.note(
        f"Kỳ quan sát: {profile['date_min']} → {profile['date_max']}. Giá trị mua chưa trừ hoàn trả."
    )
    a, b = st.columns([1.25, 1])
    with a, st.container(border=True):
        st.subheader("Hoạt động mua hàng theo tháng")
        monthly = data.csv(data.METRICS + "monthly_sales.csv").rename(
            columns={"InvoiceDate": "Tháng", "invoices": "Số hóa đơn"}
        )
        chart(monthly[["Tháng", "Số hóa đơn"]], "Tháng", "Số hóa đơn", "line")
        ui.note(
            "Tháng 12/2011 chỉ có dữ liệu đến ngày 9; tổng số hóa đơn không đại diện cho cả tháng."
        )
    with b, st.container(border=True):
        st.subheader("Sản phẩm được mua nhiều")
        top = data.csv(data.METRICS + "top_products.csv").nlargest(10, "units")
        names = data.product_names()
        top["Tên sản phẩm"] = top.StockCode.map(lambda code: data.itemset_name(code, names))
        top = top.rename(columns={"units": "Số đơn vị mua"})
        chart(
            top[["Tên sản phẩm", "Số đơn vị mua"]],
            "Tên sản phẩm",
            "Số đơn vị mua",
            height=370,
            horizontal=True,
        )
        ui.note(
            "Xếp hạng theo tổng Quantity. Mua số lượng lớn trong một hóa đơn chưa đồng nghĩa xuất hiện trong nhiều giỏ."
        )
    with st.expander("Dữ liệu được làm sạch như thế nào?", key="cleaning_explanation"):
        render_processing(profile)


def segments():
    heading(
        "02 / KHÁCH HÀNG",
        "Hai góc nhìn về phân khúc",
        "So sánh đặc điểm mua hàng theo Recency, Frequency và Monetary trên cùng tập khách hàng.",
    )
    with st.container(border=True):
        ui.filter_label()
        left, right = st.columns(2)
        algorithm = left.selectbox("Thuật toán", ["K-Means", "Agglomerative"], key="algorithm")
        k = right.slider(
            "Số cụm (k)",
            min_value=2,
            max_value=8,
            value=2,
            step=1,
            key="cluster_k",
            help="Chọn số nhóm khách hàng để xem kết quả thực nghiệm đã lưu. Không chạy lại mô hình.",
        )
    config, metrics, profiles = data.clustering_result(algorithm, k)
    for c, label, value in zip(
        st.columns(3),
        ["Silhouette ↑", "Davies–Bouldin ↓", "Calinski–Harabasz ↑"],
        [metrics.silhouette, metrics.davies_bouldin, metrics.calinski_harabasz],
    ):
        c.metric(label, f"{value:.4f}")
    ui.note(
        f"Log-RFM → chuẩn hóa · {algorithm} · k = {k}. Mũi tên biểu thị chiều tốt hơn của từng chỉ số. "
        "Biểu đồ đọc kết quả đã lưu; luật mua kèm vẫn dùng phân khúc K-Means k = 2 đã chọn cho dự án."
    )
    a, b = st.columns([1, 1.5])
    with a, st.container(border=True):
        st.subheader("Quy mô từng nhóm")
        chart(
            profiles.rename(columns={"customers": "Số khách"}),
            "Nhóm khách hàng",
            "Số khách",
            color="Nhóm khách hàng",
        )
    with b, st.container(border=True):
        st.subheader("Đặc điểm mua hàng điển hình")
        table(
            profiles[
                ["Nhóm khách hàng", "Recency_median", "Frequency_median", "Monetary_median"]
            ].rename(
                columns={
                    "Recency_median": "Trung vị R (ngày)",
                    "Frequency_median": "Trung vị F (hóa đơn)",
                    "Monetary_median": "Trung vị M (giá trị mua)",
                }
            )
        )
        ui.info(
            "R thấp: mua gần đây hơn. F cao: mua nhiều lần hơn. M cao: tổng giá trị mua lớn hơn. "
            "Mã cụm không có thứ hạng và có thể mang ý nghĩa khác nhau khi đổi k hoặc thuật toán."
        )
    st.subheader(f"So sánh hai thuật toán tại k = {k}")
    comparison = []
    for name in ["K-Means", "Agglomerative"]:
        _, result, _ = data.clustering_result(name, k)
        if result.customers != metrics.customers:
            raise ValueError("Hai thuật toán không có cùng số khách hàng để so sánh.")
        comparison.append(
            {
                "Thuật toán": name,
                "Số cụm (k)": k,
                "Silhouette ↑": result.silhouette,
                "Davies–Bouldin ↓": result.davies_bouldin,
                "Calinski–Harabasz ↑": result.calinski_harabasz,
                "Thời gian phân cụm (giây) ↓": result.fit_seconds,
            }
        )
    ui.metric_comparison(pd.DataFrame(comparison))
    ui.note(
        f"Cùng {count(metrics.customers)} khách hàng, đặc trưng log-RFM đã chuẩn hóa và k = {k}. "
        "Silhouette và Calinski–Harabasz càng cao càng tốt; Davies–Bouldin càng thấp càng tốt. "
        "Thời gian là số đo đã lưu, chỉ tính bước phân cụm, phụ thuộc máy và lần chạy. "
        "Giá trị in đậm tốt hơn theo chiều mũi tên; các giá trị bằng nhau sau làm tròn đều được in đậm. "
        "Cần đọc cùng quy mô và đặc điểm cụm trước khi chọn mô hình."
    )
    st.subheader("Tra cứu khách hàng")
    if k != 2:
        ui.note(
            "Hiện có nhãn từng khách hàng cho k = 2. Chọn k = 2 để tra cứu mã khách; "
            "các lựa chọn k khác đang hiển thị số lượng khách và đặc điểm RFM tổng hợp.",
            title="Phạm vi tra cứu khách hàng",
        )
        return
    try:
        clients = data.customers(config_id=config)
    except data.MissingResult:
        ui.info(
            "Chưa có dữ liệu khách hàng trên thiết bị này. Các biểu đồ tổng hợp vẫn có thể xem bình thường."
        )
        return
    ui.note(
        "Gõ mã khách hàng vào ô bên dưới để tìm nhanh. Kết quả hiển thị theo thuật toán bạn đang chọn.",
        title=f"Tra cứu trong {count(len(clients))} khách hàng",
    )
    cid = st.selectbox(
        "Mã khách hàng",
        sorted(clients.CustomerID.tolist()),
        key="customer_id",
        help="Nhấn vào ô và nhập mã khách hàng để tìm kiếm.",
    )
    row = clients.set_index("CustomerID").loc[cid]
    ui.success(f"Khách {cid} · Thuộc cụm {int(row.cluster)}")
    ui.note(
        "Tên nhóm mô tả đặc điểm RFM chung, không có nghĩa mọi khách hàng đều mang đầy đủ các đặc điểm đó. Tổng giá trị mua chưa trừ hoàn trả."
    )
    for c, key, label in zip(
        st.columns(3),
        ["Recency", "Frequency", "Monetary"],
        ["Số ngày từ lần mua gần nhất", "Số hóa đơn", "Tổng giá trị mua"],
    ):
        c.metric(label, f"{row[key]:,.2f}" if key == "Monetary" else count(row[key]))
    if algorithm == "K-Means" and st.button("Dùng phân khúc này để tra cứu sản phẩm mua kèm"):
        st.session_state["rule_group"] = row.group
        ui.success("Đã chọn phân khúc. Mở trang “Sản phẩm mua kèm” để tiếp tục.")


def recommendations():
    heading(
        "03 / GIỎ HÀNG",
        "Khám phá sản phẩm mua kèm",
        "Chọn sản phẩm trong giỏ để xem những luật mua chung phù hợp với toàn bộ tiền đề của luật.",
    )
    frame = data.rules()
    with st.container(key="rule_filters"):
        ui.filter_label()
        group = st.selectbox(
            "Phạm vi giao dịch", list(data.GROUPS), format_func=data.GROUPS.get, key="rule_group"
        )
        groups = data.csv(data.METRICS + "cluster_association/group_summary.csv").set_index("group")
        ui.note(
            f"Mẫu số: {count(groups.loc[group, 'invoices'])} hóa đơn. Chỉ lọc các luật đã khai phá với support ≥ 1%, confidence ≥ 50%, lift ≥ 1."
        )
        descriptions = {}
        for r in frame.itertuples():
            for code, desc in zip(str(r.antecedent).split(), str(r.antecedent_desc).split(" | ")):
                descriptions.setdefault(code, desc)
        available = sorted(descriptions)
        singles = frame.loc[
            frame.group.eq(group) & ~frame.antecedent.str.contains(" "), "antecedent"
        ]
        default = [str(singles.iloc[0])] if not singles.empty else []
        st.session_state.setdefault("basket", default)
        basket = st.multiselect(
            "Sản phẩm đã có trong giỏ",
            available,
            key="basket",
            format_func=lambda p: descriptions[p],
        )
        a, b, c = st.columns(3)
        support = (
            a.slider(
                "Support tối thiểu (%)",
                1.0,
                5.0,
                1.0,
                0.01,
                key="min_support",
                format="%.2f",
                help="Tỷ lệ hóa đơn chứa đồng thời sản phẩm ở cả hai vế của luật trong phạm vi đã chọn.",
            )
            / 100
        )
        confidence = (
            b.slider(
                "Confidence tối thiểu (%)",
                50,
                100,
                50,
                5,
                key="min_confidence",
                help="Trong các hóa đơn chứa đủ sản phẩm ở vế trái, tỷ lệ cũng chứa sản phẩm ở vế phải.",
            )
            / 100
        )
        lift = c.number_input(
            "Lift tối thiểu",
            min_value=1.0,
            value=1.0,
            step=0.5,
            key="min_lift",
            help="Lift lớn hơn 1: hai vế được mua chung nhiều hơn mức kỳ vọng nếu độc lập; chưa thể suy ra tác động doanh thu.",
        )
    result = data.filter_rules(frame, group, basket, support, confidence, lift)
    # A consequent already in the basket is not an additional product.
    result = result.loc[result.consequent.map(lambda s: not set(str(s).split()) <= set(basket))]
    st.subheader(f"{len(result)} luật phù hợp")
    if result.empty:
        ui.info(
            "Không có luật phù hợp trong kết quả đã lưu. Hãy chọn thêm sản phẩm hoặc giảm bộ lọc về mức ban đầu."
        )
        return
    st.caption(f"Hiển thị {min(15, len(result))} luật đầu theo confidence và số giỏ hỗ trợ.")
    for row in result.head(15).itertuples():
        st.markdown(
            f'<div class="rule"><small>KHI GIỎ CÓ {html.escape(str(row.antecedent_desc))}</small><br>'
            f"<b>{icons.svg('arrow-right')}{html.escape(str(row.consequent_desc))}</b><br>"
            f"Support {row.support:.2%} · Confidence {row.confidence:.2%} · Lift {row.lift:.2f} · "
            f"{count(row.count)} giỏ hỗ trợ</div>",
            unsafe_allow_html=True,
        )
    table(
        result[
            [
                "antecedent_desc",
                "consequent_desc",
                "count",
                "support",
                "confidence",
                "lift",
            ]
        ].rename(
            columns={
                "antecedent_desc": "Giỏ có",
                "consequent_desc": "Sản phẩm mua kèm",
                "count": "Giỏ hỗ trợ",
            }
        )
    )
    st.download_button(
        "Tải các luật đã lọc (CSV)",
        result.to_csv(index=False).encode("utf-8-sig"),
        file_name="filtered_rules.csv",
        mime="text/csv",
    )
    ui.note(
        "Luật mô tả mua chung trong lịch sử, chưa xác nhận xác suất mua khi được giới thiệu hoặc tác động doanh thu."
    )


def compare():
    heading(
        "04 / SO SÁNH",
        "Cùng một luật, khác nhóm khách hàng",
        "Đối chiếu trên cùng nội dung luật để phân biệt mức đồng mua với ảnh hưởng của quy mô nhóm.",
    )
    union = data.comparison()
    parameters = data.metadata(
        data.METRICS + "cluster_association/cluster_association_summary.json"
    )["parameters"]
    mined_support = float(parameters["min_support"])
    support_percent = float(st.session_state.get("min_support", mined_support * 100))
    support_threshold = support_percent / 100
    ui.note(
        f"Ngưỡng support đối chiếu: {support_percent:g}% — dùng mức đang chọn tại “Sản phẩm mua kèm”, "
        f"mặc định theo ngưỡng khai phá đã lưu {mined_support:.0%}. "
        "Đường nét đứt màu cam biểu thị ngưỡng này. Thay bộ lọc chỉ đối chiếu kết quả đã lưu, không khai phá lại."
    )
    pairs = (
        union[["antecedent", "consequent"]]
        .drop_duplicates()
        .sort_values(["antecedent", "consequent"])
    )
    options = list(pairs.itertuples(index=False, name=None))
    names = data.product_names()
    chosen = st.selectbox(
        "Luật cần so sánh",
        options,
        key="comparison_rule",
        format_func=lambda p: (
            f"{data.itemset_name(p[0], names)} → {data.itemset_name(p[1], names)}"
        ),
    )
    subset = union.loc[union.antecedent.eq(chosen[0]) & union.consequent.eq(chosen[1])].copy()
    subset["Phạm vi"] = subset.group.map(data.GROUPS)
    subset["Support (%)"] = subset.support * 100
    subset["Confidence (%)"] = subset.confidence * 100
    subset["Đạt ngưỡng support?"] = subset.support.ge(support_threshold).map(
        {True: "Đạt", False: "Chưa đạt"}
    )
    a, b = st.columns(2)
    with a, st.container(border=True):
        chart(
            subset[["Phạm vi", "n_baskets", "joint_count", "Support (%)", "Đạt ngưỡng support?"]],
            "Phạm vi",
            "Support (%)",
            height=280,
            threshold=support_percent,
        )
    with b, st.container(border=True):
        chart(subset, "Phạm vi", "Confidence (%)", height=280)
    table(
        subset[
            [
                "Phạm vi",
                "n_baskets",
                "joint_count",
                "Support (%)",
                "Đạt ngưỡng support?",
                "Confidence (%)",
                "lift",
            ]
        ].rename(columns={"n_baskets": "Tổng hóa đơn", "joint_count": "Giỏ hỗ trợ", "lift": "Lift"})
    )
    ui.note(
        "Support = số giỏ chứa đủ hai vế / tổng hóa đơn của phạm vi tương ứng. Một luật không đạt ngưỡng ở nhóm nhỏ vẫn có thể xuất hiện trong dữ liệu nhóm đó."
        " Đạt ngưỡng support chỉ nói về độ phổ biến; để đạt bộ lọc luật còn phải xét confidence và lift."
    )
    ui.note(
        "Danh sách gồm các luật đã được đếm lại trên bốn phạm vi; một số luật hiển thị có thể dưới ngưỡng khai phá của từng nhóm."
    )


try:
    {
        "Tổng quan": overview,
        "Phân khúc khách hàng": segments,
        "Sản phẩm mua kèm": recommendations,
        "So sánh phân khúc": compare,
    }[page]()
except data.MissingResult as exc:
    ui.warning(f"Chưa có tệp kết quả: {exc}")
    st.write(
        "Chạy pipeline theo thứ tự trong README: tiền xử lý → phân cụm → khai phá luật → tích hợp → Evaluation, rồi tải lại trang."
    )
except (ValueError, KeyError, pd.errors.ParserError) as exc:
    ui.error(f"Tệp kết quả chưa phù hợp với cấu trúc dashboard: {exc}")
    ui.note("Hãy tạo lại kết quả từ cùng phiên bản pipeline trước khi đối chiếu.")
