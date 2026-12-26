import sqlite3
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent.parent
DATABASE_PATH = PROJECT_DIR / "database" / "travel.db"


def validate_places(connection):
    rows = connection.execute(
        """
        SELECT id, name, category, popularity, rating
        FROM places
        """
    ).fetchall()

    errors = []

    for row in rows:
        if not row[1]:
            errors.append(f"地点 {row[0]} 缺少名称")

        if not row[2]:
            errors.append(f"地点 {row[0]} 缺少类别")

        if row[3] is None or row[3] < 0:
            errors.append(f"地点 {row[0]} 的热度不合法")

        if row[4] is None or not 0 <= row[4] <= 5:
            errors.append(f"地点 {row[0]} 的评分不合法")

    return errors


def validate_facilities(connection):
    rows = connection.execute(
        """
        SELECT id, name, category
        FROM facilities
        """
    ).fetchall()

    errors = []

    for row in rows:
        if not row[1]:
            errors.append(f"设施 {row[0]} 缺少名称")

        if not row[2]:
            errors.append(f"设施 {row[0]} 缺少类别")

    return errors


def validate_roads(connection):
    rows = connection.execute(
        """
        SELECT id, start_point, end_point,
               distance, ideal_speed, congestion
        FROM roads
        """
    ).fetchall()

    errors = []

    for row in rows:
        if row[1] == row[2]:
            errors.append(f"道路 {row[0]} 的起点和终点相同")

        if row[3] is None or row[3] <= 0:
            errors.append(f"道路 {row[0]} 的距离不合法")

        if row[4] is None or row[4] <= 0:
            errors.append(f"道路 {row[0]} 的理想速度不合法")

        if row[5] is None or not 0 < row[5] <= 1:
            errors.append(f"道路 {row[0]} 的拥挤度不合法")

    return errors


def main():
    connection = sqlite3.connect(DATABASE_PATH)

    try:
        errors = []
        errors.extend(validate_places(connection))
        errors.extend(validate_facilities(connection))
        errors.extend(validate_roads(connection))

        if errors:
            print("发现以下数据问题：")
            for error in errors:
                print("-", error)
        else:
            print("数据检查通过，没有发现问题")

    finally:
        connection.close()


if __name__ == "__main__":
    main()