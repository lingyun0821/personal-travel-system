import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent.parent
OSM_PATH = PROJECT_DIR / "data" / "map.osm"


def main():
    tree = ET.parse(OSM_PATH)
    root = tree.getroot()

    highway_types = Counter()
    building_count = 0
    amenity_types = Counter()
    named_objects = []

    for element in root:
        tags = {
            tag.attrib["k"]: tag.attrib["v"]
            for tag in element.findall("tag")
        }

        if "highway" in tags:
            highway_types[tags["highway"]] += 1

        if "building" in tags:
            building_count += 1

        if "amenity" in tags:
            amenity_types[tags["amenity"]] += 1

        if "name" in tags:
            named_objects.append(
                (
                    element.tag,
                    tags["name"],
                    tags.get("highway", ""),
                    tags.get("building", ""),
                    tags.get("amenity", ""),
                )
            )

    print("道路对象类型：")
    for name, count in highway_types.most_common():
        print(f"{name}: {count}")

    print("\n建筑物数量：", building_count)

    print("\n服务设施类型：")
    for name, count in amenity_types.most_common():
        print(f"{name}: {count}")

    print("\n有名称对象数量：", len(named_objects))
    print("\n部分有名称对象：")

    for item in named_objects[:30]:
        print(item)


if __name__ == "__main__":
    main()