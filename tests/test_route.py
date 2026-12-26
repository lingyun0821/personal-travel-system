"""C 模块正式测试用例（unittest）。

覆盖：
- 最短距离 / 最短时间 / 拥挤度变化 / 交通工具限制 / 混合换乘
- 起终点相同、不可达、目标重复、空目标、超规模保护
- 多目标三种方法的最优性对比与距离矩阵接口 distance_between
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from algorithms.graph import Edge, Graph, Vertex, load_graph
from algorithms.multi_route import multi_target_route
from algorithms.shortest_path import distance_between, shortest_path


def _make_graph() -> Graph:
    """构造用于精确验算结果的小型有向图。"""
    graph = Graph()
    for vid in (1, 2, 3, 4):
        graph.add_vertex(Vertex(vid, f"顶点{vid}"))
    graph.add_edge(Edge(1, 1, 2, 100, ideal_speed=1, congestion=1, walkable=True, bikeable=False))
    graph.add_edge(Edge(2, 2, 3, 100, ideal_speed=1, congestion=1, walkable=False, bikeable=True))
    graph.add_edge(Edge(3, 3, 4, 100, ideal_speed=1, congestion=1, walkable=True, shuttle_available=True))
    graph.add_edge(Edge(4, 1, 4, 500, ideal_speed=1, congestion=1, walkable=True, bikeable=True))
    return graph


class TestShortestPath(unittest.TestCase):
    def setUp(self) -> None:
        self.graph = _make_graph()

    def test_shortest_distance(self) -> None:
        result = shortest_path(self.graph, 1, 4, strategy="distance")
        self.assertTrue(result.found)
        self.assertEqual(result.path, [1, 2, 3, 4])
        self.assertAlmostEqual(result.total_distance, 300.0)
        self.assertAlmostEqual(result.cost, 300.0)

    def test_shortest_time_multi_modal(self) -> None:
        """自行车与电瓶车速度更快，混合换乘应得到最短时间路线。"""
        result = shortest_path(self.graph, 1, 4, strategy="multi_modal")
        self.assertTrue(result.found)
        self.assertEqual(result.path, [1, 2, 3, 4])
        self.assertEqual(result.modes, ["walk", "bike", "shuttle"])
        self.assertAlmostEqual(result.total_distance, 300.0)
        self.assertLess(result.total_time, 300.0)

    def test_mode_restrictions(self) -> None:
        """自行车不可通行 1→2，只选 bike 时 1→3 应当不可达。"""
        result = shortest_path(self.graph, 1, 3, strategy="multi_modal", allowed_modes=("bike",))
        self.assertFalse(result.found)
        self.assertIn("无法到达", result.reason)

    def test_congestion_change(self) -> None:
        """拥挤度变化应改变最短时间策略的选择。"""
        graph = Graph()
        for vid in (1, 2, 3):
            graph.add_vertex(Vertex(vid, f"V{vid}"))
        graph.add_edge(Edge(1, 1, 2, 100, ideal_speed=1, congestion=1.0, walkable=True))
        graph.add_edge(Edge(2, 2, 3, 100, ideal_speed=1, congestion=1.0, walkable=True))
        graph.add_edge(Edge(3, 1, 3, 300, ideal_speed=1, congestion=1.0, walkable=True))

        self.assertEqual(shortest_path(graph, 1, 3, "time").path, [1, 2, 3])
        changed = shortest_path(graph, 1, 3, "time", congestion_overrides={1: 0.1})
        self.assertEqual(changed.path, [1, 3])

    def test_same_start_and_end(self) -> None:
        result = shortest_path(self.graph, 1, 1, strategy="distance")
        self.assertTrue(result.found)
        self.assertEqual(result.path, [1])
        self.assertEqual(result.total_distance, 0.0)

    def test_unreachable(self) -> None:
        graph = Graph()
        graph.add_vertex(Vertex(1, "A"))
        graph.add_vertex(Vertex(2, "B"))
        result = shortest_path(graph, 1, 2)
        self.assertFalse(result.found)
        self.assertIsNone(distance_between(graph, 1, 2))

    def test_invalid_vertex_and_strategy(self) -> None:
        self.assertFalse(shortest_path(self.graph, 99, 2).found)
        self.assertFalse(shortest_path(self.graph, 1, 2, strategy="unknown").found)

    def test_distance_between(self) -> None:
        self.assertAlmostEqual(distance_between(self.graph, 1, 4), 300.0)


class TestMultiTargetRoute(unittest.TestCase):
    def setUp(self) -> None:
        self.graph = load_graph()

    def test_methods_agree_on_small_targets(self) -> None:
        """小规模目标下，枚举 / 分支限界 / 最近邻+2-opt 应得到相同最优代价。"""
        results = {
            method: multi_target_route(
                self.graph, 1, [2, 3, 4], method=method, compare_methods=True
            )
            for method in ("brute_force", "branch_and_bound", "nearest_neighbor_2opt")
        }
        for result in results.values():
            self.assertTrue(result.found, result.reason)
            self.assertEqual(result.path[0], 1)
            self.assertEqual(result.path[-1], 1)
        self.assertAlmostEqual(results["brute_force"].cost, results["branch_and_bound"].cost)
        self.assertAlmostEqual(results["nearest_neighbor_2opt"].cost, results["brute_force"].cost)
        self.assertAlmostEqual(results["brute_force"].comparison["branch_and_bound"], results["brute_force"].cost)

    def test_duplicate_targets_and_empty_targets(self) -> None:
        empty = multi_target_route(self.graph, 1, [])
        self.assertTrue(empty.found)
        self.assertEqual(empty.path, [1])
        only_start = multi_target_route(self.graph, 1, [1, 1])
        self.assertEqual(only_start.path, [1])
        duplicated = multi_target_route(self.graph, 1, [2, 2, 3])
        self.assertEqual(sorted(duplicated.order), [2, 3])

    def test_unreachable_target(self) -> None:
        graph = Graph()
        graph.add_vertex(Vertex(1, "A"))
        graph.add_vertex(Vertex(2, "B"))
        graph.add_vertex(Vertex(3, "C"))
        graph.add_edge(Edge(1, 1, 2, 10, walkable=True))
        result = multi_target_route(graph, 1, [2, 3])
        self.assertFalse(result.found)
        self.assertIn("不可达", result.reason)

    def test_method_scale_limit(self) -> None:
        """目标数超过枚举上限时给出明确提示，而不是触发 n! 爆炸。"""
        graph = Graph()
        for vid in range(1, 11):
            graph.add_vertex(Vertex(vid, f"V{vid}"))
        for vid in range(1, 10):
            graph.add_edge(Edge(vid * 2 - 1, vid, vid + 1, 10, walkable=True))
            graph.add_edge(Edge(vid * 2, vid + 1, vid, 10, walkable=True))
        result = multi_target_route(graph, 1, list(range(2, 11)), method="brute_force")
        self.assertFalse(result.found)
        self.assertIn("上限", result.reason)

    def test_load_graph_from_sqlite(self) -> None:
        """确认 A 模块初始化数据库后，load_graph 可直接读取同一套数据。"""
        import sqlite3

        schema = (Path(__file__).resolve().parent.parent / "database" / "schema.sql").read_text(
            encoding="utf-8"
        )
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "travel.db"
            connection = sqlite3.connect(db_path)
            connection.executescript(schema)
            connection.execute(
                "INSERT INTO places (id, name, category) VALUES (1, 'A', '景区'), (2, 'B', '景区')"
            )
            connection.execute(
                """INSERT INTO roads (id, start_point, end_point, distance, ideal_speed,
                                     congestion, walkable, bikeable, shuttle_available)
                   VALUES (1, 1, 2, 100, 1, 1, 1, 1, 0)"""
            )
            connection.commit()
            connection.close()
            graph = load_graph(db_path)
            self.assertEqual(len(graph.vertices), 2)
            self.assertEqual(len(graph.edges), 1)
            self.assertTrue(shortest_path(graph, 1, 2).found)

    def test_load_graph_from_vertices_table(self) -> None:
        """A 扩充 vertices 表（交叉口+建筑物）后，load_graph 能读取顶点与坐标。"""
        from tests.route_fixtures import build_intersection_building_db

        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "vertices.db"
            stats = build_intersection_building_db(
                db_path, num_places=3, intersections_per_place=4, buildings_per_place=20
            )
            graph = load_graph(db_path)
            self.assertEqual(len(graph.vertices), stats["vertices"])
            self.assertEqual(len(graph.edges), stats["edges"])
            self.assertEqual(graph.vertices[1].category, "intersection")
            self.assertEqual(graph.vertices[5].category, "building")
            self.assertNotEqual(graph.vertices[1].x, graph.vertices[25].x)
            self.assertEqual(
                sum(v.category == "intersection" for v in graph.vertices.values()),
                stats["intersections"],
            )
            self.assertTrue(shortest_path(graph, 1, 72).found)


if __name__ == "__main__":
    unittest.main()
