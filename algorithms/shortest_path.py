"""C 模块：单目标最短路径算法。

对应作业要求中的三种选路策略：
1. distance    —— 最短距离策略：Dijkstra，边权为 distance；
2. time        —— 最短时间策略：边权为 distance / (congestion * ideal_speed)；
3. multi_modal —— 交通工具最短时间策略：状态扩展图上的 Dijkstra，
                  状态为 (顶点, 交通工具)，支持步行 / 自行车 / 电瓶车及混合换乘。

所有算法均基于 algorithms.graph.Graph 自己实现，不调用第三方图库。
"""

from __future__ import annotations

import heapq
from dataclasses import dataclass, field

from algorithms.graph import ALL_MODES, MODE_COLUMN, Edge, Graph

# 各交通工具相对边 ideal_speed 的速度倍率（自拟参数，可在报告中说明）
MODE_SPEED_FACTOR = {
    "walk": 1.0,
    "bike": 2.0,
    "shuttle": 1.5,
}

INF = float("inf")


@dataclass(frozen=True)
class Segment:
    """路径中的一段有向道路，记录所用交通工具。"""

    from_vertex: int
    to_vertex: int
    edge_id: int
    mode: str
    distance: float
    time: float


@dataclass
class RouteResult:
    """单目标路径规划结果。"""

    found: bool
    strategy: str
    path: list[int] = field(default_factory=list)
    segments: list[Segment] = field(default_factory=list)
    total_distance: float = 0.0
    total_time: float = 0.0
    cost: float = 0.0  # 按当前策略优化的主代价（距离或时间）
    reason: str = ""

    @property
    def modes(self) -> list[str]:
        """按路段顺序列出使用的交通工具。"""
        return [segment.mode for segment in self.segments]


def _effective_congestion(edge: Edge, congestion_overrides: dict[int, float] | None) -> float:
    """获取边的当前拥挤度，支持随时间变化的覆盖值。"""
    if congestion_overrides and edge.id in congestion_overrides:
        return congestion_overrides[edge.id]
    return edge.congestion


def _edge_cost_and_time(
    edge: Edge,
    strategy: str,
    mode: str,
    congestion_overrides: dict[int, float] | None,
) -> tuple[float, float]:
    """返回 (优化代价, 实际通行时间)。distance 策略的代价是距离，其余是时间。"""
    congestion = _effective_congestion(edge, congestion_overrides)
    speed_factor = MODE_SPEED_FACTOR.get(mode, 1.0) if strategy == "multi_modal" else 1.0
    travel_time = edge.travel_time(speed_factor=speed_factor, congestion=congestion)
    cost = edge.distance if strategy == "distance" else travel_time
    return cost, travel_time


def _dijkstra_simple(
    graph: Graph,
    start: int,
    end: int,
    strategy: str,
    congestion_overrides: dict[int, float] | None,
) -> RouteResult:
    """普通 Dijkstra：状态为顶点，适用于最短距离与最短时间策略。"""
    dist: dict[int, float] = {start: 0.0}
    prev: dict[int, tuple[int, Edge, float]] = {}
    heap: list[tuple[float, int]] = [(0.0, start)]

    while heap:
        current_cost, vertex = heapq.heappop(heap)
        if current_cost > dist[vertex] + 1e-9:
            continue
        if vertex == end:
            break
        for edge in graph.neighbors(vertex):
            cost, travel_time = _edge_cost_and_time(edge, strategy, "walk", congestion_overrides)
            new_cost = current_cost + cost
            if new_cost + 1e-9 < dist.get(edge.end, INF):
                dist[edge.end] = new_cost
                prev[edge.end] = (vertex, edge, travel_time)
                heapq.heappush(heap, (new_cost, edge.end))

    if end not in dist:
        return RouteResult(False, strategy, reason=f"从顶点 {start} 无法到达顶点 {end}")

    path = [end]
    segments: list[Segment] = []
    total_distance = 0.0
    total_time = 0.0
    cursor = end
    while cursor != start:
        parent, edge, travel_time = prev[cursor]
        segments.append(
            Segment(parent, cursor, edge.id, "walk", edge.distance, travel_time)
        )
        total_distance += edge.distance
        total_time += travel_time
        path.append(parent)
        cursor = parent
    path.reverse()
    segments.reverse()
    return RouteResult(
        True, strategy, path, segments, total_distance, total_time, dist[end]
    )


def _dijkstra_multimodal(
    graph: Graph,
    start: int,
    end: int,
    allowed_modes: tuple[str, ...],
    congestion_overrides: dict[int, float] | None,
    transfer_penalty: float,
) -> RouteResult:
    """状态扩展图 Dijkstra：状态 = (顶点, 交通工具)。

    转移分两类：
    - 沿边行驶：仅当道路允许当前交通工具时，按实际速度计算时间；
    - 同点换乘：在同一顶点切换交通工具，代价为 transfer_penalty（默认 0，
      对应「自行车随处可取、电瓶车上车即走」的作业假设）。
    """
    modes = tuple(mode for mode in allowed_modes if mode in ALL_MODES)
    if not modes:
        return RouteResult(False, "multi_modal", reason="未指定任何可用交通工具")

    # 起点可选择任意允许交通工具，初始代价均为 0
    dist: dict[tuple[int, str], float] = {}
    prev: dict[tuple[int, str], tuple[tuple[int, str], Edge | None, str | None, float]] = {}
    heap: list[tuple[float, int, str]] = []
    for mode in modes:
        dist[(start, mode)] = 0.0
        heapq.heappush(heap, (0.0, start, mode))

    while heap:
        current_cost, vertex, mode = heapq.heappop(heap)
        if current_cost > dist[(vertex, mode)] + 1e-9:
            continue

        # 转移 1：沿允许的道路行驶
        for edge in graph.neighbors(vertex, mode=mode):
            _, travel_time = _edge_cost_and_time(edge, "multi_modal", mode, congestion_overrides)
            new_cost = current_cost + travel_time
            state = (edge.end, mode)
            if new_cost + 1e-9 < dist.get(state, INF):
                dist[state] = new_cost
                prev[state] = ((vertex, mode), edge, None, travel_time)
                heapq.heappush(heap, (new_cost, edge.end, mode))

        # 转移 2：同顶点换乘其他交通工具
        for other_mode in modes:
            if other_mode == mode:
                continue
            state = (vertex, other_mode)
            new_cost = current_cost + transfer_penalty
            if new_cost + 1e-9 < dist.get(state, INF):
                dist[state] = new_cost
                prev[state] = ((vertex, mode), None, other_mode, transfer_penalty)
                heapq.heappush(heap, (new_cost, vertex, other_mode))

    candidates = [(dist[(end, mode)], mode) for mode in modes if (end, mode) in dist]
    if not candidates:
        return RouteResult(False, "multi_modal", reason=f"从顶点 {start} 无法到达顶点 {end}")
    best_cost, best_mode = min(candidates)

    # 回溯状态链，合并连续同顶点换乘，生成路段序列
    # 起点允许以任意交通工具出发，因此终止条件是回到任一 (start, mode) 初始状态
    start_states = {(start, mode) for mode in modes}
    state = (end, best_mode)
    raw_steps: list[tuple[tuple[int, str], Edge | None, str | None, float]] = []
    while state not in start_states and state in prev:
        step = prev[state]
        raw_steps.append(step)
        state = step[0]
    if state not in start_states:
        return RouteResult(False, "multi_modal", reason="路径回溯不完整")

    raw_steps.reverse()
    segments: list[Segment] = []
    pending_mode: str | None = None
    for (from_state, edge, transfer_to, travel_time) in raw_steps:
        if edge is not None:
            mode = pending_mode or from_state[1]
            segments.append(
                Segment(edge.start, edge.end, edge.id, mode, edge.distance, travel_time)
            )
            pending_mode = None
        elif transfer_to is not None:
            pending_mode = transfer_to

    path = [start]
    for segment in segments:
        path.append(segment.to_vertex)
    total_distance = sum(segment.distance for segment in segments)
    total_time = sum(segment.time for segment in segments)
    return RouteResult(True, "multi_modal", path, segments, total_distance, total_time, best_cost)


def shortest_path(
    graph: Graph,
    start: int,
    end: int,
    strategy: str = "distance",
    allowed_modes: tuple[str, ...] = ALL_MODES,
    congestion_overrides: dict[int, float] | None = None,
    transfer_penalty: float = 0.0,
) -> RouteResult:
    """单目标路径规划统一入口。

    :param strategy: "distance" / "time" / "multi_modal"
    :param allowed_modes: multi_modal 策略下可选的交通工具
    :param congestion_overrides: {edge_id: 新拥挤度}，用于模拟拥挤度随时间变化
    :param transfer_penalty: 换乘一次的时间代价（默认 0）
    """
    if start not in graph.vertices:
        return RouteResult(False, strategy, reason=f"起点 {start} 不存在")
    if end not in graph.vertices:
        return RouteResult(False, strategy, reason=f"终点 {end} 不存在")
    if start == end:
        return RouteResult(True, strategy, [start], [], 0.0, 0.0, 0.0)
    if strategy not in ("distance", "time", "multi_modal"):
        return RouteResult(False, strategy, reason=f"不支持的策略：{strategy}")

    if strategy == "multi_modal":
        return _dijkstra_multimodal(
            graph, start, end, allowed_modes, congestion_overrides, transfer_penalty
        )
    return _dijkstra_simple(graph, start, end, strategy, congestion_overrides)


def distance_between(
    graph: Graph,
    from_vertex: int,
    to_vertex: int,
    strategy: str = "distance",
) -> float | None:
    """供 B 模块「附近设施按路径距离排序」调用的便捷接口。

    不可达时返回 None，调用方应将其排在最后或过滤掉。
    """
    result = shortest_path(graph, from_vertex, to_vertex, strategy=strategy)
    return result.total_distance if result.found else None
