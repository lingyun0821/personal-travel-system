import csv
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data"

INPUT_FILES = [
    DATA_DIR / "places_member1.csv",
    DATA_DIR / "places_member2.csv",
    DATA_DIR / "places_member3.csv",
]

OUTPUT_FILE = DATA_DIR / "all_places.csv"

FIELDNAMES = [
    "id",
    "name",
    "category",
    "description",
    "popularity",
    "rating",
    "tags",
    "city",
    "source",
]


def merge_places():
    all_rows = []
    ids = set()
    names = set()

    for input_file in INPUT_FILES:
        if not input_file.exists():
            print(f"文件不存在，暂时跳过：{input_file.name}")
            continue

        with open(
            input_file,
            "r",
            encoding="utf-8-sig",
            newline="",
        ) as file:
            reader = csv.DictReader(file)

            for row in reader:
                place_id = row["id"]
                name = row["name"]

                if place_id in ids:
                    print(f"跳过重复编号：{place_id}")
                    continue

                if name in names:
                    print(f"跳过重复名称：{name}")
                    continue

                ids.add(place_id)
                names.add(name)
                all_rows.append(row)

    all_rows.sort(key=lambda row: int(row["id"]))

    with open(
        OUTPUT_FILE,
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=FIELDNAMES,
        )
        writer.writeheader()
        writer.writerows(all_rows)

    print(f"合并完成，共有 {len(all_rows)} 条地点数据")
    print(f"输出文件：{OUTPUT_FILE}")


if __name__ == "__main__":
    merge_places()