from modules.user import register_user, login_user


def main():
    success, message = register_user(
        username="test_user",
        password="123456",
        interests="历史,建筑",
    )
    print("注册结果：", success, message)

    user = login_user(
        username="test_user",
        password="123456",
    )
    print("登录结果：", user)


if __name__ == "__main__":
    main()