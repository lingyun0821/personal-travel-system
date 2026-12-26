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
