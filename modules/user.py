from modules.db import execute, fetch_one


def register_user(username, password, interests=""):
    if not username or not password:
        return False, "用户名和密码不能为空"

    existing_user = fetch_one(
        "SELECT id FROM users WHERE username = ?",
        (username,),
    )

    if existing_user:
        return False, "用户名已经存在"

    execute(
        """
        INSERT INTO users (username, password, interests)
        VALUES (?, ?, ?)
        """,
        (username, password, interests),
    )

    return True, "注册成功"


def login_user(username, password):
    if not username or not password:
        return None

    user = fetch_one(
        """
        SELECT id, username, interests
        FROM users
        WHERE username = ? AND password = ?
        """,
        (username, password),
    )

    if user is None:
        return None

    return dict(user)