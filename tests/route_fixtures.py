"""C 模块压测用数据夹具（仅内存或临时 SQLite 库，不改动 A 的正式数据）。

提供两种规模样例：
1. build_synthetic_graph    —— 纯内存合成大图，用于算法性能压测；
2. build_intersection_building_db —— 生成符合 A/B/C 接口契约的「交叉口 + 建筑物」
   vertices 表临时数据库，用于验证 load_graph() 在两层顶点模型下的表现。
"""

from __future__ import annotations

import math
import random
import sqlite3
from pathlib import Path

from algorithms.graph import Edge, Graph, Vertex

DEFAULT_SEED = 20261226


def build_synthetic_graph(
    num_vertices: int = 220,
    extra_edges: int = 200,
    seed: int = DEFAULT_SEED,
) -> Graph:
    """构造强连通的合成有向图：双向环骨架 + 随机有向边。"""
    rng = random.Random(seed)
    graph = Graph()
    for vid in range(1, num_vertices + 1):
        graph.add_vertex(
            Vertex(
                vid,
                f"合成顶点{vid}",
                "synthetic",
                float((vid - 1) % 20 * 50),
                float((vid - 1) // 20 * 50),
            )
        )

    edge_id = 1
    for vid in range(1, num_vertices + 1):
        nxt = vid % num_vertices + 1
        distance = round(rng.uniform(80, 300), 1)
        graph.add_edge(
            Edge(
                edge_id, vid, nxt, distance, 1.0,
                round(rng.uniform(0.6, 1.0), 2), True, True, False,
            )
        )
        edge_id += 1
        graph.add_edge(
            Edge(
                edge_id, nxt, vid, distance, 1.0,
                round(rng.uniform(0.6, 1.0), 2), True, True, False,
            )
        )
        edge_id += 1

    for _ in range(extra_edges):
        start = rng.randint(1, num_vertices)
        end = rng.randint(1, num_vertices)
        if start == end:
            continue
        graph.add_edge(
            Edge(
                edge_id,
                start,
                end,
                round(rng.uniform(50, 600), 1),
                1.0,
                round(rng.uniform(0.5, 1.0), 2),
                True,
                rng.random() < 0.7,
                rng.random() < 0.25,
            )
        )
        edge_id += 1
    return graph


def build_intersection_building_db(
    db_path: Path | str,
    num_places: int = 200,
    intersections_per_place: int = 4,
    buildings_per_place: int = 20,
    seed: int = DEFAULT_SEED,
) -> dict[str, int]:
    """生成「景区/校园 → 交叉口 + 建筑物 → 道路」两层顶点模型的临时库。

    表结构与 database/schema.sql 的 places / roads 字段对齐，并新增 vertices 表：
      vertices(id, name, category, place_id, x, y)
    其中 category 取 'intersection' 或 'building'，roads 的起终点指向 vertices.id。
    """
    rng = random.Random(seed)
    path = Path(db_path)
    if path.exists():
        path.unlink()

    vertices_per_place = intersections_per_place + buildings_per_place
    place_rows: list[tuple] = []
    vertex_rows: list[tuple] = []
    edge_rows: list[tuple] = []
    edge_id = 1

    def add_road(start: int, end: int, distance: float, *, shuttle: bool = False) -> None:
        nonlocal edge_id
        edge_rows.append(
            (
                edge_id, start, end, round(distance, 1), 1.0,
                round(rng.uniform(0.55, 1.0), 2),
                1, 1 if shuttle or rng.random() < 0.75 else 0,
                1 if shuttle else 0,
            )
        )
        edge_id += 1

    for place in range(1, num_places + 1):
        place_rows.append((place, f"示范景区{place}", "scenic" if place % 2 else "campus"))
        center_x = ((place - 1) % 20) * 1000.0
        center_y = ((place - 1) // 20) * 1000.0
        base = (place - 1) * vertices_per_place + 1

        # 交叉口：围绕中心点的矩形四角
        intersections: list[int] = []
        for idx in range(intersections_per_place):
            vid = base + idx
            angle = 2 * math.pi * idx / intersections_per_place
            x = center_x + 200 * math.cos(angle)
            y = center_y + 200 * math.sin(angle)
            intersections.append(vid)
            vertex_rows.append((vid, f"{place}号地点-交叉口{idx + 1}", "intersection", place, x, y))

        # 建筑物：均匀挂在各交叉口周围
        for idx in range(buildings_per_place):
            vid = base + intersections_per_place + idx
            anchor_x, anchor_y = vertex_rows[intersections[idx % intersections_per_place] - 1][4:6]
            offset = 30 + 25 * (idx // intersections_per_place)
            x = anchor_x + offset * math.cos(2 * math.pi * idx / buildings_per_place)
            y = anchor_y + offset * math.sin(2 * math.pi * idx / buildings_per_place)
            vertex_rows.append((vid, f"{place}号地点-建筑物{idx + 1}", "building", place, x, y))

        # 交叉口之间的固定环形线路（双向，支持电瓶车）
        for idx in range(intersections_per_place):
            a = intersections[idx]
            b = intersections[(idx + 1) % intersections_per_place]
            va, vb = vertex_rows[a - base], vertex_rows[b - base]
            dist = math.hypot(va[4] - vb[4], va[5] - vb[5])
            add_road(a, b, dist, shuttle=True)
            add_road(b, a, dist, shuttle=True)

        # 建筑物与所属交叉口的双向通路
        for idx in range(buildings_per_place):
            a = intersections[idx % intersections_per_place]
            b = base + intersections_per_place + idx
            va, vb = vertex_rows[a - base], vertex_rows[b - base]
            dist = math.hypot(va[4] - vb[4], va[5] - vb[5])
            add_road(a, b, dist)
            add_road(b, a, dist)

        # 相邻地点通过交叉口相连，保证全局强连通
        if place < num_places:
            next_base = base + vertices_per_place
            a, b = intersections[0], next_base
            va = vertex_rows[a - 1]
            next_center_x = (place % 20) * 1000.0
            next_center_y = (place // 20) * 1000.0
            # 下一个地点的 0 号交叉口位于其中心东侧 200 处
            dist = math.hypot(va[4] - (next_center_x + 200), va[5] - next_center_y)
            add_road(a, b, dist)
            add_road(b, a, dist)

    connection = sqlite3.connect(path)
    try:
        connection.executescript(
            """
            CREATE TABLE places (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                category TEXT NOT NULL
            );
            CREATE TABLE vertices (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                place_id INTEGER NOT NULL REFERENCES places(id),
                x REAL,
                y REAL
            );
            CREATE TABLE roads (
                id INTEGER PRIMARY KEY,
                start_point INTEGER NOT NULL REFERENCES vertices(id),
                end_point INTEGER NOT NULL REFERENCES vertices(id),
                distance REAL NOT NULL,
                ideal_speed REAL NOT NULL,
                congestion REAL NOT NULL,
                walkable INTEGER NOT NULL,
                bikeable INTEGER NOT NULL,
                shuttle_available INTEGER NOT NULL
            );
            """
        )
        connection.executemany("INSERT INTO places VALUES (?, ?, ?)", place_rows)
        connection.executemany("INSERT INTO vertices VALUES (?, ?, ?, ?, ?, ?)", vertex_rows)
        connection.executemany("INSERT INTO roads VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", edge_rows)
        connection.commit()
    finally:
        connection.close()

    return {
        "places": len(place_rows),
        "vertices": len(vertex_rows),
        "intersections": num_places * intersections_per_place,
        "buildings": num_places * buildings_per_place,
        "edges": len(edge_rows),
    }
