# C 模块设计说明：路线规划、地图与测试

> 对应分工：组员 C（路线规划、地图与测试）。本文件只描述 C 模块自己的设计与接口，不改动 A/B 已有文件。

## 一、与 A / B 的接口约定

**图接口**（`algorithms/graph.py: load_graph()`）：统一返回 `Graph` 对象，包含 `vertices` 与 `edges`。
- 顶点字段：`id, name, category, x, y, place_id`；
- 边字段：`id, start, end, distance, ideal_speed, congestion, walkable, bikeable, shuttle_available`，与 `database/schema.sql` 的 `roads` 表一致；
- 加载优先级：SQLite 的 `vertices` 表（A 扩充后）→ `places` 表 → `data/places.csv` + `data/roads.csv`；若存在 `data/vertices.csv`（含 `id,x,y`）则覆盖顶点坐标。

**A 需要提供的后续配合**：把「景区/校园（≥200）」与「每个景区/校园内部的建筑物、交叉口顶点（≥20）」区分开，并将道路边连到这些顶点上、补足 ≥200 条边；只要沿用上述字段名，C 的算法无需修改。

**给 B 调用的接口**（`modules/route.py: distance_between_vertices(from_vertex, to_vertex, strategy="distance")`）：返回道路图上的最短路径距离，不可达返回 `None`。B 的「附近设施按路径距离排序」应调用它，而不是使用直线距离。

## 二、核心算法

### 1. 单目标路径（`algorithms/shortest_path.py`）

| 策略 | 数据结构 | 边权 | 复杂度 |
|---|---|---|---|
| 最短距离 | 邻接表 + 最小堆 Dijkstra | `distance` | `O((V+E) log V)` |
| 最短时间 | 邻接表 + 最小堆 Dijkstra | `distance / (congestion * ideal_speed)` | `O((V+E) log V)` |
| 交通工具最短时间 | 状态扩展图 Dijkstra，状态 `(顶点, 交通工具)` | 行驶时间 `distance / (congestion * ideal_speed * 速度倍率)`；同点换乘代价 `transfer_penalty` | `O((3V+3E) log(3V))` |

交通工具速度倍率自拟：`步行 1.0`、`自行车 2.0`、`电瓶车 1.5`；道路通行限制取自 `walkable / bikeable / shuttle_available`。起点允许任选交通工具，终点取所有交通工具状态中的最小时间，因此支持「步行 + 自行车 + 电瓶车」混合换乘。`congestion_overrides` 支持按时间或高峰场景动态修改拥挤度。

### 2. 多目标路径（`algorithms/multi_route.py`）

作业要求「从当前位置出发，参观多个目标并返回当前位置」，全枚举复杂度为 `n!`。实现分两步：
1. 先用单目标最短路径计算「起点 + 各目标」两两最短路径矩阵；
2. 在缩减的完全图上求回路，再把每段最短路径展开为完整顶点路线。

提供三种方法供报告对比：
- **最近邻点法 + 2-opt 途程改善**：`O(n^2)` 起手 + 每轮 `O(n^2)` 改善，适合目标较多的实际场景；
- **分支限界法**：当前代价 + 剩余点最小出边之和作为下界剪枝，小规模精确、最坏 `O(n!)`，限制目标数 ≤ 12；
- **全枚举法**：`O(n!)`，限制目标数 ≤ 8，仅作正确性与性能对比基线。

目标自动去重并剔除起点；起终点相同、空目标、重复目标、不可达、超规模上限均有明确返回值，不抛异常。

## 三、页面与可视化

`pages/route_plan.py` 为独立页面，提供策略选择、交通工具选择、高峰拥挤模拟、单目标/多目标规划、路线段明细和拓扑示意图。页面未接入 `app.py`，由组长集成时引入，避免改动他人文件。

**地图合规说明**：当前绘制的是景区/校园内部道路的**拓扑示意图**（顶点坐标 + 道路连线），不加载任何第三方地图瓦片。若后续需要接入真实地理底图，应使用腾讯地图等合规服务，不得使用 Google Maps、OpenStreetMap 直连瓦片、Mapbox、Leaflet 等未合规来源。

## 四、测试

`tests/test_route.py` 共 13 个 unittest 用例，覆盖最短距离/时间、拥挤度变化、交通工具限制、混合换乘、起终点相同、不可达、重复/空目标、三种多目标方法最优性一致性、规模上限保护、SQLite 数据加载。运行方式：

```bash
PYTHONPATH=. python -m unittest discover -s tests -p "test_route.py" -v
```

共 14 个用例，包含 `vertices` 表（交叉口 + 建筑物）加载与坐标读取的回归测试。

## 五、给 A 的 `vertices` 表扩充契约

当前 `roads.start_point / end_point` 指向 `places.id`（5 个大地点），不满足作业「交叉口和建筑物作为顶点」的要求。A 扩充正式数据时建议新增下表，并把道路起终点改为引用 `vertices.id`：

```sql
CREATE TABLE IF NOT EXISTS vertices (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL,          -- 'intersection' / 'building' / 'facility'
    place_id INTEGER NOT NULL REFERENCES places(id),
    x REAL,                          -- 可选：内部坐标系坐标，供地图展示
    y REAL
);
```

- `load_graph()` 会优先读取 `vertices` 表；若含 `x/y` 列则直接使用，否则回退为环形占位坐标；也兼容 `data/vertices.csv`（`id,x,y`）覆盖坐标。
- 只要 `roads` 表保留 `start_point, end_point, distance, ideal_speed, congestion, walkable, bikeable, shuttle_available` 这 9 个字段，C 的全部算法与页面无需修改。
- 关于「主地点（≥200 个景区/校园）」与「内部顶点（每个 ≥20 个建筑物）」：推荐用 `places` 保存景区/校园，`vertices.place_id` 关联其内部的交叉口与建筑物，避免把大地点和建筑物混在同一层。

## 六、规模压测结果（报告「算法对比」实测数据）

压测脚本：`tests/benchmark_route.py`；夹具生成器：`tests/route_fixtures.py`。所有数据均为内存或临时 SQLite 库生成，**不改动 A 的正式数据**。复现命令：

```bash
PYTHONPATH=. python -m tests.benchmark_route
```

### 场景一：合成大图（V=220，E=639，10 个目标）

| 项目 | 耗时 / 代价 |
|---|---|
| 构造图 | 0.0066 s |
| 单目标 Dijkstra（distance / time / multi_modal） | 0.0000 / 0.0000 / 0.0052 s |
| 两两最短路径矩阵（11×11，110 次 Dijkstra） | 0.0219 s |
| 最近邻 + 2-opt（10 目标） | 0.000744 s，回路代价 3937.70 |
| 分支限界（10 目标） | 0.120837 s，回路代价 3754.40（精确最优） |
| 全枚举（10 目标） | 超过上限 8，已拦截，避免 10! 爆炸 |
| 最近邻 + 2-opt 相对最优解偏差 | 4.88% |

8 个目标时三种方法同场对比：最近邻+2-opt `0.000452 s`、分支限界 `0.023471 s`、全枚举 `0.173726 s`，三者回路代价均为 `3069.90`（偏差 0.00%）。

### 场景二：交叉口 + 建筑物 `vertices` 表（200 地点 / 800 交叉口 / 4000 建筑物 / 9998 有向边，10 个建筑物目标）

| 项目 | 耗时 / 代价 |
|---|---|
| `load_graph()` 加载临时库 | 0.1558 s |
| 单目标 Dijkstra（distance / time / multi_modal） | 0.0221 / 0.0182 / 0.1060 s |
| 两两最短路径矩阵（11×11） | 0.0076 s |
| 最近邻 + 2-opt（10 目标） | 0.000430 s，回路代价 2131.20 |
| 分支限界（10 目标） | 0.819814 s，回路代价 2131.20（精确最优） |
| 全枚举（10 目标） | 超过上限 8，已拦截 |
| 最近邻 + 2-opt 相对最优解偏差 | 0.00% |

8 个目标时三者代价均为 `1811.20`；耗时分别为最近邻+2-opt `0.000251 s`、分支限界 `0.049979 s`、全枚举 `0.272859 s`。

**结论**：全枚举随目标数呈 `n!` 增长，8→10 个目标时分支限界耗时从约 0.05 s 增至约 0.82 s（约 16 倍），10 个目标已超过全枚举上限；最近邻+2-opt 在两种规模下均保持毫秒级，且在上述样例中与精确最优解偏差为 0%～4.88%，适合实际规模使用。待 A 的正式数据到位后，直接用 `load_graph()` 复测即可。

## 七、A 的真实 OSM 数据接入（feature-data 6818f62 起）

`load_graph()` 已扩展为自动识别 A 的真实数据，无需改算法代码：

| 数据来源 | 加载方式 |
|---|---|
| SQLite `osm_graph_edges` + `osm_graph_nodes` | 由 `database/build_osm_graph.py` 生成；顶点取边端点，坐标取 `osm_graph_nodes.longitude / latitude` |
| `data/roads_osm_segments.csv`（A 按 `docs/road_edge_completion_plan.md` 补足后）或 `data/roads_final.csv` | 顶点取道路端点，坐标取 `data/map.osm` 的 node 经纬度（经度作 x、纬度作 y） |
| 旧 `roads` / `places` 表与 `places.csv` / `roads.csv` | 保持向后兼容，用于未合并 A 数据时的单元测试与演示 |

**属性回退规则**：源数据中的 `ideal_speed / congestion / walkable / bikeable / shuttle_available` 若为「未提供」或空值，按 `road_type` 采用与 `docs/road_edge_completion_plan.md` 一致的默认推断值（如 `primary → 1.4 / 0.8 / 步行·自行车·电瓶车可通行`，`footway → 1.0 / 0.8 / 仅步行`）。这是**教学演示用统一默认参数，非实测值**；显式填写的字段优先于推断值。自环边（`start_point == end_point`）自动跳过。

**真实数据端到端验证**（从 `feature-data` 取 `map.osm` 与 `roads_final.csv` 到临时目录运行）：

- A 现状 69 条边：`load_graph()` 得到 116 顶点 / 67 条有效边（跳过 2 条自环），坐标为真实经纬度；但图极稀疏，最大可达节点仅 6/116。
- 按补足方案生成 902 条有向边后：529 顶点 / 902 边、最大强连通块 281 节点；单目标三种策略均可达（如 36.3 m 路程，步行 32.4 s、自行车 16.2 s）；8 目标多目标回路最近邻+2-opt 代价 3152.6、分支限界与全枚举均为 3147.7（偏差约 0.16%）。

**地图合规**：展示层仍使用自绘内部道路拓扑示意，不加载任何第三方地图瓦片；`map.osm` 仅为数据来源，A 已保留 `© OpenStreetMap contributors` 与 ODbL 署名。

**分支合并说明**：A 的正式数据在 `feature-data` 分支，C 的适配代码在 `feature-route` 分支；组长把 `feature-data` 合并进 `develop` 后，本机切换到含 A 数据的分支即可自动生效，C 代码无需改动。

## 八、数据补齐与两层顶点表（data_supplement/）

`load_graph()` 进一步支持 `roads_full.csv` 与含 `category` 列的 `vertices.csv` 完整两层顶点表（交叉口 + 建筑物 + 设施，带经纬度）。C 已按「真实数据用足 + 教学模拟明确标注」产出达标规模的补齐数据：`scripts/build_supplement_data.py` 与 `data_supplement/`（4808 顶点 / 9060 边 / 60 设施 16 种 / 每地点 20 建筑），18 个单元测试全部通过，三种策略单目标与 8 目标回路均验证可达。三条数据路线（已有 / 自补 / 网上找数据）的实测结论、真实与模拟分层声明及给 A 的合并建议见 `docs/data_supplement_guide.md`。
