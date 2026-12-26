import csv
import sqlite3
import xml.etree.ElementTree as ET
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent.parent
DATABASE_PATH = PROJECT_DIR / "database" / "travel.db"
OSM_PATH = PROJECT_DIR / "data" / "map.osm"
ROADS_PATH = PROJECT_DIR / "data" / "bupt_roads_osm.csv"


def create_tables(connection):
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS osm_graph_nodes (
            node_id TEXT PRIMARY KEY,
            latitude REAL NOT NULL,
            longitude REAL NOT NULL
        )
        """
    )

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS osm_graph_edges (
            edge_id INTEGER PRIMARY KEY,
            start_node TEXT NOT NULL,
            end_node TEXT NOT NULL,
            distance REAL NOT NULL,
            road_type TEXT,
            name TEXT,
            FOREIGN KEY (start_node)
                REFERENCES osm_graph_nodes(node_id),
            FOREIGN KEY (end_node)
                REFERENCES osm_graph_nodes(node_id)
        )
        """
    )


def import_nodes(connection):
    tree = ET.parse(OSM_PATH)
    root = tree.getroot()

    count = 0

    for node in root.findall("node"):
        connection.execute(
            """
            INSERT OR REPLACE INTO osm_graph_nodes
            (node_id, latitude, longitude)
            VALUES (?, ?, ?)
            """,
            (
                node.attrib["id"],
                float(node.attrib["lat"]),
                float(node.attrib["lon"]),
            ),
        )
        count += 1

    return count


def import_edges(connection):
    count = 0

    with open(
        ROADS_PATH,
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        reader = csv.DictReader(file)

        for row in reader:
            connection.execute(
                """
                INSERT OR REPLACE INTO osm_graph_edges
                (
                    edge_id,
                    start_node,
                    end_node,
                    distance,
                    road_type,
                    name
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    int(row["id"]),
                    row["start_point"],
                    row["end_point"],
                    float(row["distance"]),
                    row["road_type"],
                    row["name"],
                ),
            )
            count += 1

    return count


def main():
    connection = sqlite3.connect(DATABASE_PATH)

    try:
        create_tables(connection)

        connection.execute("DELETE FROM osm_graph_nodes")
        connection.execute("DELETE FROM osm_graph_edges")

        node_count = import_nodes(connection)
        edge_count = import_edges(connection)

        connection.commit()

        print("图顶点数量：", node_count)
        print("图边数量：", edge_count)
        print("OSM道路图创建成功")

    finally:
        connection.close()


if __name__ == "__main__":
    main()