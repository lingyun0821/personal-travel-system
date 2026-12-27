# 道路边补足方案（给 A 模块）

> 编制：组员 C（feature-route）。本方案基于 `feature-data` 分支 `6818f62` 的实测数据核对，不改动 A 的任何文件。
> 目标：把道路有向图补足到作业要求的 **≥200 条边**，并让 C 的最短路径 / 最短时间 / 多交通工具 / 多目标算法能直接跑在真实北邮沙河校区路网上。

## 一、现状核对（实测）

| 检查项 | 结果 |
|---|---|
| `data/roads_final.csv` 边数 | 69 条（要求 ≥200，缺 131 条） |
| 起点 / 终点格式 | OSM node_id（如 `9758769055`），全部能在 `data/map.osm` 中找到，无悬空引用 |
| 自环（start_point = end_point） | 2 条：id=5「国脉西路」、id=43「未提供」 |
| 连通性 | 极差：69 条边只涉及 116 个节点，从最大出度节点出发仅能到达 6 个节点 |
| `ideal_speed` / `congestion` / `shuttle_available` | 全部为「未提供」 |
| `data/map.osm` 原始内容 | **1541 个 node、259 条 way、其中 83 条带 `highway` 标签** |
| 把 83 条 highway way 按相邻节点拆段并双向展开 | **578 段 / 1156 条有向边**，涉及 529 个节点，最大连通块 **486 / 529** |

**结论**：原始数据已经够了，不需要重新爬取。现在的 `roads_final.csv` 是「每条 way 只取了首尾一条单向边」，所以既不够数、也连不通。

## 二、推荐做法（4 步）

### 第 1 步：把 way 拆成相邻节点段，再双向展开

- 遍历 `map.osm` 中带 `highway` 标签的 `way`，取它的 `<nd ref="...">` 序列；
- 对每一对相邻节点 `(a, b)` 生成一段道路（跳过 `a == b` 的自环）；
- 默认生成 `a→b` 和 `b→a` 两条有向边；若该 way 有 `<tag k="oneway" v="yes"/>`，则只保留 `a→b` 一条；
- 距离用起终点经纬度按 Haversine 公式计算（米），保留 2 位小数；
- 每条边保留 `road_type = highway 标签值`、`name = name 标签值（缺失写「未提供」）`、`source = © OpenStreetMap contributors`。

### 第 2 步：按 `highway` 类型填充通行属性（明确标注为默认推断值）

作业要求「真实速度 = 拥挤度 × 理想速度」以及步行 / 自行车 / 电瓶车限制。OSM 原始数据不含这些业务属性，建议用**统一可配置的默认规则**填充，并在报告中注明「为教学演示设定的统一默认参数，非实测值」，不要写成实测数据：

| `highway` 类型 | walkable | bikeable | shuttle_available | 建议 ideal_speed（米/秒） | congestion |
|---|---:|---:|---:|---:|---:|
| `footway` / `path` / `steps` / `elevator` | 1 | 0 | 0 | 1.0 | 0.8 |
| `residential` / `unclassified` / `service` | 1 | 1 | 0 | 1.4 | 0.8 |
| `tertiary` / `tertiary_link` / `secondary` / `primary` | 1 | 1 | 1 | 1.4 | 0.8 |

> 说明：`ideal_speed=1.4 / congestion=0.8` 沿用 A 在 `data/bupt_roads_osm.csv` 中已经用过的口径，保持一致；C 的交通工具速度系数是步行 1.0、自行车 2.0、电瓶车 1.5，页面上也支持高峰拥挤度动态覆盖，后续要调参数不需要改数据文件。

### 第 3 步：保持 CSV 字段结构不变

输出仍用 `data/roads_final.csv` 的 12 列（顺序不变），C 的 `load_graph()` 与 A 的 `import_osm_data.py` 都无需改字段名：

```text
id,start_point,end_point,distance,ideal_speed,congestion,walkable,bikeable,shuttle_available,road_type,name,source
```

建议另存一份 `data/roads_osm_segments.csv` 作为备份，再决定是否覆盖 `roads_final.csv`。编码推荐 **UTF-8（不带 BOM）**，避免其他成员 `pip install -r` 或脚本读取时出现编码问题。

### 第 4 步：同步更新顶点与数据库

- 顶点经纬度已在 `osm_graph_nodes`（由 `database/build_osm_graph.py` 从 `map.osm` 导入），共 1541 个节点，可直接作为 C 的图顶点坐标；
- 若按 `docs/route_design.md` 第五节扩充 `vertices` 表，把交叉口节点写入 `vertices(id, name, category, place_id, x, y)`，其中 `id` 用 OSM node_id 的字符串或整数映射、`category='intersection'`、坐标取 `osm_graph_nodes` 的经纬度；
- 重新执行 `database/build_osm_graph.py` 与 `database/import_osm_data.py`，并更新 `docs/roads_quality_report.md`。

## 三、参考实现（可直接拿去改）

```python
import csv
import math
import xml.etree.ElementTree as ET
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
RULES = {
    "footway": (1, 0, 0, 1.0), "path": (1, 0, 0, 1.0),
    "steps": (1, 0, 0, 1.0), "elevator": (1, 0, 0, 1.0),
    "residential": (1, 1, 0, 1.4), "unclassified": (1, 1, 0, 1.4),
    "service": (1, 1, 0, 1.4),
    "tertiary": (1, 1, 1, 1.4), "tertiary_link": (1, 1, 1, 1.4),
    "secondary": (1, 1, 1, 1.4), "primary": (1, 1, 1, 1.4),
}


def haversine(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def main():
    root = ET.parse(PROJECT / "data" / "map.osm").getroot()
    coords = {n.attrib["id"]: (float(n.attrib["lat"]), float(n.attrib["lon"]))
              for n in root.findall("node")}
    rows = []
    edge_id = 1
    for way in root.findall("way"):
        highway = way.find("tag[@k='highway']")
        if highway is None or highway.attrib["v"] not in RULES:
            continue
        road_type = highway.attrib["v"]
        name_el = way.find("tag[@k='name']")
        name = name_el.attrib["v"] if name_el is not None else "未提供"
        oneway = way.find("tag[@k='oneway']")
        walk, bike, shuttle, speed = RULES[road_type]
        refs = [nd.attrib["ref"] for nd in way.findall("nd") if nd.attrib["ref"] in coords]
        for a, b in zip(refs, refs[1:]):
            if a == b:
                continue
            lat1, lon1 = coords[a]
            lat2, lon2 = coords[b]
            distance = round(haversine(lat1, lon1, lat2, lon2), 2)
            if distance <= 0:
                continue
            pairs = [(a, b)] if (oneway is not None and oneway.attrib["v"] == "yes") else [(a, b), (b, a)]
            for start, end in pairs:
                rows.append((edge_id, start, end, distance, speed, 0.8,
                             walk, bike, shuttle, road_type, name, "© OpenStreetMap contributors"))
                edge_id += 1

    out = PROJECT / "data" / "roads_osm_segments.csv"
    with out.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "start_point", "end_point", "distance", "ideal_speed",
                         "congestion", "walkable", "bikeable", "shuttle_available",
                         "road_type", "name", "source"])
        writer.writerows(rows)
    print(f"生成 {len(rows)} 条有向边 -> {out}")


if __name__ == "__main__":
    main()
```

## 四、验收自检清单

生成后请跑一遍这几项，全部通过再推送：

1. 边数 ≥ 200（按上面参考代码实测生成 **902 条**，全双向展开上限为 1156 条，差值来自 `oneway=yes` 过滤与未列入规则表的道路类型）；
2. 无自环（`start_point != end_point`）；
3. 所有 `start_point / end_point` 都能在 `osm_graph_nodes` 或 `map.osm` 中找到；
4. `distance > 0`、`0 < congestion ≤ 1`、`ideal_speed > 0`，无「未提供」；
5. 最大连通块覆盖 ≥ 90% 的引用节点，确保任意两个目标点之间可规划路线；
6. `docs/roads_quality_report.md` 同步更新，保留 `© OpenStreetMap contributors` 署名与 ODbL 说明；
7. 设施数据仍差 42 个、2 种（≥50 个、≥10 种），其余 199 个地点内部建筑物也需同步补齐，才能满足全套硬指标。

## 五、C 侧的对接承诺

A 按上述字段交付后，C 会在 `feature-route` 上适配 `load_graph()` 直接读取真实 OSM 顶点坐标和道路边，并跑真实路网的最短距离 / 最短时间 / 多交通工具 / 多目标测试；只要 12 列字段名不变，C 的算法代码无需推倒重来。
