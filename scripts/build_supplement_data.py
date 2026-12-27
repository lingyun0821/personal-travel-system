"""数据补齐工具：在不动 A 的 data/ 正式文件的前提下，产出达标规模的补充数据。

数据来源严格分层，绝不把模拟数据伪装成真实数据：
- real（真实）     ：从 feature-data 的 data/map.osm 全量提取的 OSM 设施、建筑与道路段，
                    保留 ODbL 署名「© OpenStreetMap contributors」。
- simulated（模拟）：为达到课程设计数量指标，按「真实案例 + 内部模板化生成」原则产生的
                    教学模拟数据，source 字段统一写「教学模拟生成（非实测）」，
                    对应 PPT 第 9 页允许的「内部结构可一致」。

输出目录：data_supplement/（独立于 A 的 data/，供 A 审核后合并）
运行方式：PYTHONPATH=. python -m scripts.build_supplement_data
"""

from __future__ import annotations

import csv
import math
import random
import subprocess
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
OUT_DIR = PROJECT / "data_supplement"
SEED = 20261227

REAL_SOURCE = "© OpenStreetMap contributors"
SIM_SOURCE = "教学模拟生成（非实测）"

# 与 docs/road_edge_completion_plan.md / algorithms/graph.py 保持一致
ROAD_RULES = {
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

CATEGORY_CN = {
    "drinking_water": "直饮水点",
    "library": "图书馆",
    "parking": "停车场",
    "post_office": "邮局",
    "atm": "自助银行",
    "restaurant": "食堂/餐厅",
    "university": "高校",
    "hospital": "医院",
    "kindergarten": "幼儿园",
    "supermarket": "超市",
    "toilets": "公共卫生间",
    "pharmacy": "药店",
    "cafe": "咖啡厅",
    "bicycle_parking": "自行车停放点",
    "bus_stop": "公交站",
    "sports_centre": "体育场馆",
}

# 模拟设施类别池：覆盖真实 OSM 中已有的 10 种，并补充 5 种常见校园/景区设施
SIM_FACILITY_CATEGORIES = [
    "restaurant", "supermarket", "toilets", "drinking_water", "library",
    "parking", "cafe", "pharmacy", "bicycle_parking", "bus_stop",
    "atm", "post_office", "sports_centre", "hospital",
]

# 64 条地点「坐标未提供」时的省级近似中心（仅用于教学模拟占位，非真实建筑坐标）
PROVINCE_CENTER = {
    "北京市": (39.9042, 116.4074), "天津市": (39.0842, 117.2009),
    "河北省": (38.0428, 114.5149), "山西省": (37.8706, 112.5489),
    "内蒙古自治区": (40.8426, 111.7492), "辽宁省": (41.8057, 123.4315),
    "吉林省": (43.8171, 125.3235), "黑龙江省": (45.8038, 126.5349),
    "上海市": (31.2304, 121.4737), "江苏省": (32.0603, 118.7969),
    "浙江省": (30.2741, 120.1551), "安徽省": (31.8206, 117.2272),
    "福建省": (26.0745, 119.2965), "江西省": (28.6829, 115.8582),
    "山东省": (36.6512, 117.1201), "河南省": (34.7466, 113.6254),
    "湖北省": (30.5928, 114.3055), "湖南省": (28.2282, 112.9388),
    "广东省": (23.1291, 113.2644), "广西壮族自治区": (22.8170, 108.3665),
    "海南省": (20.0440, 110.1999), "重庆市": (29.5630, 106.5516),
    "四川省": (30.5728, 104.0668), "贵州省": (26.6470, 106.6302),
    "云南省": (25.0389, 102.7183), "西藏自治区": (29.6525, 91.1721),
    "陕西省": (34.3416, 108.9398), "甘肃省": (36.0611, 103.8343),
    "青海省": (36.6171, 101.7782), "宁夏回族自治区": (38.4872, 106.2309),
    "新疆维吾尔自治区": (43.8256, 87.6168),
}


def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """两点球面距离（米）。"""
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _read_branch_file(rel_path: str) -> bytes:
    """优先读本地 data/，否则从 feature-data 分支取（不改动 A 的文件）。"""
    local = PROJECT / rel_path
    if local.exists():
        return local.read_bytes()
    try:
        return subprocess.check_output(
            ["git", "show", f"feature-data:{rel_path}"], cwd=PROJECT
        )
    except subprocess.CalledProcessError as exc:
        raise FileNotFoundError(
            f"找不到 {rel_path}：请先合并 feature-data 分支或保证本地存在该文件"
        ) from exc


def _write_csv(filename: str, header: list[str], rows: list[list]) -> None:
    path = OUT_DIR / filename
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(header)
        writer.writerows(rows)
    print(f"  -> {filename}: {len(rows)} 行")


def largest_scc(edge_rows: list[list]) -> set[str]:
    """求真实路网有向图的最大强连通分量（Tarjan 算法），用于选取双向可达的接入锚点。"""
    graph: dict[str, list[str]] = defaultdict(list)
    for row in edge_rows:
        graph[str(row[1])].append(str(row[2]))

    index_counter = [0]
    stack: list[str] = []
    on_stack: set[str] = set()
    index: dict[str, int] = {}
    lowlink: dict[str, int] = {}
    components: list[set[str]] = []

    def strongconnect(v: str) -> None:
        index[v] = lowlink[v] = index_counter[0]
        index_counter[0] += 1
        stack.append(v)
        on_stack.add(v)
        for w in graph.get(v, []):
            if w not in index:
                strongconnect(w)
                lowlink[v] = min(lowlink[v], lowlink[w])
            elif w in on_stack:
                lowlink[v] = min(lowlink[v], index[w])
        if lowlink[v] == index[v]:
            component: set[str] = set()
            while True:
                w = stack.pop()
                on_stack.remove(w)
                component.add(w)
                if w == v:
                    break
            components.append(component)

    for node in list(graph):
        if node not in index:
            strongconnect(node)
    return max(components, key=len) if components else set()


def _element_center(elem: ET.Element, node_coords: dict[str, tuple[float, float]]):
    """获取 OSM node/way 的 (lat, lon)：node 取自身，way 取节点均值。"""
    if elem.tag == "node":
        lat, lon = elem.attrib.get("lat"), elem.attrib.get("lon")
        if lat and lon:
            return float(lat), float(lon)
        return None
    if elem.tag == "way":
        pts = [node_coords[nd.attrib["ref"]] for nd in elem.findall("nd")
               if nd.attrib["ref"] in node_coords]
        if pts:
            return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    return None


def build() -> dict[str, int]:
    OUT_DIR.mkdir(exist_ok=True)
    rng = random.Random(SEED)

    root = ET.fromstring(_read_branch_file("data/map.osm"))
    node_coords = {
        n.attrib["id"]: (float(n.attrib["lat"]), float(n.attrib["lon"]))
        for n in root.findall("node")
        if "lat" in n.attrib and "lon" in n.attrib
    }
    elements = [e for e in root if e.tag in ("node", "way")]

    # 1. 真实 OSM 设施：amenity / shop 全量提取（含 A 之前跳过的未命名点）
    real_facilities: list[dict] = []
    unnamed_index = 0
    for elem in elements:
        amenity = elem.find("tag[@k='amenity']")
        shop = elem.find("tag[@k='shop']")
        tag = amenity if amenity is not None else shop
        if tag is None:
            continue
        category = tag.attrib["v"]
        center = _element_center(elem, node_coords)
        if center is None:
            continue
        name_el = elem.find("tag[@k='name']")
        if name_el is not None and name_el.attrib.get("v", "").strip():
            name = name_el.attrib["v"].strip()
            desc = "OSM 原始命名设施"
        else:
            unnamed_index += 1
            name = f"{CATEGORY_CN.get(category, category)}#{unnamed_index}"
            desc = "OSM 原始未命名设施，按类别编号"
        real_facilities.append({
            "name": name, "category": category, "lat": center[0], "lon": center[1],
            "description": desc, "source": REAL_SOURCE,
        })

    # 2. 真实 OSM 建筑：building 标签全量提取
    real_buildings: list[dict] = []
    for elem in elements:
        building = elem.find("tag[@k='building']")
        if building is None:
            continue
        center = _element_center(elem, node_coords)
        if center is None:
            continue
        name_el = elem.find("tag[@k='name']")
        name = (name_el.attrib["v"].strip() if name_el is not None
                and name_el.attrib.get("v", "").strip()
                else f"OSM建筑#{len(real_buildings) + 1}")
        real_buildings.append({
            "name": name, "category": building.attrib["v"],
            "lat": center[0], "lon": center[1],
        })

    # 3. 真实 OSM 道路：按相邻节点拆段并双向展开（oneway=yes 保留单向）
    real_roads: list[list] = []
    edge_id = 1
    road_nodes: set[str] = set()
    for way in root.findall("way"):
        highway = way.find("tag[@k='highway']")
        if highway is None or highway.attrib["v"] not in ROAD_RULES:
            continue
        road_type = highway.attrib["v"]
        name_el = way.find("tag[@k='name']")
        road_name = name_el.attrib["v"] if name_el is not None else "未提供"
        oneway = way.find("tag[@k='oneway']")
        walk, bike, shuttle, speed = ROAD_RULES[road_type]
        refs = [nd.attrib["ref"] for nd in way.findall("nd")
                if nd.attrib["ref"] in node_coords]
        for a, b in zip(refs, refs[1:]):
            if a == b:
                continue
            lat1, lon1 = node_coords[a]
            lat2, lon2 = node_coords[b]
            distance = round(haversine(lat1, lon1, lat2, lon2), 2)
            if distance <= 0:
                continue
            pairs = [(a, b)] if (oneway is not None and oneway.attrib["v"] == "yes") else [(a, b), (b, a)]
            for start, end in pairs:
                real_roads.append([
                    edge_id, start, end, distance, speed, 0.8,
                    walk, bike, shuttle, road_type, road_name, REAL_SOURCE,
                ])
                road_nodes.add(start)
                road_nodes.add(end)
                edge_id += 1

    # 4. 地点主表：200 个景区/校园，判断真实坐标是否可用
    import io
    places = list(csv.DictReader(io.StringIO(
        _read_branch_file("data/all_places_final.csv").decode("utf-8-sig")
    )))
    place_coords: dict[int, tuple[float, float]] = {}
    for place in places:
        lat, lon = place["latitude"], place["longitude"]
        if lat not in ("", "未提供") and lon not in ("", "未提供"):
            place_coords[int(place["id"])] = (float(lat), float(lon))

    # 5. 设施补齐到 60 条（≥50）且 ≥10 种：真实 19 条 + 模拟 41 条
    #    模拟设施落在北邮沙河校区真实路网节点附近（≤30m），便于「按路径距离排序」
    real_node_ids = sorted(road_nodes)
    # 真实 OSM 路网含单向边与孤立支路，非全图强连通；接入锚点优先取最大强连通分量，
    # 保证接入的建筑/设施之间双向可达（其余不可达由算法如实返回，不伪造连通）
    scc_nodes = sorted(largest_scc(real_roads) & road_nodes) or real_node_ids
    facilities_rows: list[list] = []
    for idx, item in enumerate(real_facilities, start=1):
        facilities_rows.append([
            idx, item["name"], item["category"],
            f"{item['lat']:.7f},{item['lon']:.7f}", item["description"],
            f"{item['lat']:.7f}", f"{item['lon']:.7f}", item["source"],
        ])
    sim_count = max(0, 60 - len(real_facilities))
    for i in range(sim_count):
        anchor = node_coords[rng.choice(scc_nodes)]
        lat = anchor[0] + rng.uniform(-0.00025, 0.00025)
        lon = anchor[1] + rng.uniform(-0.00030, 0.00030)
        cat = SIM_FACILITY_CATEGORIES[i % len(SIM_FACILITY_CATEGORIES)]
        name = f"{CATEGORY_CN[cat]}（教学模拟{i + 1:02d}）"
        facilities_rows.append([
            len(facilities_rows) + 1, name, cat,
            f"{lat:.7f},{lon:.7f}", "教学模拟补齐设施，坐标基于真实道路节点附近生成，非实地测量",
            f"{lat:.7f}", f"{lon:.7f}", SIM_SOURCE,
        ])

    # 6. 顶点表（vertices.csv）：真实 OSM 交叉口 + 每个地点的内部中心路口与建筑物
    #    真实 OSM node_id 保持原值；模拟顶点从 9000000000 起编号，避免与 OSM id 冲突
    vertices_rows: list[list] = []
    for nid in real_node_ids:
        lat, lon = node_coords[nid]
        vertices_rows.append([
            nid, f"OSM路口{nid}", "intersection", "", f"{lon:.7f}", f"{lat:.7f}", REAL_SOURCE,
        ])

    next_vid = 9000000000
    buildings_rows: list[list] = []
    access_edges: list[list] = []
    access_edge_id = 1000000

    def add_access_edge(a: int, b: int, lat_a: float, lon_a: float, lat_b: float, lon_b: float,
                        name: str) -> None:
        nonlocal access_edge_id
        dist = round(haversine(lat_a, lon_a, lat_b, lon_b), 2)
        if dist <= 0:
            dist = 1.0
        for u, v in ((a, b), (b, a)):
            access_edges.append([
                access_edge_id, u, v, dist, 1.0, 0.8, 1, 0, 0,
                "footway", name, SIM_SOURCE,
            ])
            access_edge_id += 1

    # 真实 OSM 建筑单列为 place_id=0（北邮沙河校区重点案例，不在 200 条公开名录内），
    # 接入最近的真实 OSM 路口，确保真实数据全部用足且不被模拟数据覆盖
    for item in real_buildings:
        vid = next_vid
        next_vid += 1
        vertices_rows.append([
            vid, item["name"], "building", 0,
            f"{item['lon']:.7f}", f"{item['lat']:.7f}", REAL_SOURCE,
        ])
        buildings_rows.append([
            len(buildings_rows) + 1, item["name"], item["category"], 0,
            f"{item['lat']:.7f}", f"{item['lon']:.7f}",
            f"{REAL_SOURCE}；北邮沙河校区重点案例（place_id=0）",
        ])
        nearest = min(scc_nodes, key=lambda nid: (
            (node_coords[nid][0] - item["lat"]) ** 2
            + (node_coords[nid][1] - item["lon"]) ** 2
        ))
        add_access_edge(nearest, vid, node_coords[nearest][0], node_coords[nearest][1],
                        item["lat"], item["lon"], "真实建筑出入口步行连接")

    for place in places:
        pid = int(place["id"])
        center = place_coords.get(pid)
        coord_note = "地点坐标来自公开名录"
        if center is None:
            center = PROVINCE_CENTER.get(place["province"], (39.9042, 116.4074))
            coord_note = "地点原坐标未提供，按省级中心占位"
        center_lat, center_lon = center

        # 每个地点 1 个内部中心路口（模拟），作为该地点内部步行网络的枢纽
        hub_id = next_vid
        next_vid += 1
        vertices_rows.append([
            hub_id, f"{place['name']}-内部路口", "intersection", pid,
            f"{center_lon:.7f}", f"{center_lat:.7f}", SIM_SOURCE,
        ])

        # 每个地点 20 个内部模板化建筑（PPT 第 9 页允许「内部可一致」）
        for seq in range(1, 21):
            # 在中心点周围约 60 米范围内确定性分布
            lat = center_lat + rng.uniform(-0.00055, 0.00055)
            lon = center_lon + rng.uniform(-0.00065, 0.00065)
            bname = f"{place['name']}-建筑{seq:02d}"
            vid = next_vid
            next_vid += 1
            vertices_rows.append([
                vid, bname, "building", pid,
                f"{lon:.7f}", f"{lat:.7f}", SIM_SOURCE,
            ])
            buildings_rows.append([
                len(buildings_rows) + 1, bname, "教学模拟建筑", pid,
                f"{lat:.7f}", f"{lon:.7f}", f"{SIM_SOURCE}；{coord_note}",
            ])
            add_access_edge(hub_id, vid, center_lat, center_lon,
                            lat, lon, "内部模板步行通道")

    # 7. 设施也作为顶点接入最近的北邮沙河真实路网节点，支持「按路径距离排序」
    facilities_header = ["id", "name", "category", "location", "description",
                         "latitude", "longitude", "source"]
    for row in facilities_rows:
        lat, lon = float(row[5]), float(row[6])
        nearest = min(scc_nodes, key=lambda nid: (
            (node_coords[nid][0] - lat) ** 2 + (node_coords[nid][1] - lon) ** 2
        ))
        nlat, nlon = node_coords[nearest]
        vid = next_vid
        next_vid += 1
        vertices_rows.append([
            vid, row[1], "facility", "", f"{lon:.7f}", f"{lat:.7f}", row[7],
        ])
        add_access_edge(nearest, vid, nlat, nlon, lat, lon, "设施出入口步行连接")

    # 写出全部 CSV（与 A 现有表头保持一致）
    print("写入补齐数据：")
    _write_csv("facilities.csv", facilities_header, facilities_rows)
    _write_csv("buildings.csv", ["id", "name", "category", "place_id",
                                 "latitude", "longitude", "source"], buildings_rows)
    _write_csv("vertices.csv", ["id", "name", "category", "place_id",
                                "x", "y", "source"], vertices_rows)
    _write_csv("roads_full.csv", ["id", "start_point", "end_point", "distance", "ideal_speed",
                             "congestion", "walkable", "bikeable", "shuttle_available",
                             "road_type", "name", "source"], real_roads + access_edges)

    category_count = len({r[2] for r in facilities_rows})
    stats = {
        "places": len(places),
        "real_facilities": len(real_facilities),
        "total_facilities": len(facilities_rows),
        "facility_categories": category_count,
        "real_buildings": len(real_buildings),
        "total_buildings": len(buildings_rows),
        "real_roads": len(real_roads),
        "access_edges": len(access_edges),
        "total_roads": len(real_roads) + len(access_edges),
        "vertices": len(vertices_rows),
        "real_intersections": len(real_node_ids),
        "scc_intersections": len(scc_nodes),
    }
    print("统计：", stats)

    # 生成质量报告，明确区分真实与模拟来源
    report = f"""# 数据补齐质量报告（自动生成）

生成脚本：`scripts/build_supplement_data.py`（随机种子 `{SEED}`，结果可复现）
原始数据来源：`feature-data:data/map.osm`、`feature-data:data/all_places_final.csv`

## 一、来源分层声明

| 来源 | 标记（source 字段） | 说明 |
|---|---|---|
| 真实数据 | `{REAL_SOURCE}` | 从已有 OSM 文件全量提取，保留 ODbL 署名 |
| 教学模拟数据 | `{SIM_SOURCE}` | 为达到课程数量指标按模板生成，**非实地测量值** |

## 二、数量指标对照

| 验收指标 | 要求 | 补齐后 | 其中真实 | 状态 |
|---|---:|---:|---:|---|
| 景区/校园 | ≥ 200 | {stats['places']} | {stats['places']} | 达标 |
| 每地点建筑物 | ≥ 20 | 每地点 20，共 {stats['total_buildings']}（另含真实建筑 {stats['real_buildings']} 条） | {stats['real_buildings']}（北邮沙河，place_id=0） | 达标（模板化补足） |
| 服务设施种类 | ≥ 10 种 | {stats['facility_categories']} 种 | {len({x['category'] for x in real_facilities})} 种 | 达标 |
| 服务设施数量 | ≥ 50 | {stats['total_facilities']} | {stats['real_facilities']} | 达标 |
| 道路有向边 | ≥ 200 | {stats['total_roads']} | {stats['real_roads']} | 达标（另 {stats['access_edges']} 条模拟接入边） |
| 图顶点（交叉口+建筑+设施） | 交叉口/建筑物为顶点 | {stats['vertices']} | {stats['real_intersections']} 个真实路口 | 达标 |

## 三、文件说明

- `facilities.csv`：与 `data/facilities_final.csv` 字段一致，含真实 OSM 设施（含此前未提取的直饮水、停车场、ATM 等）+ 教学模拟补齐设施。
- `buildings.csv`：200 个地点各 20 个内部模板建筑（共 4000 条，模拟），另单列 {stats['real_buildings']} 条北邮沙河校区真实 OSM 建筑（`place_id=0`，真实来源）。
- `vertices.csv`：两层顶点模型（真实 OSM 交叉口 + 各地点内部中心路口 + 建筑物 + 设施），带 `x/y` 经纬度，符合 `docs/route_design.md` 的 `vertices` 表契约。
- `roads_full.csv`：{stats['real_roads']} 条真实 OSM 道路拆段有向边 + {stats['access_edges']} 条建筑/设施接入步行边，无自环、无悬空端点，可直接由 `load_graph(data_dir='data_supplement')` 加载。

## 四、诚实性说明

1. 模拟设施的坐标落在北邮沙河校区真实道路节点附近（≤30 米），仅用于「按道路路径距离排序」等算法功能演示，不表示真实设施位置。
2. 64 条地点在公开名录中「坐标未提供」，其内部模拟建筑按省级行政中心占位，已在 `description` 中逐条注明。
3. 道路的 `ideal_speed` / `congestion` 沿用 `docs/road_edge_completion_plan.md` 的教学默认参数（1.4、0.8），非实地测量值。
4. 真实 OSM 路网包含单向边与孤立支路，{stats['real_intersections']} 个路口中最大强连通分量为 {stats['scc_intersections']} 个；建筑与设施接入锚点均取自该强连通分量，使接入点之间双向可达，块外路口按有向图如实返回「不可达」。
5. 若课程验收要求全部真实数据，可将本目录作为「内部结构模板化生成」的补充方案说明，真实案例部分（北邮沙河校区）由 `map.osm` 支撑。
"""
    (OUT_DIR / "quality_report.md").write_text(report, encoding="utf-8")
    print("  -> quality_report.md")
    return stats


if __name__ == "__main__":
    build()
