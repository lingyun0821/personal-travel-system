"""C 模块业务接口层。

供页面层调用，并向 B 模块（附近设施按路径距离排序）提供统一接口。
所有函数返回普通 dict，避免页面层直接依赖算法层的数据结构。
"""

from __future__ import annotations

from algorithms.graph import ALL_MODES, Graph, load_graph
from algorithms.multi_route import multi_target_route
from algorithms.shortest_path import distance_between, shortest_path


def get_graph(db_path=None) -> Graph:
    """获取道路有向图（与 A 的数据层对接入口）。"""
    return load_graph(db_path)


def vertex_options(graph: Graph | None = None) -> list[tuple[str, int]]:
    """返回下拉框可用的 (显示名, 顶点编号) 列表。"""
    graph = graph or get_graph()
    return [(f"{v.id} - {v.name}", v.id) for v in graph.vertices.values()]


def _describe_segments(graph: Graph, segments) -> list[dict]:
    """把算法层的 Segment 转成便于页面展示的字典列表。"""
    return [
        {
            "from": graph.vertices[seg.from_vertex].name,
            "to": graph.vertices[seg.to_vertex].name,
            "edge_id": seg.edge_id,
            "mode": seg.mode,
            "distance": round(seg.distance, 2),
            "time": round(seg.time, 2),
        }
        for seg in segments
    ]


def plan_route(
    start: int,
    end: int,
    strategy: str = "distance",
    allowed_modes: tuple[str, ...] = ALL_MODES,
    congestion_overrides: dict[int, float] | None = None,
    transfer_penalty: float = 0.0,
    graph: Graph | None = None,
) -> dict:
    """单目标路线规划。

    返回字段：ok / path / path_names / segments / distance / time / modes / reason
    """
    graph = graph or get_graph()
    result = shortest_path(
        graph,
        start,
        end,
        strategy=strategy,
        allowed_modes=allowed_modes,
        congestion_overrides=congestion_overrides,
        transfer_penalty=transfer_penalty,
    )
    if not result.found:
        return {"ok": False, "reason": result.reason}

    return {
        "ok": True,
        "path": result.path,
        "path_names": [graph.vertices[vid].name for vid in result.path],
        "segments": _describe_segments(graph, result.segments),
        "distance": round(result.total_distance, 2),
        "time": round(result.total_time, 2),
        "modes": result.modes,
        "cost": round(result.cost, 2),
        "reason": "",
    }


def plan_multi_route(
    start: int,
    targets: list[int],
    strategy: str = "distance",
    method: str = "nearest_neighbor_2opt",
    allowed_modes: tuple[str, ...] = ALL_MODES,
    congestion_overrides: dict[int, float] | None = None,
    compare_methods: bool = False,
    graph: Graph | None = None,
) -> dict:
    """多目标路线规划（参观完返回起点）。

    返回字段：ok / order / path / path_names / segments / distance / time / cost / comparison / reason
    """
    graph = graph or get_graph()
    result = multi_target_route(
        graph,
        start,
        targets,
        strategy=strategy,
        method=method,
        allowed_modes=allowed_modes,
        congestion_overrides=congestion_overrides,
        compare_methods=compare_methods,
    )
    if not result.found:
        return {"ok": False, "reason": result.reason}

    return {
        "ok": True,
        "order": result.order,
        "order_names": [graph.vertices[vid].name for vid in result.order],
        "path": result.path,
        "path_names": [graph.vertices[vid].name for vid in result.path],
        "segments": _describe_segments(graph, result.segments),
        "distance": round(result.total_distance, 2),
        "time": round(result.total_time, 2),
        "cost": round(result.cost, 2),
        "comparison": result.comparison,
        "reason": "",
    }


def distance_between_vertices(
    from_vertex: int,
    to_vertex: int,
    strategy: str = "distance",
    graph: Graph | None = None,
) -> float | None:
    """供 B 模块「附近设施按路径距离排序」调用的接口；不可达返回 None。"""
    return distance_between(graph or get_graph(), from_vertex, to_vertex, strategy=strategy)
