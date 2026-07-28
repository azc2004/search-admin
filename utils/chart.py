"""Plotly 차트 유틸"""
import plotly.graph_objects as go
from core.models import ProductItem, DeviceStatItem


def create_traffic_line_chart(buckets, interval: str):
    """트래픽 라인 차트"""
    x = [b.key_as_string for b in buckets]
    y = [b.doc_count for b in buckets]

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=x, y=y, mode="lines+markers",
        fill="tozeroy",
        line=dict(color="#6366f1", width=2),
        marker=dict(size=4),
        name="검색량",
    ))
    fig.update_layout(
        height=350,
        margin=dict(l=40, r=20, t=30, b=40),
        xaxis_title="시간" if interval == "hour" else "날짜",
        yaxis_title="검색량",
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        hovermode="x unified",
    )
    return fig


def create_score_distribution_chart(items: list[ProductItem]):
    """스코어 분포 차트 (이중 라인)"""
    if not items:
        return None
    x = list(range(1, len(items) + 1))
    scores = [item.score for item in items]
    popular = []
    for item in items:
        if item.sales_summary and item.sales_summary.popular_score:
            popular.append(item.sales_summary.popular_score)
        else:
            popular.append(0)

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=scores, mode="lines+markers", name="Score", line=dict(color="#6366f1", width=2)))
    fig.add_trace(go.Scatter(x=x, y=popular, mode="lines+markers", name="Popular Score", line=dict(color="#f59e0b", width=2)))
    fig.update_layout(
        height=250,
        margin=dict(l=40, r=20, t=30, b=40),
        xaxis_title="순위",
        yaxis_title="점수",
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        hovermode="x unified",
    )
    return fig


def create_sunburst_chart(data: list[DeviceStatItem], title: str = ""):
    """계층형 선버스트 차트"""
    ids = []
    labels = []
    parents = []
    values = []

    for item in data:
        ids.append(item.label)
        labels.append(item.label)
        parents.append("")
        values.append(item.value)
        for child in item.children:
            ids.append(f"{item.label}-{child.label}")
            labels.append(child.label)
            parents.append(item.label)
            values.append(child.value)

    fig = go.Figure(go.Sunburst(
        ids=ids, labels=labels, parents=parents, values=values,
        branchvalues="total",
        textinfo="label+percent entry",
        hovertemplate="<b>%{label}</b><br>값: %{value:,.0f}<br>비율: %{percentEntry}<extra></extra>",
    ))
    fig.update_layout(
        height=350,
        margin=dict(l=10, r=10, t=30 if title else 10, b=10),
        title=title if title else None,
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def create_keyword_bar_chart(keywords, title: str = "", color: str = "#6366f1"):
    """키워드 랭킹 바 차트"""
    if not keywords:
        return None
    words = [k.word for k in keywords[:20]][::-1]
    counts = [k.count for k in keywords[:20]][::-1]

    fig = go.Figure(go.Bar(
        x=counts, y=words, orientation="h",
        marker_color=color,
        text=counts,
        textposition="outside",
    ))
    fig.update_layout(
        height=max(400, len(words) * 25),
        margin=dict(l=100, r=40, t=40, b=30),
        title=title,
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        yaxis=dict(tickfont=dict(size=12)),
        showlegend=False,
    )
    return fig


def create_donut_chart(data: list[DeviceStatItem], title: str = ""):
    """도넛 차트"""
    labels = [d.label for d in data]
    values = [d.value for d in data]

    fig = go.Figure(go.Pie(
        labels=labels, values=values,
        hole=0.5,
        textinfo="label+percent",
        hovertemplate="<b>%{label}</b><br>값: %{value:,.0f}<br>비율: %{percent}<extra></extra>",
    ))
    fig.update_layout(
        height=300,
        margin=dict(l=10, r=10, t=40, b=10),
        title=title,
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        showlegend=True,
    )
    return fig
