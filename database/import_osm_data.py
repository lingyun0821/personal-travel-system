import csv
import sqlite3
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent.parent
DATABASE_PATH = PROJECT_DIR / "database" / "travel.db"
DATA_DIR = PROJECT_DIR / "data"


def read_csv(filename):
    path = DATA_DIR / filename

    with open(
        path,
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        return list(csv.DictReader(file))


def create_tables(connection):
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS osm_places (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            category TEXT,
            description TEXT,
            popularity REAL,
            rating REAL,
            tags TEXT,
            latitude REAL,
            longitude REAL,
            source TEXT
        )
        """
    )

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS osm_facilities (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            category TEXT,
            location TEXT,
            description TEXT,
            source TEXT
        )
        """
    )

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS osm_roads (
            id INTEGER PRIMARY KEY,
            start_point TEXT,
            end_point TEXT,
            distance REAL,
            ideal_speed REAL,
            congestion REAL,
            walkable INTEGER,
            bikeable INTEGER,
            shuttle_available INTEGER,
            road_type TEXT,
            name TEXT,
            source TEXT
        )
        """
    )


def import_places(connection, rows):
    for row in rows:
        connection.execute(
            """
            INSERT OR REPLACE INTO osm_places
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                int(row["id"]),
                row["name"],
                row["category"],
                row["description"],
                float(row["popularity"]),
                float(row["rating"]),
                row["tags"],
                float(row["latitude"]),
                float(row["longitude"]),
                row["source"],
            ),
        )


def import_facilities(connection, rows):
    for row in rows:
        connection.execute(
            """
            INSERT OR REPLACE INTO osm_facilities
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                int(row["id"]),
                row["name"],
                row["category"],
                row["location"],
                row["description"],
                row["source"],
            ),
        )


def import_roads(connection, rows):
    for row in rows:
        connection.execute(
            """
            INSERT OR REPLACE INTO osm_roads
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                int(row["id"]),
                row["start_point"],
                row["end_point"],
                float(row["distance"]),
                float(row["ideal_speed"]),
                float(row["congestion"]),
                int(row["walkable"]),
                int(row["bikeable"]),
                int(row["shuttle_available"]),
                row["road_type"],
                row["name"],
                row["source"],
            ),
        )


def main():
    connection = sqlite3.connect(DATABASE_PATH)

    try:
        create_tables(connection)

        connection.execute("DELETE FROM osm_places")
        connection.execute("DELETE FROM osm_facilities")
        connection.execute("DELETE FROM osm_roads")

        places = read_csv("bupt_places_osm.csv")
        facilities = read_csv("bupt_facilities_osm.csv")
        roads = read_csv("bupt_roads_osm.csv")

        import_places(connection, places)
        import_facilities(connection, facilities)
        import_roads(connection, roads)

        connection.commit()

        print("OSM地点导入数量：", len(places))
        print("OSM设施导入数量：", len(facilities))
        print("OSM道路导入数量：", len(roads))
        print("OSM数据写入数据库成功")

    finally:
        connection.close()


if __name__ == "__main__":
    main()