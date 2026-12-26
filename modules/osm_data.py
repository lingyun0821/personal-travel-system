from modules.db import fetch_all, fetch_one


def get_osm_places(category=None):
    sql = """
        SELECT id, name, category, description,
               latitude, longitude
        FROM osm_places
        WHERE 1 = 1
    """
    parameters = []

    if category:
        sql += " AND category = ?"
        parameters.append(category)

    sql += " ORDER BY name"

    return [dict(row) for row in fetch_all(sql, parameters)]


def get_osm_facilities(category=None):
    sql = """
        SELECT id, name, category,
               location, description
        FROM osm_facilities
        WHERE 1 = 1
    """
    parameters = []

    if category:
        sql += " AND category = ?"
        parameters.append(category)

    sql += " ORDER BY name"

    return [dict(row) for row in fetch_all(sql, parameters)]


def get_osm_roads(road_type=None):
    sql = """
        SELECT edge_id, start_node, end_node,
               distance, road_type, name
        FROM osm_graph_edges
        WHERE 1 = 1
    """
    parameters = []

    if road_type:
        sql += " AND road_type = ?"
        parameters.append(road_type)

    sql += " ORDER BY edge_id"

    return [dict(row) for row in fetch_all(sql, parameters)]


def get_graph_node(node_id):
    row = fetch_one(
        """
        SELECT node_id, latitude, longitude
        FROM osm_graph_nodes
        WHERE node_id = ?
        """,
        (str(node_id),),
    )

    return dict(row) if row else None


def get_graph_neighbors(node_id):
    rows = fetch_all(
        """
        SELECT edge_id, start_node, end_node,
               distance, road_type, name
        FROM osm_graph_edges
        WHERE start_node = ?
        """,
        (str(node_id),),
    )

    return [dict(row) for row in rows]