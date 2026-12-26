import csv
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent.parent
PLACES_PATH = PROJECT_DIR / "data" / "all_places.csv"


def main():
    with open(
        PLACES_PATH,
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        rows = list(csv.DictReader(file))

    errors = []
    ids = set()
    names = set()

    for row_number, row in enumerate(rows, start=2):
        place_id = row["id"]
        name = row["name"]
        category = row["category"]

        if place_id in ids:
            errors.append(f"第 {row_number} 行的id重复：{place_id}")
        ids.add(place_id)

        if name in names:
            errors.append(f"第 {row_number} 行的名称重复：{name}")
        names.add(name)

        if not name:
            errors.append(f"第 {row_number} 行缺少地点名称")

        if category not in {"景区", "校园"}:
            errors.append(
                f"第 {row_number} 行类别不正确：{category}"
            )

        try:
            popularity = float(row["popularity"])
            if not 0 <= popularity <= 100:
                errors.append(
                    f"第 {row_number} 行热度不在0到100之间"
                )
        except ValueError:
            errors.append(f"第 {row_number} 行热度不是数字")

        try:
            rating = float(row["rating"])
            if not 0 <= rating <= 5:
                errors.append(
                    f"第 {row_number} 行评分不在0到5之间"
                )
        except ValueError:
            errors.append(f"第 {row_number} 行评分不是数字")

        if not row["source"]:
            errors.append(f"第 {row_number} 行缺少数据来源")

    print("当前地点数量：", len(rows))

    if len(rows) < 200:
        print("提示：当前数量还没有达到200条")

    if errors:
        print("发现数据问题：")
        for error in errors:
            print("-", error)
    else:
        print("数据格式检查通过")


if __name__ == "__main__":
    main()