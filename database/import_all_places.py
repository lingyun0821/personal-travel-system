import csv
import sqlite3
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent.parent
DATABASE_PATH = PROJECT_DIR / "database" / "travel.db"
PLACES_PATH = PROJECT_DIR / "data" / "all_places.csv"


def import_all_places():
    connection = sqlite3.connect(DATABASE_PATH)

    try:
        with open(
            PLACES_PATH,
            "r",
            encoding="utf-8-sig",
            newline="",
        ) as file:
            reader = csv.DictReader(file)

            rows = list(reader)

            if not rows:
                print("all_places.csv 目前没有地点数据")
                return

            for row in rows:
                connection.execute(
                    """
                    INSERT OR REPLACE INTO places
                    (
                        id,
                        name,
                        category,
                        description,
                        popularity,
                        rating,
                        tags
                    )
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
        print(f"地点数据导入成功，共导入 {len(rows)} 条")

    finally:
        connection.close()


if __name__ == "__main__":
    import_all_places()