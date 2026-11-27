"""Presentation and navigation only; no data transformations."""

from pathlib import Path
import html

import streamlit as st
from src.dashboard import icons

PAGES = {
    "Tổng quan": "layout-dashboard",
    "Phân khúc khách hàng": "users-round",
    "Sản phẩm mua kèm": "shopping-basket",
    "So sánh phân khúc": "chart-no-axes-combined",
}
FILTER_KEYS = (
    "algorithm",
    "cluster_k",
    "customer_id",
    "rule_group",
    "basket",
    "min_support",
    "min_confidence",
    "min_lift",
    "comparison_rule",
)


def metric_comparison(frame):
    """Render a large comparison table; arrow headers define the preferred direction."""
    displayed = frame.round(4)
    best = {}
    for column in frame.columns:
        if column.endswith("↑"):
            best[column] = displayed[column].max()
        elif column.endswith("↓"):
            best[column] = displayed[column].min()
    headers = "".join(f'<th scope="col">{html.escape(column)}</th>' for column in frame.columns)
    rows = []
    for values in displayed.itertuples(index=False, name=None):
        cells = []
        for index, (column, value) in enumerate(zip(frame.columns, values)):
            label = f"{value:.4f}" if column in best else html.escape(str(value))
            if column in best and value == best[column]:
                cells.append(f'<td class="metric-best"><strong>{label}</strong></td>')
            elif index == 0:
                cells.append(f'<th scope="row">{label}</th>')
            else:
                cells.append(f"<td>{label}</td>")
        rows.append("<tr>" + "".join(cells) + "</tr>")
    st.markdown(
        '<div class="metric-comparison" tabindex="0" role="region" '
        'aria-label="So sánh chỉ số phân cụm"><table>'
        f"<thead><tr>{headers}</tr></thead><tbody>{''.join(rows)}</tbody></table></div>",
        unsafe_allow_html=True,
    )


def setup():
    icon_css = ""
    for index, name in enumerate(PAGES.values()):
        icon_css += button_icon_css(f"nav_{index}", name)
    st.markdown(
        "<style>"
        + Path(__file__).with_name("styles.css").read_text(encoding="utf-8")
        + icon_css
        + "</style>",
        unsafe_allow_html=True,
    )
    # Detach values from widget cleanup when their page is not rendered.
    # This also preserves the empty basket rather than restoring default products.
    for key in FILTER_KEYS:
        if key in st.session_state:
            st.session_state[key] = st.session_state[key]
    st.session_state.setdefault("current_page", "Tổng quan")


def navigate(page):
    st.session_state.current_page = page


def workspace_header(page):
    st.markdown(
        f"""<div class="workspace-bar">
        <div class="workspace-title"><span class="workspace-symbol">{icons.svg("chart-column-increasing")}</span> Retail Lens
        <span class="workspace-divider">/</span><span class="workspace-page">{html.escape(page)}</span></div>
        <span class="workspace-badge">ONLINE RETAIL · PHÂN TÍCH DỮ LIỆU</span>
        </div>""",
        unsafe_allow_html=True,
    )


def button_icon_css(key, name):
    # The native button keeps its label, keyboard handling and callbacks.
    return (
        f'.st-key-{key} button::before{{content:"";display:inline-block;flex:0 0 19px;'
        f"width:19px;height:19px;background:currentColor;"
        f'mask:url("{icons.data_uri(name)}") center/contain no-repeat;'
        f'-webkit-mask:url("{icons.data_uri(name)}") center/contain no-repeat;}}'
    )


def note(text, title="Cách đọc kết quả", icon="book-open-check", kind="info"):
    if kind not in {"info", "warning", "success", "error"}:
        raise ValueError("Unknown callout style")
    role = "alert" if kind in {"warning", "error"} else "note"
    st.markdown(
        f'<div class="analysis-note callout-{kind}" role="{role}">'
        f'<span class="callout-icon">{icons.svg(icon)}</span><div class="callout-content">'
        f'<div class="note-title">{html.escape(title)}</div>'
        f'<div class="note-body">{html.escape(str(text))}</div></div></div>',
        unsafe_allow_html=True,
    )


def info(text):
    note(text, icon="info")


def warning(text):
    note(text, title="Lưu ý", icon="triangle-alert", kind="warning")


def error(text):
    note(text, title="Không thể hiển thị kết quả", icon="triangle-alert", kind="error")


def success(text):
    note(text, title="Kết quả", icon="circle-check", kind="success")


def filter_label():
    st.markdown(
        f'<div class="filter-heading">{icons.svg("sliders-horizontal")}<span>Bộ lọc</span></div>',
        unsafe_allow_html=True,
    )


def sidebar():
    with st.sidebar:
        st.markdown(
            f"""<div class="retail-brand"><span class="retail-mark">{icons.svg("chart-column-increasing")}</span>
            <span>Retail Lens</span></div>
            <div class="retail-subtitle">ONLINE RETAIL · DATA MINING</div>""",
            unsafe_allow_html=True,
        )
        st.divider()
        st.markdown('<div class="retail-nav-label">KHÁM PHÁ DỮ LIỆU</div>', unsafe_allow_html=True)
        with st.container(key="retail_nav"):
            for index, (label, icon) in enumerate(PAGES.items()):
                st.button(
                    label,
                    key=f"nav_{index}",
                    use_container_width=True,
                    type="primary" if st.session_state.current_page == label else "secondary",
                    on_click=navigate,
                    args=(label,),
                )
        with st.container(key="retail_footer"):
            st.divider()
            st.markdown(
                '<div class="retail-history">Dữ liệu lịch sử: 12/2010 – 12/2011</div>',
                unsafe_allow_html=True,
            )
    return st.session_state.current_page
