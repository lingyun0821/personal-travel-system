# 个性化旅游系统数据字典

## users 用户表

| 字段 | 类型 | 含义 |
|---|---|---|
| id | INTEGER | 用户编号，主键 |
| username | TEXT | 用户名，不能重复 |
| password | TEXT | 用户密码 |
| interests | TEXT | 用户兴趣 |
| created_at | TEXT | 注册时间 |

## places 地点表

| 字段 | 类型 | 含义 |
|---|---|---|
| id | INTEGER | 地点编号，主键 |
| name | TEXT | 地点名称 |
| category | TEXT | 地点类别，例如景区或校园 |
| description | TEXT | 地点介绍 |
| popularity | REAL | 地点热度 |
| rating | REAL | 用户评分 |
| tags | TEXT | 地点关键词 |

## facilities 服务设施表

| 字段 | 类型 | 含义 |
|---|---|---|
| id | INTEGER | 设施编号，主键 |
| name | TEXT | 设施名称 |
| category | TEXT | 设施类别 |
| location | TEXT | 设施所在位置 |
| description | TEXT | 设施介绍 |

## roads 道路表

| 字段 | 类型 | 含义 |
|---|---|---|
| id | INTEGER | 道路编号，主键 |
| start_point | INTEGER | 起点编号 |
| end_point | INTEGER | 终点编号 |
| distance | REAL | 道路距离 |
| ideal_speed | REAL | 理想速度 |
| congestion | REAL | 道路拥挤度 |
| walkable | INTEGER | 是否允许步行 |
| bikeable | INTEGER | 是否允许自行车 |
| shuttle_available | INTEGER | 是否允许电瓶车 |

## diaries 旅游日记表

| 字段 | 类型 | 含义 |
|---|---|---|
| id | INTEGER | 日记编号，主键 |
| user_id | INTEGER | 发布用户编号 |
| title | TEXT | 日记标题 |
| destination | TEXT | 旅游目的地 |
| content | TEXT | 日记正文 |
| image_path | TEXT | 图片路径 |
| video_path | TEXT | 视频路径 |
| views | INTEGER | 浏览量 |
| rating | REAL | 日记评分 |
| created_at | TEXT | 发布时间 |

## diary_ratings 日记评分表

| 字段 | 类型 | 含义 |
|---|---|---|
| id | INTEGER | 评分编号，主键 |
| user_id | INTEGER | 评分用户编号 |
| diary_id | INTEGER | 被评分日记编号 |
| score | REAL | 评分分数 |
| created_at | TEXT | 评分时间 |