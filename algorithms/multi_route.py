"""C 模块：途经多点并返回起点的路线规划。

作业要求：从当前位置出发，参观多个目标后返回当前位置。
枚举全部顺序的复杂度为 n!（PPT 第20-21页），因此提供三种方法：
1. nearest_neighbor_2opt —— 最近邻点法 + 途程改善法（2-opt），适合大规模目标；
2. branch_and_bound      —— 分支限界法，带下界剪枝，适合中等规模目标；
3. brute_force           —— 全枚举，仅作小规模结果与性能对比基线。

算法流程：先用单目标最短路径构造「关键点两两距离矩阵」，再在缩减的
完全图上求 TSP 回路，最后把每段最短路径展开为完整顶点序列。
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field

from algorithms.graph import ALL_MODES, Graph
from algorithms.shortest_path import INF, RouteResult, Segment, shortest_path

MAX_ENUM_TARGETS = 8
MAX_BRANCH_TARGETS = 12


@dataclass
class MultiRouteResult:
    """多目标路线规划结果。"""

    found: bool
    method: str
    strategy: str
    order: list[int] = field(default_factory=list)
    path: list[int] = field(default_factory=list)
    segments: list[Segment] = field(default_factory=list)
    total_distance: float = 0.0
    total_time: float = 0.0
    cost: float = 0.0
    comparison: dict[str, float] = field(default_factory=dict)
    reason: str = ""


PairMatrix = dict[tuple[int, int], RouteResult]


def _build_pair_matrix(
    graph: Graph,
    key_points: list[int],
    strategy: str,
    allowed_modes: tuple[str, ...],
    congestion_overrides: dict[int, float] | None,
) -> tuple[PairMatrix, str]:
    """计算关键点两两最短路径矩阵；返回 (矩阵, 不可达说明)。"""
    matrix: PairMatrix = {}
    for a, b in itertools.permutations(key_points, 2):
        result = shortest_path(
            graph, a, b, strategy, allowed_modes, congestion_overrides
        )
        if not result.found:
            return matrix, f"关键点 {a} 到 {b} 不可达，无法规划完整多目标路线"
        matrix[(a, b)] = result
    return matrix, ""


def _matrix_cost(matrix: PairMatrix, a: int, b: int, strategy: str) -> float:
    """取关键点 a→b 的优化代价（距离策略取距离，时间策略取时间）。"""
    return matrix[(a, b)].cost


def _order_cost(
    order: list[int], start: int, matrix: PairMatrix, strategy: str
) -> float:
    """计算 start → order... → start 回路的总代价。"""
    if not order:
        return 0.0
    cost = _matrix_cost(matrix, start, order[0], strategy)
    for prev_point, next_point in zip(order, order[1:]):
        cost += _matrix_cost(matrix, prev_point, next_point, strategy)
    cost += _matrix_cost(matrix, order[-1], start, strategy)
    return cost


def _nearest_neighbor_order(
    start: int, targets: list[int], matrix: PairMatrix, strategy: str
) -> list[int]:
    """最近邻点法：每步选择距离当前点最近且未访问的目标。"""
    remaining = set(targets)
    order: list[int] = []
    current = start
    while remaining:
        nxt = min(remaining, key=lambda point: _matrix_cost(matrix, current, point, strategy))
        order.append(nxt)
        remaining.remove(nxt)
        current = nxt
    return order


def _two_opt_improve(
    start: int, order: list[int], matrix: PairMatrix, strategy: str
) -> list[int]:
    """途程改善法（2-opt）：反转任意片段直到无法进一步降低回路代价。"""
    best = list(order)
    best_cost = _order_cost(best, start, matrix, strategy)
    improved = True
    while improved:
        improved = False
        for i in range(len(best) - 1):
            for j in range(i + 1, len(best)):
                candidate = best[:i] + best[i : j + 1][::-1] + best[j + 1 :]
                candidate_cost = _order_cost(candidate, start, matrix, strategy)
                if candidate_cost + 1e-9 < best_cost:
                    best, best_cost = candidate, candidate_cost
                    improved = True
    return best


def _brute_force_order(
    start: int, targets: list[int], matrix: PairMatrix, strategy: str
) -> list[int] | None:
    """全枚举求最优顺序，超过规模上限时返回 None 以避免 n! 爆炸。"""
    if len(targets) > MAX_ENUM_TARGETS:
        return None
    return list(
        min(
            itertools.permutations(targets),
            key=lambda perm: _order_cost(list(perm), start, matrix, strategy),
        )
    )


def _branch_and_bound_order(
    start: int, targets: list[int], matrix: PairMatrix, strategy: str
) -> list[int] | None:
    """分支限界法：按当前代价 + 剩余点最小出边代价下界剪枝。"""
    if len(targets) > MAX_BRANCH_TARGETS:
        return None

    n = len(targets)
    min_out = {
        point: min(_matrix_cost(matrix, point, other, strategy) for other in targets if other != point)
        for point in targets
    }
    best_order: list[int] = []
    best_cost = INF

    def search(current: int, visited: list[int], remaining: set[int], cost: float) -> None:
        nonlocal best_order, best_cost
        if not remaining:
            total = cost + _matrix_cost(matrix, current, start, strategy)
            if total + 1e-9 < best_cost:
                best_cost = total
                best_order = list(visited)
            return
        # 下界：已有代价 + 剩余点各自最小出边之和；不可能优于当前最优则剪枝
        lower_bound = cost + sum(min_out[point] for point in remaining)
        if lower_bound >= best_cost - 1e-9:
            return
        for point in sorted(remaining, key=lambda p: _matrix_cost(matrix, current, p, strategy)):
            remaining.remove(point)
            visited.append(point)
            search(
                point,
                visited,
                remaining,
                cost + _matrix_cost(matrix, current, point, strategy),
            )
            visited.pop()
            remaining.add(point)

    search(start, [], set(targets), 0.0)
    return best_order


def _expand_order(
    start: int,
    order: list[int],
    matrix: PairMatrix,
) -> tuple[list[int], list[Segment], float, float]:
    """把关键点顺序展开为完整顶点路径与路段列表。"""
    points = [start] + order + [start]
    path: list[int] = [start]
    segments: list[Segment] = []
    total_distance = 0.0
    total_time = 0.0
    for a, b in zip(points, points[1:]):
        result = matrix[(a, b)]
        path.extend(result.path[1:])
        segments.extend(result.segments)
        total_distance += result.total_distance
        total_time += result.total_time
    return path, segments, total_distance, total_time


def multi_target_route(
    graph: Graph,
    start: int,
    targets: list[int],
    strategy: str = "distance",
    method: str = "nearest_neighbor_2opt",
    allowed_modes: tuple[str, ...] = ALL_MODES,
    congestion_overrides: dict[int, float] | None = None,
    compare_methods: bool = False,
) -> MultiRouteResult:
    """规划从 start 出发、访问全部 targets 并返回 start 的最优路线。

    :param method: "nearest_neighbor_2opt" / "branch_and_bound" / "brute_force"
    :param compare_methods: 为 True 时同时计算其他可行方法的结果，便于报告对比
    """
    if start not in graph.vertices:
        return MultiRouteResult(False, method, strategy, reason=f"起点 {start} 不存在")
    for target in targets:
        if target not in graph.vertices:
            return MultiRouteResult(False, method, strategy, reason=f"目标点 {target} 不存在")

    # 目标去重并剔除起点
    unique_targets = list(dict.fromkeys(point for point in targets if point != start))
    if not unique_targets:
        return MultiRouteResult(True, method, strategy, [start], [start], [], 0.0, 0.0, 0.0)

    key_points = [start] + unique_targets
    matrix, error = _build_pair_matrix(
        graph, key_points, strategy, allowed_modes, congestion_overrides
    )
    if error:
        return MultiRouteResult(False, method, strategy, reason=error)

    solvers = {
        "nearest_neighbor_2opt": lambda: _two_opt_improve(
            start, _nearest_neighbor_order(start, unique_targets, matrix, strategy), matrix, strategy
        ),
        "branch_and_bound": lambda: _branch_and_bound_order(start, unique_targets, matrix, strategy),
        "brute_force": lambda: _brute_force_order(start, unique_targets, matrix, strategy),
    }
    if method not in solvers:
        return MultiRouteResult(False, method, strategy, reason=f"不支持的方法：{method}")

    order = solvers[method]()
    if order is None:
        limit = MAX_ENUM_TARGETS if method == "brute_force" else MAX_BRANCH_TARGETS
        return MultiRouteResult(
            False,
            method,
            strategy,
            reason=f"目标数量 {len(unique_targets)} 超过 {method} 的上限 {limit}，请改用 nearest_neighbor_2opt",
        )

    path, segments, total_distance, total_time = _expand_order(start, order, matrix)
    result = MultiRouteResult(
        True,
        method,
        strategy,
        order,
        path,
        segments,
        total_distance,
        total_time,
        _order_cost(order, start, matrix, strategy),
    )
    if compare_methods:
        # 额外计算其他可行方法的结果，供测试与报告对比
        for name, solver in solvers.items():
            alt_order = solver()
            if alt_order is not None:
                result.comparison[name] = _order_cost(alt_order, start, matrix, strategy)
    return result
