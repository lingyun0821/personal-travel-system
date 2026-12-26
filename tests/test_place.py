from modules.place import (
    get_place,
    search_facilities,
    search_places,
)


def main():
    print("查询包含‘校园’的地点：")
    places = search_places(keyword="校园")

    for place in places:
        print(place)

    print("\n查询景区类别：")
    scenic_spots = search_places(category="景区")

    for place in scenic_spots:
        print(place)

    print("\n查询服务设施：")
    facilities = search_facilities()

    for facility in facilities:
        print(facility)

    print("\n查询编号为1的地点：")
    print(get_place(1))


if __name__ == "__main__":
    main()