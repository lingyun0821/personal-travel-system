# 地图数据来源说明

## 一、数据来源

本项目校园地图数据来自 OpenStreetMap。

数据对象为：

Beijing University of Posts and Telecommunications (Shahe Campus)

中文名称为：

北京邮电大学（沙河校区）

## 二、使用的数据文件

- `data/map.osm`
- `data/bupt_places_osm.csv`
- `data/bupt_facilities_osm.csv`
- `data/bupt_roads_osm.csv`

## 三、数据处理方式

原始 OSM 数据经过以下处理：

1. 读取节点和道路对象
2. 提取带有名称的地点
3. 提取建筑物和服务设施
4. 筛选校园道路类型
5. 根据道路节点计算道路距离
6. 转换为项目使用的 CSV 文件
7. 导入 SQLite 数据库
8. 使用数据检查程序验证结果

## 四、当前提取结果

- 地点数量：176
- 服务设施数量：8
- 道路数量：70

当前数据用于系统开发和路线算法测试。最终提交前还需要继续补充数据，以满足课程设计要求。

## 五、版权和许可

OpenStreetMap 数据由 OpenStreetMap 贡献者提供。

本项目使用 OpenStreetMap 数据时保留来源说明，并遵守 Open Data Commons Open Database License（ODbL）要求。

数据来源网址：

https://www.openstreetmap.org/

OpenStreetMap版权说明：

https://www.openstreetmap.org/copyright