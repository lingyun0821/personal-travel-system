from modules.db import fetch_all, fetch_one


def search_places(keyword="", category=None):
    sql = """
        SELECT id, name, category, description,
               popularity, rating, tags
        FROM places
        WHERE 1 = 1
    """
    parameters = []

    if keyword:
        sql += """
            AND (
                name LIKE ?
                OR description LIKE ?
                OR tags LIKE ?
            )
        """
        keyword_value = f"%{keyword}%"
        parameters.extend(
            [keyword_value, keyword_value, keyword_value]
        )

    if category:
        sql += " AND category = ?"
        parameters.append(category)

    sql += " ORDER BY rating DESC, popularity DESC"

    return [dict(row) for row in fetch_all(sql, parameters)]


def get_place(place_id):
    row = fetch_one(
        """
        SELECT id, name, category, description,
               popularity, rating, tags
        FROM places
        WHERE id = ?
        """,
        (place_id,),
    )

    return dict(row) if row else None


def search_facilities(category=None, keyword=""):
    sql = """
        SELECT id, name, category, location, description
        FROM facilities
        WHERE 1 = 1
    """
    parameters = []

    if category:
        sql += " AND category = ?"
        parameters.append(category)

    if keyword:
        sql += """
            AND (
                name LIKE ?
                OR location LIKE ?
                OR description LIKE ?
            )
        """
        keyword_value = f"%{keyword}%"
        parameters.extend(
            [keyword_value, keyword_value, keyword_value]
        )

    sql += " ORDER BY name"

    return [dict(row) for row in fetch_all(sql, parameters)]