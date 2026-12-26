import csv
import sqlite3
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent.parent
DATABASE_PATH = PROJECT_DIR / "database" / "travel.db"
PLACES_PATH = PROJECT_DIR / "data" / "places.csv"


def import_places():
    connection = sqlite3.connect(DATABASE_PATH)

    try:
        with open(PLACES_PATH, "r", encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)

            for row in reader:
                connection.execute(
                    """
                    INSERT OR REPLACE INTO places
                    (id, name, category, description, popularity, rating, tags)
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

        connection.commit()
        print("景点数据导入成功")

    finally:
        connection.close()


if __name__ == "__main__":
    import_places()