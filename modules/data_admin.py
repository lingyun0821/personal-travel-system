from modules.db import execute, fetch_one


def add_place(
    name,
    category,
    description="",
    popularity=0,
    rating=0,
    tags="",
):
    if not name or not category:
        return False, "地点名称和类别不能为空"

    if not 0 <= float(popularity) <= 100:
        return False, "热度必须在0到100之间"

    if not 0 <= float(rating) <= 5:
        return False, "评分必须在0到5之间"

    existing_place = fetch_one(
        "SELECT id FROM places WHERE name = ?",
        (name,),
    )

    if existing_place:
        return False, "地点已经存在"

    execute(
        """
        INSERT INTO places
        (
            name,
            category,
            description,
            popularity,
            rating,
            tags
        )
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            name,
            category,
            description,
            float(popularity),
            float(rating),
            tags,
        ),
    )

    return True, "地点添加成功"


def delete_place(place_id):
    place = fetch_one(
        "SELECT id FROM places WHERE id = ?",
        (place_id,),
    )

    if place is None:
        return False, "地点不存在"

    execute(
        "DELETE FROM places WHERE id = ?",
        (place_id,),
    )

    return True, "地点删除成功"


def add_facility(
    name,
    category,
    location="",
    description="",
):
    if not name or not category:
        return False, "设施名称和类别不能为空"

    existing_facility = fetch_one(
        """
        SELECT id
        FROM facilities
        WHERE name = ? AND location = ?
        """,
        (name, location),
    )

    if existing_facility:
        return False, "该设施已经存在"

    execute(
        """
        INSERT INTO facilities
        (
            name,
            category,
            location,
            description
        )
        VALUES (?, ?, ?, ?)
        """,
        (
            name,
            category,
            location,
            description,
        ),
    )

    return True, "设施添加成功"