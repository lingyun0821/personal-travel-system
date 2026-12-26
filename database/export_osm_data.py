import csv
import math
import xml.etree.ElementTree as ET
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent.parent
OSM_PATH = PROJECT_DIR / "data" / "map.osm"
DATA_DIR = PROJECT_DIR / "data"

ROAD_TYPES = {
    "footway",
    "residential",
    "tertiary",
    "tertiary_link",
    "unclassified",
    "primary",
    "secondary",
    "service",
    "path",
}


def haversine(lat1, lon1, lat2, lon2):
    radius = 6371000

    lat1 = math.radians(lat1)
    lon1 = math.radians(lon1)
    lat2 = math.radians(lat2)
    lon2 = math.radians(lon2)

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    return 2 * radius * math.asin(math.sqrt(a))


def get_tags(element):
    return {
        tag.attrib["k"]: tag.attrib["v"]
        for tag in element.findall("tag")
    }


def classify_place(tags):
    if tags.get("amenity"):
        return tags["amenity"]

    if tags.get("building"):
        return "建筑物"

    if tags.get("shop"):
        return "商店"

    if tags.get("leisure"):
        return "休闲设施"

    if tags.get("tourism"):
        return "旅游地点"

    return "校园地点"


def main():
    tree = ET.parse(OSM_PATH)
    root = tree.getroot()

    bounds = root.find("bounds")

    min_lat = float(bounds.attrib["minlat"])
    min_lon = float(bounds.attrib["minlon"])
    max_lat = float(bounds.attrib["maxlat"])
    max_lon = float(bounds.attrib["maxlon"])

    node_coordinates = {}

    for node in root.findall("node"):
        node_coordinates[node.attrib["id"]] = (
            float(node.attrib["lat"]),
            float(node.attrib["lon"]),
        )

    places = []
    facilities = []
    roads = []

    place_id = 1
    facility_id = 1
    road_id = 1

    for element in root:
        tags = get_tags(element)
        name = tags.get("name")

        if not name:
            continue

        if element.tag == "node":
            lat = float(element.attrib["lat"])
            lon = float(element.attrib["lon"])
        else:
            references = [
                item.attrib["ref"]
                for item in element.findall("nd")
                if item.attrib["ref"] in node_coordinates
            ]

            if not references:
                continue

            latitudes = [
                node_coordinates[item][0]
                for item in references
            ]

            longitudes = [
                node_coordinates[item][1]
                for item in references
            ]

            lat = sum(latitudes) / len(latitudes)
            lon = sum(longitudes) / len(longitudes)

        if not (
            min_lat <= lat <= max_lat
            and min_lon <= lon <= max_lon
        ):
            continue

        category = classify_place(tags)

        places.append(
            {
                "id": place_id,
                "name": name,
                "category": category,
                "description": f"北京邮电大学沙河校区地点：{name}",
                "popularity": 0,
                "rating": 0,
                "tags": category,
                "latitude": lat,
                "longitude": lon,
                "source": "OpenStreetMap",
            }
        )

        place_id += 1

        if tags.get("amenity") or tags.get("shop"):
            facilities.append(
                {
                    "id": facility_id,
                    "name": name,
                    "category": category,
                    "location": f"{lat},{lon}",
                    "description": f"校园服务设施：{name}",
                    "source": "OpenStreetMap",
                }
            )

            facility_id += 1

    for way in root.findall("way"):
        tags = get_tags(way)
        highway_type = tags.get("highway")

        if highway_type not in ROAD_TYPES:
            continue

        references = [
            item.attrib["ref"]
            for item in way.findall("nd")
            if item.attrib["ref"] in node_coordinates
        ]

        if len(references) < 2:
            continue

        way_coordinates = [
            node_coordinates[node_id]
            for node_id in references
        ]

        inside_bounds = all(
            min_lat <= lat <= max_lat
            and min_lon <= lon <= max_lon
            for lat, lon in way_coordinates
        )

        if not inside_bounds:
            continue

        distance = 0

        for start, end in zip(references, references[1:]):
            lat1, lon1 = node_coordinates[start]
            lat2, lon2 = node_coordinates[end]

            distance += haversine(
                lat1,
                lon1,
                lat2,
                lon2,
            )

        roads.append(
            {
                "id": road_id,
                "start_point": references[0],
                "end_point": references[-1],
                "distance": round(distance, 2),
                "ideal_speed": 1.4,
                "congestion": 0.8,
                "walkable": 1,
                "bikeable": (
                    1
                    if highway_type not in {"footway", "steps"}
                    else 0
                ),
                "shuttle_available": 0,
                "road_type": highway_type,
                "name": tags.get("name", ""),
                "source": "OpenStreetMap",
            }
        )

        road_id += 1

    if not places:
        print("没有提取到地点数据")
        return

    if not facilities:
        print("没有提取到设施数据")
        return

    if not roads:
        print("没有提取到道路数据")
        return

    with open(
        DATA_DIR / "bupt_places_osm.csv",
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=places[0].keys(),
        )
        writer.writeheader()
        writer.writerows(places)

    with open(
        DATA_DIR / "bupt_facilities_osm.csv",
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=facilities[0].keys(),
        )
        writer.writeheader()
        writer.writerows(facilities)

    with open(
        DATA_DIR / "bupt_roads_osm.csv",
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=roads[0].keys(),
        )
        writer.writeheader()
        writer.writerows(roads)

    print("地点数量：", len(places))
    print("设施数量：", len(facilities))
    print("道路数量：", len(roads))
    print("OSM数据导出成功")


if __name__ == "__main__":
    main()