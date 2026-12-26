from modules.data_admin import (
    add_facility,
    add_place,
    delete_place,
)
from modules.db import fetch_one


def main():
    test_place_name = "测试教学楼"

    success, message = add_place(
        name=test_place_name,
        category="校园",
        description="用于测试地点新增功能",
        popularity=70,
        rating=4.2,
        tags="教学;校园",
    )
    print("新增地点：", success, message)

    success, message = add_facility(
        name="测试便利店",
        category="商店",
        location="测试教学楼附近",
        description="用于测试设施新增功能",
    )
    print("新增设施：", success, message)

    place = fetch_one(
        "SELECT id FROM places WHERE name = ?",
        (test_place_name,),
    )

    if place:
        success, message = delete_place(place["id"])
        print("删除地点：", success, message)
    else:
        print("没有找到测试地点")


if __name__ == "__main__":
    main()