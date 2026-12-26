"""C 模块路线算法规模压测脚本（报告「算法对比」实测数据来源）。

运行方式：
    PYTHONPATH=. python -m tests.benchmark_route

场景一：合成大图（220 顶点 / 440+ 有向边 / 10 个目标）。
场景二：符合 A/B/C 接口契约的「交叉口 + 建筑物」vertices 表临时库
        （200 地点 / 4800 顶点 / 10000 有向边），经 load_graph() 加载后压测。

两个场景均使用 tests/route_fixtures.py 生成的临时数据，不改动 A 的正式数据。
"""

from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path

from algorithms.graph import ALL_MODES, Graph, load_graph
from algorithms.multi_route import (
    MAX_BRANCH_TARGETS,
    MAX_ENUM_TARGETS,
    _branch_and_bound_order,
    _brute_force_order,
    _build_pair_matrix,
    _nearest_neighbor_order,
    _order_cost,
    _two_opt_improve,
)
from algorithms.shortest_path import shortest_path
from tests.route_fixtures import build_intersection_building_db, build_synthetic_graph


def _seconds(action):
    """执行 action 并返回 (结果, 耗时秒)。"""
    begin = time.perf_counter()
    value = action()
    return value, time.perf_counter() - begin


def _benchmark_scenario(
    title: str,
    graph: Graph,
    load_seconds: float,
    targets: list[int],
    strategies: tuple[str, ...] = ("distance",),
    start: int = 1,
) -> dict:
    print(f"\n{'=' * 72}")
    print(title)
    print(f"{'=' * 72}")
    print(
        f"顶点数 V={len(graph.vertices)}  有向边数 E={len(graph.edges)}  "
        f"图加载/构造耗时={load_seconds:.4f}s  目标点数={len(targets)}"
    )

    summary: dict = {
        "title": title,
        "vertices": len(graph.vertices),
        "edges": len(graph.edges),
        "load_seconds": round(load_seconds, 4),
        "targets": len(targets),
        "single_target": {},
        "strategies": {},
    }

    # 单目标三种策略在大规模图上的耗时
    end_vertex = max(graph.vertices)
    for strategy in ("distance", "time", "multi_modal"):
        result, elapsed = _seconds(lambda s=strategy: shortest_path(graph, start, end_vertex, s))
        summary["single_target"][strategy] = {
            "found": result.found,
            "seconds": round(elapsed, 4),
            "distance": round(result.total_distance, 1),
            "time": round(result.total_time, 1),
        }
        print(
            f"单目标 {strategy:<12} 可达={result.found}  耗时={elapsed:.4f}s  "
            f"距离={result.total_distance:.1f}  时间={result.total_time:.1f}"
        )

    for strategy in strategies:
        key_points = [start] + targets
        (matrix, error), matrix_seconds = _seconds(
            lambda: _build_pair_matrix(graph, key_points, strategy, ALL_MODES, None)
        )
        if error:
            print(f"[{strategy}] 两两矩阵构建失败：{error}")
            summary["strategies"][strategy] = {"error": error}
            continue

        print(
            f"\n[{strategy}] 两两最短路径矩阵 {len(key_points)}×{len(key_points)}"
            f"（{len(key_points) * (len(key_points) - 1)} 次 Dijkstra）耗时={matrix_seconds:.4f}s"
        )

        solvers = {
            "nearest_neighbor_2opt": lambda: _two_opt_improve(
                start,
                _nearest_neighbor_order(start, targets, matrix, strategy),
                matrix,
                strategy,
            ),
            "branch_and_bound": lambda: _branch_and_bound_order(start, targets, matrix, strategy),
            "brute_force": lambda: _brute_force_order(start, targets, matrix, strategy),
        }
        limits = {"branch_and_bound": MAX_BRANCH_TARGETS, "brute_force": MAX_ENUM_TARGETS}
        rows: dict[str, dict] = {}
        optimum: float | None = None

        for name, solver in solvers.items():
            if len(targets) > limits.get(name, len(targets)):
                print(f"  {name:<22} 目标数超过上限 {limits[name]}，已拦截（避免 n! 爆炸）")
                rows[name] = {"skipped": True, "limit": limits[name]}
                continue
            order, elapsed = _seconds(solver)
            if order is None:
                print(f"  {name:<22} 无可行解")
                rows[name] = {"skipped": True}
                continue
            cost = _order_cost(order, start, matrix, strategy)
            if name in ("brute_force", "branch_and_bound"):
                optimum = cost if optimum is None else min(optimum, cost)
            rows[name] = {"cost": round(cost, 2), "seconds": round(elapsed, 6)}
            print(f"  {name:<22} 回路代价={cost:>10.2f}  求顺序耗时={elapsed:.6f}s")

        if optimum is not None and "nearest_neighbor_2opt" in rows and "cost" in rows["nearest_neighbor_2opt"]:
            gap = (rows["nearest_neighbor_2opt"]["cost"] - optimum) / optimum * 100
            rows["nearest_neighbor_2opt"]["gap_percent"] = round(gap, 2)
            print(f"  最近邻+2-opt 相对精确最优解偏差 = {gap:.2f}%")

        summary["strategies"][strategy] = {
            "matrix_seconds": round(matrix_seconds, 4),
            "methods": rows,
        }
    return summary


def main() -> None:
    # 场景一：合成大图
    graph, build_seconds = _seconds(lambda: build_synthetic_graph())
    targets_10 = list(range(10, 20))
    results = [
        _benchmark_scenario(
            "场景一：合成大图压测（构造数据，不落盘）",
            graph,
            build_seconds,
            targets_10,
        )
    ]

    # 场景一补充：8 个目标时三种方法全跑，验证最优性一致
    results.append(
        _benchmark_scenario(
            "场景一补充：8 个目标（三种方法全枚举对照）",
            graph,
            0.0,
            targets_10[:8],
        )
    )

    # 场景二：交叉口 + 建筑物 vertices 表模型
    with tempfile.TemporaryDirectory(prefix="route_bench_") as tmp:
        db_path = Path(tmp) / "vertices_demo.db"
        stats = build_intersection_building_db(db_path)
        graph2, load_seconds = _seconds(lambda: load_graph(db_path))
        print(f"\n[场景二临时库统计] {json.dumps(stats, ensure_ascii=False)}")
        assert len(graph2.vertices) == stats["vertices"]
        assert len(graph2.edges) == stats["edges"]
        # 取第 1 个地点内的 10 个建筑物作为目标，覆盖「同一地点内部多目标」场景
        targets_buildings = list(range(5, 15))
        results.append(
            _benchmark_scenario(
                "场景二：交叉口 + 建筑物 vertices 表（10 个目标）",
                graph2,
                load_seconds,
                targets_buildings,
            )
        )
        results.append(
            _benchmark_scenario(
                "场景二补充：8 个目标（三种方法全枚举对照）",
                graph2,
                0.0,
                targets_buildings[:8],
            )
        )

    if "--json" in sys.argv:
        print("\n=== JSON 结果 ===")
        print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
