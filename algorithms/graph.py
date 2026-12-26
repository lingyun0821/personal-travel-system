"""道路有向图的抽象与加载接口。

设计约定（与 A 模块对接）：
1. 顶点代表「交叉口或建筑物」，边代表「单行道路」，因此默认按有向图处理。
2. load_graph() 统一向上层提供 Graph 对象，C 模块的算法只依赖本接口，
   不直接依赖 A 模块的具体表结构或数据量。
3. 加载优先级：SQLite 的 vertices 表（若 A 已扩充）→ places 表 → CSV 测试数据。
   若存在 data/vertices.csv，可用其中的 x/y 坐标覆盖顶点坐标，供地图展示使用。
"""

from __future__ import annotations

import csv
import math
import sqlite3
from dataclasses import dataclass
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = PROJECT_DIR / "database" / "travel.db"
DATA_DIR = PROJECT_DIR / "data"

# 交通工具枚举：与 roads 表的 walkable / bikeable / shuttle_available 对应
MODE_WALK = "walk"
MODE_BIKE = "bike"
MODE_SHUTTLE = "shuttle"
ALL_MODES = (MODE_WALK, MODE_BIKE, MODE_SHUTTLE)

MODE_COLUMN = {
    MODE_WALK: "walkable",
    MODE_BIKE: "bikeable",
    MODE_SHUTTLE: "shuttle_available",
}


@dataclass(frozen=True)
class Vertex:
    """图顶点：交叉口或建筑物。"""

    id: int
    name: str
    category: str = ""
    x: float = 0.0
    y: float = 0.0
    place_id: int | None = None


@dataclass(frozen=True)
class Edge:
    """有向道路边，字段与 database/schema.sql 的 roads 表保持一致。"""

    id: int
    start: int
    end: int
    distance: float
    ideal_speed: float = 1.0
    congestion: float = 1.0
    walkable: bool = True
    bikeable: bool = False
    shuttle_available: bool = False

    def supports(self, mode: str) -> bool:
        """判断该道路是否允许指定交通工具通行。"""
        return bool(getattr(self, MODE_COLUMN[mode], False))

    def travel_time(self, speed_factor: float = 1.0, congestion: float | None = None) -> float:
        """计算通过该边所需时间：距离 / (拥挤度 * 理想速度 * 交通工具速度系数)。"""
        actual_congestion = self.congestion if congestion is None else congestion
        speed = self.ideal_speed * speed_factor * actual_congestion
        if speed <= 0:
            raise ValueError(f"道路 {self.id} 的有效速度必须大于 0")
        return self.distance / speed


class Graph:
    """有向图：顶点字典 + 边列表，并提供邻接表查询。"""

    def __init__(self) -> None:
        self.vertices: dict[int, Vertex] = {}
        self.edges: list[Edge] = []
        self._adjacency: dict[int, list[Edge]] = {}

    def add_vertex(self, vertex: Vertex) -> None:
        self.vertices[vertex.id] = vertex
        self._adjacency.setdefault(vertex.id, [])

    def add_edge(self, edge: Edge) -> None:
        if edge.start not in self.vertices or edge.end not in self.vertices:
            raise ValueError(f"道路 {edge.id} 引用了不存在的顶点：{edge.start} -> {edge.end}")
        if edge.distance <= 0:
            raise ValueError(f"道路 {edge.id} 的距离必须大于 0")
        if edge.ideal_speed <= 0 or not 0 < edge.congestion <= 1:
            raise ValueError(f"道路 {edge.id} 的理想速度或拥挤度不合法")
        self.edges.append(edge)
        self._adjacency.setdefault(edge.start, []).append(edge)

    def neighbors(self, vertex_id: int, mode: str | None = None) -> list[Edge]:
        """返回某顶点的出边；给定 mode 时只返回允许该交通工具通行的边。"""
        edges = self._adjacency.get(vertex_id, [])
        if mode is None:
            return edges
        return [edge for edge in edges if edge.supports(mode)]

    def __len__(self) -> int:
        return len(self.vertices)


def _fallback_coordinates(vertex_ids: list[int]) -> dict[int, tuple[float, float]]:
    """当 A 模块尚未提供坐标时，生成稳定的环形布局占位坐标（仅用于拓扑示意）。"""
    coords: dict[int, tuple[float, float]] = {}
    total = len(vertex_ids)
    for index, vertex_id in enumerate(vertex_ids):
        angle = 2 * math.pi * index / max(total, 1)
        coords[vertex_id] = (100 * math.cos(angle), 100 * math.sin(angle))
    return coords


def _read_csv_dict(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def _load_coordinate_overrides() -> dict[int, tuple[float, float]]:
    """读取可选的 data/vertices.csv（id,x,y），用于替换占位坐标。"""
    overrides: dict[int, tuple[float, float]] = {}
    for row in _read_csv_dict(DATA_DIR / "vertices.csv"):
        if {"id", "x", "y"}.issubset(row):
            overrides[int(row["id"])] = (float(row["x"]), float(row["y"]))
    return overrides


def _build_graph(
    vertex_rows: list[tuple],
    edge_rows: list[tuple],
    coordinate_overrides: dict[int, tuple[float, float]] | None = None,
) -> Graph:
    """由统一的顶点/边记录构造 Graph。"""
    graph = Graph()
    coords = _fallback_coordinates([int(row[0]) for row in vertex_rows])
    for row in vertex_rows:
        if len(row) > 5 and row[4] not in (None, "") and row[5] not in (None, ""):
            coords[int(row[0])] = (float(row[4]), float(row[5]))
    if coordinate_overrides:
        coords.update(coordinate_overrides)

    for row in vertex_rows:
        vertex_id = int(row[0])
        name = row[1]
        category = row[2] if len(row) > 2 else ""
        place_id = int(row[3]) if len(row) > 3 and row[3] not in (None, "") else None
        x, y = coords.get(vertex_id, (0.0, 0.0))
        graph.add_vertex(Vertex(vertex_id, name, category, x, y, place_id))

    for row in edge_rows:
        graph.add_edge(
            Edge(
                id=int(row[0]),
                start=int(row[1]),
                end=int(row[2]),
                distance=float(row[3]),
                ideal_speed=float(row[4]),
                congestion=float(row[5]),
                walkable=bool(int(row[6])),
                bikeable=bool(int(row[7])),
                shuttle_available=bool(int(row[8])),
            )
        )
    return graph


def load_graph(db_path: Path | str | None = None) -> Graph:
    """加载道路有向图，供 C 模块所有算法与页面统一调用。

    兼容两种数据来源：
    - SQLite（优先）：若存在 vertices 表则读取真实顶点，否则暂时用 places 表；
    - CSV（数据库尚未初始化时）：读取 data/places.csv 和 data/roads.csv。
    """
    overrides = _load_coordinate_overrides()
    path = Path(db_path) if db_path is not None else DEFAULT_DB_PATH

    if path.exists():
        connection = sqlite3.connect(path)
        try:
            has_vertices = connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='vertices'"
            ).fetchone()
            if has_vertices:
                columns = {
                    row[1] for row in connection.execute("PRAGMA table_info(vertices)")
                }
                if {"x", "y"}.issubset(columns):
                    vertex_rows = connection.execute(
                        "SELECT id, name, category, place_id, x, y FROM vertices"
                    ).fetchall()
                else:
                    vertex_rows = connection.execute(
                        "SELECT id, name, category, place_id FROM vertices"
                    ).fetchall()
            else:
                vertex_rows = connection.execute(
                    "SELECT id, name, category, NULL FROM places"
                ).fetchall()
            edge_rows = connection.execute(
                """SELECT id, start_point, end_point, distance, ideal_speed,
                          congestion, walkable, bikeable, shuttle_available
                   FROM roads"""
            ).fetchall()
            return _build_graph(vertex_rows, edge_rows, overrides)
        finally:
            connection.close()

    vertex_rows = [
        (int(row["id"]), row["name"], row["category"])
        for row in _read_csv_dict(DATA_DIR / "places.csv")
    ]
    edge_rows = [
        (
            int(row["id"]),
            int(row["start_point"]),
            int(row["end_point"]),
            float(row["distance"]),
            float(row["ideal_speed"]),
            float(row["congestion"]),
            int(row["walkable"]),
            int(row["bikeable"]),
            int(row["shuttle_available"]),
        )
        for row in _read_csv_dict(DATA_DIR / "roads.csv")
    ]
    return _build_graph(vertex_rows, edge_rows, overrides)
