# 项目开发约定

## 一、技术环境

- 编程语言使用 Python
- 页面框架使用 Streamlit
- 数据库使用 SQLite
- 版本管理使用 Git 和 GitHub
- 项目启动命令为 `streamlit run app.py`

## 二、分支规则

- `main` 保存最终稳定版本
- `develop` 用于集成开发
- `feature-data` 负责系统架构和数据管理
- `feature-recommendation` 负责推荐、查询和旅游日记
- `feature-route` 负责路线规划、地图和测试

## 三、提交规则

提交前先执行：

```bash
git status