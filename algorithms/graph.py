"""道路有向图的抽象与加载接口。

设计约定（与 A 模块对接）：
1. 顶点代表「交叉口或建筑物」，边代表「单行道路」，因此默认按有向图处理。
2. load_graph() 统一向上层提供 Graph 对象，C 模块的算法只依赖本接口，
   不直接依赖 A 模块的具体表结构或数据量。
3. 加载优先级：SQLite 的 vertices / osm_graph_nodes / places 表 → CSV 事实数据；
   CSV 道路优先级：roads_full.csv（两层顶点+接入边）> roads_osm_segments.csv > roads_final.csv > roads.csv。
   若 vertices.csv 含 category 列，则作为完整两层顶点表加载，否则仅作为坐标覆盖。
   坐标来源：vertices 表 x/y → vertices.csv → osm_graph_nodes 表 → map.osm 节点经纬度 → 占位坐标。
4. 兼容 A 的真实 OSM 数据（data/map.osm、roads_final.csv、roads_osm_segments.csv、
   osm_graph_nodes / osm_graph_edges 表）与 C 的补齐数据（data_supplement/）；源数据中
   「未提供」的业务属性按 highway 类型采用统一默认推断值，并在文档中注明为教学默认参数，
   不伪造实测值。
"""

from __future__ import annotations

import csv
import math
import sqlite3
import xml.etree.ElementTree as ET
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

# 与 docs/road_edge_completion_plan.md 保持一致：
# (walkable, bikeable, shuttle_available, ideal_speed)
ROAD_TYPE_DEFAULTS = {
    "footway": (1, 0, 0, 1.0),
    "path": (1, 0, 0, 1.0),
    "steps": (1, 0, 0, 1.0),
    "elevator": (1, 0, 0, 1.0),
    "residential": (1, 1, 0, 1.4),
    "unclassified": (1, 1, 0, 1.4),
    "service": (1, 1, 0, 1.4),
    "tertiary": (1, 1, 1, 1.4),
    "tertiary_link": (1, 1, 1, 1.4),
    "secondary": (1, 1, 1, 1.4),
    "primary": (1, 1, 1, 1.4),
}
DEFAULT_ROAD_ATTRS = (1, 1, 0, 1.4)
DEFAULT_CONGESTION = 0.8
MISSING_MARKERS = {"", "未提供", "none", "null", "-"}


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
    road_type: str = ""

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


def _is_missing(value) -> bool:
    return value is None or str(value).strip().lower() in MISSING_MARKERS


def _number(value, default: float) -> float:
    """把「未提供」或空值回退为默认数值。"""
    if _is_missing(value):
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _flag(value, default: int) -> int:
    """把「未提供」或空值回退为默认 0/1 标记。"""
    if _is_missing(value):
        return default
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _load_coordinate_overrides(directory: Path) -> dict[int, tuple[float, float]]:
    """读取可选的 data/vertices.csv（id,x,y），用于替换占位坐标。"""
    overrides: dict[int, tuple[float, float]] = {}
    for row in _read_csv_dict(directory / "vertices.csv"):
        if {"id", "x", "y"}.issubset(row):
            overrides[int(row["id"])] = (float(row["x"]), float(row["y"]))
    return overrides


def _vertex_table_csv(directory: Path) -> list[tuple] | None:
    """读取完整两层顶点表（含 category 列），返回 _build_graph 所需的顶点行。"""
    rows = _read_csv_dict(directory / "vertices.csv")
    if not rows or "category" not in rows[0]:
        return None
    result: list[tuple] = []
    for row in rows:
        place_id = row.get("place_id", "")
        has_xy = {"x", "y"}.issubset(row) and row["x"] not in ("", None) and row["y"] not in ("", None)
        if has_xy:
            result.append((
                int(row["id"]), row.get("name", ""), row["category"],
                int(place_id) if place_id not in ("", None) else None,
                float(row["x"]), float(row["y"]),
            ))
        else:
            result.append((
                int(row["id"]), row.get("name", ""), row["category"],
                int(place_id) if place_id not in ("", None) else None,
            ))
    return result


def _load_osm_coordinates(osm_path: Path) -> dict[int, tuple[float, float]]:
    """解析 data/map.osm 的 node 经纬度；以经度作 x、纬度作 y 供拓扑展示。"""
    if not osm_path.exists():
        return {}
    coords: dict[int, tuple[float, float]] = {}
    for _, elem in ET.iterparse(osm_path, events=("end",)):
        if elem.tag == "node":
            node_id, lat, lon = elem.attrib.get("id"), elem.attrib.get("lat"), elem.attrib.get("lon")
            if node_id and lat and lon:
                coords[int(node_id)] = (float(lon), float(lat))
            elem.clear()
    return coords


def _edge_row_from_csv(row: dict[str, str]) -> tuple[tuple, str]:
    """读取 A 的 OSM 道路 CSV，缺失的业务属性留空由 _build_graph 按 road_type 推断。"""
    road_type = row.get("road_type", "") or ""
    edge_row = (
        int(row["id"]),
        int(row["start_point"]),
        int(row["end_point"]),
        float(row["distance"]),
        row.get("ideal_speed", ""),
        row.get("congestion", ""),
        row.get("walkable", ""),
        row.get("bikeable", ""),
        row.get("shuttle_available", ""),
    )
    return edge_row, road_type


def _osm_vertex_rows(edge_rows: list[tuple]) -> list[tuple]:
    """OSM 道路端点作为图顶点，真实坐标由 map.osm / osm_graph_nodes 提供。"""
    endpoint_ids = sorted({int(row[1]) for row in edge_rows} | {int(row[2]) for row in edge_rows})
    return [(vid, f"OSM节点{vid}", "intersection", None) for vid in endpoint_ids]


def _build_graph(
    vertex_rows: list[tuple],
    edge_rows: list[tuple],
    coordinate_overrides: dict[int, tuple[float, float]] | None = None,
    edge_road_types: list[str] | None = None,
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

    for index, row in enumerate(edge_rows):
        start, end = int(row[1]), int(row[2])
        if start == end:
            continue  # 跳过自环，避免污染最短路与地图展示
        road_type = edge_road_types[index] if edge_road_types and index < len(edge_road_types) else ""
        walk, bike, shuttle, speed = ROAD_TYPE_DEFAULTS.get(road_type, DEFAULT_ROAD_ATTRS)
        graph.add_edge(
            Edge(
                id=int(row[0]),
                start=start,
                end=end,
                distance=float(row[3]),
                ideal_speed=_number(row[4], speed),
                congestion=_number(row[5], DEFAULT_CONGESTION),
                walkable=bool(_flag(row[6], walk)),
                bikeable=bool(_flag(row[7], bike)),
                shuttle_available=bool(_flag(row[8], shuttle)),
                road_type=road_type,
            )
        )
    return graph


def load_graph(
    db_path: Path | str | None = None,
    data_dir: Path | str | None = None,
    osm_path: Path | str | None = None,
) -> Graph:
    """加载道路有向图，供 C 模块所有算法与页面统一调用。

    数据源优先级：
    - SQLite：osm_graph_edges（A 的 OSM 道路图） > roads；顶点优先 vertices 表，
      其次由 OSM 边端点生成；坐标来自 vertices 表 / map.osm / vertices.csv。
    - CSV：roads_full.csv > roads_osm_segments.csv > roads_final.csv > roads.csv；
      若 vertices.csv 含 category 列则作为完整两层顶点表，否则仅覆盖坐标；
      OSM 道路文件配合 map.osm 节点坐标，旧 roads.csv 配合 places.csv。
    """
    directory = Path(data_dir) if data_dir is not None else DATA_DIR
    osm_file = Path(osm_path) if osm_path is not None else (directory / "map.osm")
    overrides = _load_coordinate_overrides(directory)
    osm_coords = _load_osm_coordinates(osm_file)
    path = Path(db_path) if db_path is not None else DEFAULT_DB_PATH

    if path.exists():
        connection = sqlite3.connect(path)
        try:
            tables = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            vertex_rows: list[tuple] = []
            edge_rows: list[tuple] = []
            road_types: list[str] = []

            if "osm_graph_nodes" in tables:
                for node_id, lat, lon in connection.execute(
                    "SELECT node_id, latitude, longitude FROM osm_graph_nodes"
                ):
                    osm_coords[int(node_id)] = (float(lon), float(lat))

            if "osm_graph_edges" in tables:
                for edge_id, start_node, end_node, distance, road_type in connection.execute(
                    """SELECT edge_id, start_node, end_node, distance, road_type
                       FROM osm_graph_edges"""
                ):
                    walk, bike, shuttle, speed = ROAD_TYPE_DEFAULTS.get(
                        road_type or "", DEFAULT_ROAD_ATTRS
                    )
                    edge_rows.append(
                        (
                            edge_id, int(start_node), int(end_node), float(distance),
                            speed, DEFAULT_CONGESTION, walk, bike, shuttle,
                        )
                    )
                    road_types.append(road_type or "")
                if "vertices" in tables:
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
                    vertex_rows = _osm_vertex_rows(edge_rows)
            elif "roads" in tables:
                if "vertices" in tables:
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
                elif "places" in tables:
                    vertex_rows = connection.execute(
                        "SELECT id, name, category, NULL FROM places"
                    ).fetchall()
                edge_rows = connection.execute(
                    """SELECT id, start_point, end_point, distance, ideal_speed,
                              congestion, walkable, bikeable, shuttle_available
                       FROM roads"""
                ).fetchall()

            # 补齐边端点中尚未出现在顶点表里的节点
            known = {int(row[0]) for row in vertex_rows}
            for row in edge_rows:
                for vid in (int(row[1]), int(row[2])):
                    if vid not in known:
                        vertex_rows.append((vid, f"OSM节点{vid}", "intersection", None))
                        known.add(vid)

            return _build_graph(vertex_rows, edge_rows, {**osm_coords, **overrides}, road_types)
        finally:
            connection.close()

    osm_road_file = next(
        (
            directory / filename
            for filename in ("roads_full.csv", "roads_osm_segments.csv", "roads_final.csv")
            if (directory / filename).exists()
        ),
        None,
    )
    if osm_road_file is not None:
        parsed = [_edge_row_from_csv(row) for row in _read_csv_dict(osm_road_file)]
        edge_rows = [item[0] for item in parsed]
        road_types = [item[1] for item in parsed]
        vertex_rows = _vertex_table_csv(directory) or _osm_vertex_rows(edge_rows)
        return _build_graph(
            vertex_rows,
            edge_rows,
            {**osm_coords, **overrides},
            road_types,
        )

    vertex_rows = [
        (int(row["id"]), row["name"], row["category"])
        for row in _read_csv_dict(directory / "places.csv")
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
        for row in _read_csv_dict(directory / "roads.csv")
    ]
    return _build_graph(vertex_rows, edge_rows, {**osm_coords, **overrides})
