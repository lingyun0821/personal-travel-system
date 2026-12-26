import csv
import sqlite3
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent.parent
DATABASE_PATH = PROJECT_DIR / "database" / "travel.db"

PLACES_PATH = PROJECT_DIR / "data" / "places.csv"
FACILITIES_PATH = PROJECT_DIR / "data" / "facilities.csv"
ROADS_PATH = PROJECT_DIR / "data" / "roads.csv"
USERS_PATH = PROJECT_DIR / "data" / "users.csv"


def import_users(connection):
    with open(
        USERS_PATH,
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        reader = csv.DictReader(file)

        for row in reader:
            connection.execute(
                """
                INSERT OR REPLACE INTO users
                (id, username, password, interests)
                VALUES (?, ?, ?, ?)
                """,
                (
                    int(row["id"]),
                    row["username"],
                    row["password"],
                    row["interests"],
                ),
            )


def import_places(connection):
    with open(
        PLACES_PATH,
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        reader = csv.DictReader(file)

        for row in reader:
            connection.execute(
                """
                INSERT OR REPLACE INTO places
                (id, name, category, description,
                 popularity, rating, tags)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    int(row["id"]),
                    row["name"],
                    row["category"],
                    row["description"],
                    float(row["popularity"]),
                    float(row["rating"]),
                    row["tags"],
                ),
            )


def import_facilities(connection):
    with open(
        FACILITIES_PATH,
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        reader = csv.DictReader(file)

        for row in reader:
            connection.execute(
                """
                INSERT OR REPLACE INTO facilities
                (id, name, category, location, description)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    int(row["id"]),
                    row["name"],
                    row["category"],
                    row["location"],
                    row["description"],
                ),
            )


def import_roads(connection):
    with open(
        ROADS_PATH,
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        reader = csv.DictReader(file)

        for row in reader:
            connection.execute(
                """
                INSERT OR REPLACE INTO roads
                (
                    id,
                    start_point,
                    end_point,
                    distance,
                    ideal_speed,
                    congestion,
                    walkable,
                    bikeable,
                    shuttle_available
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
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
                ),
            )


def main():
    connection = sqlite3.connect(DATABASE_PATH)

    try:
        import_users(connection)
        print("用户数据导入成功")

        import_places(connection)
        print("景点数据导入成功")

        import_facilities(connection)
        print("服务设施数据导入成功")

        import_roads(connection)
        print("道路数据导入成功")

        connection.commit()

    finally:
        connection.close()


if __name__ == "__main__":
    main()