from modules.osm_data import (
    get_graph_neighbors,
    get_graph_node,
    get_osm_facilities,
    get_osm_places,
    get_osm_roads,
)


def main():
    places = get_osm_places()
    facilities = get_osm_facilities()
    roads = get_osm_roads()

    print("OSM地点数量：", len(places))
    print("OSM设施数量：", len(facilities))
    print("OSM道路数量：", len(roads))

    if roads:
        first_road = roads[0]

        print("\n第一条道路：")
        print(first_road)

        start_node = first_road["start_node"]
        node = get_graph_node(start_node)

        print("\n起点节点：")
        print(node)

        neighbors = get_graph_neighbors(start_node)

        print("\n起点相邻道路数量：")
        print(len(neighbors))


if __name__ == "__main__":
    main()