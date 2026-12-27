"""C 模块独立页面：路线规划与路径展示。

目前不修改 app.py，由组长集成时引入；也可单独运行预览：
    streamlit run pages/route_plan.py

地图展示说明：此处绘制的是景区/校园内部道路的「拓扑示意图」（顶点坐标 + 道路连线），
不加载任何外部地图瓦片；若后续需要真实地理底图，须使用腾讯地图等合规服务。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import altair as alt
import pandas as pd
import streamlit as st

from algorithms.graph import ALL_MODES, load_graph
from modules.route import plan_multi_route, plan_route, vertex_options

STRATEGY_LABELS = {
    "distance": "最短距离",
    "time": "最短时间（考虑拥挤度）",
    "multi_modal": "交通工具最短时间（可混合换乘）",
}
METHOD_LABELS = {
    "nearest_neighbor_2opt": "最近邻 + 2-opt（推荐，适合较多目标）",
    "branch_and_bound": "分支限界法（精确，目标较多时较慢）",
    "brute_force": "全枚举（仅作小规模对比基线）",
}
MODE_NAMES = {"walk": "步行", "bike": "自行车", "shuttle": "电瓶车"}
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_SOURCES = {
    "A 原始数据（data/）": None,
    "补齐数据（data_supplement/，达标规模）": PROJECT_ROOT / "data_supplement",
}


def _has_real_coordinates(graph) -> bool:
    """判断当前顶点是否已使用真实经纬度坐标（北邮沙河校区附近）。"""
    return any(115 <= v.x <= 117 and 39 <= v.y <= 41 for v in graph.vertices.values())


def _vertex_categories(graph) -> dict[str, int]:
    """统计顶点类别，用于提示是否为两层顶点模型。"""
    counts: dict[str, int] = {}
    for vertex in graph.vertices.values():
        key = vertex.category or "未分类"
        counts[key] = counts.get(key, 0) + 1
    return counts


def _draw_topology(
    graph, highlight_path: list[int], show_labels: bool = True, max_edges: int | None = None
) -> None:
    """用 Altair 绘制内部道路拓扑示意图，高亮规划出的路径。"""
    highlight_pairs = set(zip(highlight_path, highlight_path[1:]))
    highlight_rows, normal_rows = [], []
    for edge in graph.edges:
        if edge.start not in graph.vertices or edge.end not in graph.vertices:
            continue
        a, b = graph.vertices[edge.start], graph.vertices[edge.end]
        row = {
            "x1": a.x, "y1": a.y, "x2": b.x, "y2": b.y,
            "kind": "高亮路径" if (edge.start, edge.end) in highlight_pairs else "道路",
            "road_type": edge.road_type or "未标注",
            "label": f"{a.name} → {b.name}",
            "start_id": edge.start,
            "end_id": edge.end,
        }
        (highlight_rows if row["kind"] == "高亮路径" else normal_rows).append(row)
    if max_edges is not None:
        normal_rows = normal_rows[:max(0, max_edges - len(highlight_rows))]
    edge_rows = highlight_rows + normal_rows
    if not edge_rows:
        st.info("暂无道路数据")
        return
    used_ids: set[int] = set(highlight_path)
    for row in edge_rows:
        used_ids.add(row["start_id"])
        used_ids.add(row["end_id"])

    edges_df = pd.DataFrame(edge_rows)
    base = alt.Chart(edges_df).mark_line(strokeWidth=2).encode(
        x="x1:Q", y="y1:Q", x2="x2:Q", y2="y2:Q",
        color=alt.Color("kind:N", scale=alt.Scale(domain=["道路", "高亮路径"], range=["#9aa5b1", "#e45756"])),
        strokeDash=alt.StrokeDash("kind:N", scale=alt.Scale(domain=["道路", "高亮路径"], range=[[], []] )),
        tooltip=["label", "kind", "road_type"],
    )
    nodes_df = pd.DataFrame(
        [
            {"x": graph.vertices[vid].x, "y": graph.vertices[vid].y,
             "name": graph.vertices[vid].name, "id": vid}
            for vid in used_ids if vid in graph.vertices
        ]
    )
    nodes = alt.Chart(nodes_df).mark_circle(size=140 if len(nodes_df) <= 60 else 40).encode(
        x="x:Q", y="y:Q", color=alt.value("#2c7fb8"), tooltip=["id", "name"]
    )
    chart = base + nodes
    if show_labels:
        labels = alt.Chart(nodes_df).mark_text(dy=-14, fontSize=11).encode(
            x="x:Q", y="y:Q", text="name:N"
        )
        chart = chart + labels
    st.altair_chart(chart.properties(height=360), use_container_width=True)


def render() -> None:
    """渲染路线规划页面。"""
    st.set_page_config(page_title="路线规划", page_icon="🗺️", layout="wide")
    st.title("路线规划与路径展示")

    st.sidebar.subheader("数据源")
    source_key = st.sidebar.radio("选择路网数据", list(DATA_SOURCES.keys()))
    data_dir = DATA_SOURCES[source_key]
    graph = load_graph(data_dir=data_dir)
    options = vertex_options(graph)
    if not options:
        st.warning("图中尚无顶点，请先由 A 模块导入数据或生成补齐数据")
        return

    label_to_id = {label: vid for label, vid in options}
    labels = [label for label, _ in options]
    categories = _vertex_categories(graph)
    category_text = "、".join(f"{name} {count}" for name, count in sorted(categories.items()))
    st.caption(
        f"数据源：{source_key}｜{len(graph.vertices)} 个顶点、{len(graph.edges)} 条有向边"
        f"（{category_text}）；"
        + ("坐标来源：含真实经纬度（map.osm / osm_graph_nodes）" if _has_real_coordinates(graph)
           else "坐标来源：占位布局（等待 A 导入真实坐标）")
    )

    st.sidebar.subheader("选路参数")
    show_labels = st.sidebar.checkbox("显示节点名称标签", value=len(graph.vertices) <= 60)
    strategy_key = st.sidebar.selectbox(
        "选路策略", list(STRATEGY_LABELS.keys()), format_func=lambda k: STRATEGY_LABELS[k]
    )
    mode_keys = st.sidebar.multiselect(
        "可用交通工具（仅交通工具策略生效）",
        list(ALL_MODES),
        default=list(ALL_MODES),
        format_func=lambda k: MODE_NAMES[k],
    )
    congestion_peak = st.sidebar.checkbox("模拟高峰拥挤（拥挤度减半）", value=False)
    congestion_overrides = (
        {edge.id: max(0.05, edge.congestion * 0.5) for edge in graph.edges}
        if congestion_peak
        else None
    )

    tab_single, tab_multi = st.tabs(["单目标路线", "多目标路线"])

    with tab_single:
        start_label = st.selectbox("当前位置", labels, key=f"single_start_{source_key}")
        end_label = st.selectbox("目标地点", labels, key=f"single_end_{source_key}")
        if st.button("规划路线", key="single_go"):
            result = plan_route(
                label_to_id[start_label],
                label_to_id[end_label],
                strategy=strategy_key,
                allowed_modes=tuple(mode_keys) or ALL_MODES,
                congestion_overrides=congestion_overrides,
                graph=graph,
            )
            if not result["ok"]:
                st.error(result["reason"])
            else:
                col1, col2 = st.columns(2)
                col1.metric("总距离（米）", result["distance"])
                col2.metric("总时间（秒）", result["time"])
                st.success(" → ".join(result["path_names"]))
                st.dataframe(pd.DataFrame(result["segments"]), use_container_width=True)
                _draw_topology(graph, result["path"], show_labels,
                               max_edges=600 if len(graph.edges) > 1000 else None)

    with tab_multi:
        start_label = st.selectbox("出发/返回位置", labels, key=f"multi_start_{source_key}")
        target_labels = st.multiselect("选择要参观的目标", labels, key=f"multi_targets_{source_key}")
        method_key = st.selectbox(
            "多目标算法", list(METHOD_LABELS.keys()), format_func=lambda k: METHOD_LABELS[k]
        )
        if st.button("规划多目标路线", key="multi_go"):
            result = plan_multi_route(
                label_to_id[start_label],
                [label_to_id[label] for label in target_labels],
                strategy=strategy_key,
                method=method_key,
                allowed_modes=tuple(mode_keys) or ALL_MODES,
                congestion_overrides=congestion_overrides,
                compare_methods=True,
                graph=graph,
            )
            if not result["ok"]:
                st.error(result["reason"])
            else:
                col1, col2 = st.columns(2)
                col1.metric("总距离（米）", result["distance"])
                col2.metric("总时间（秒）", result["time"])
                st.success(" → ".join(result["path_names"]))
                if result["comparison"]:
                    st.caption("算法代价对比：" + "，".join(
                        f"{METHOD_LABELS.get(k, k)}={round(v, 2)}"
                        for k, v in result["comparison"].items()
                    ))
                st.dataframe(pd.DataFrame(result["segments"]), use_container_width=True)
                _draw_topology(graph, result["path"], show_labels,
                               max_edges=600 if len(graph.edges) > 1000 else None)


if __name__ == "__main__":
    render()
