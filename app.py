import streamlit as st

from modules.user import login_user, register_user


st.set_page_config(
    page_title="个性化旅游系统",
    page_icon="🗺️",
    layout="wide",
)

st.title("个性化旅游系统")


if "user" not in st.session_state:
    st.session_state.user = None


if st.session_state.user is None:
    login_tab, register_tab = st.tabs(["用户登录", "用户注册"])

    with login_tab:
        st.subheader("用户登录")

        login_username = st.text_input(
            "用户名",
            key="login_username",
        )
        login_password = st.text_input(
            "密码",
            type="password",
            key="login_password",
        )

        if st.button("登录"):
            user = login_user(login_username, login_password)

            if user is None:
                st.error("用户名或密码错误")
            else:
                st.session_state.user = user
                st.success("登录成功")
                st.rerun()

    with register_tab:
        st.subheader("用户注册")

        register_username = st.text_input(
            "新用户名",
            key="register_username",
        )
        register_password = st.text_input(
            "新密码",
            type="password",
            key="register_password",
        )
        interests = st.text_input(
            "个人兴趣",
            placeholder="例如：历史,建筑,摄影",
        )

        if st.button("注册"):
            success, message = register_user(
                register_username,
                register_password,
                interests,
            )

            if success:
                st.success(message)
            else:
                st.error(message)

else:
    user = st.session_state.user

    st.success(f"欢迎你，{user['username']}")

    st.subheader("系统功能")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.info("景点推荐\n即将开发")

    with col2:
        st.info("路线规划\n即将开发")

    with col3:
        st.info("旅游日记\n即将开发")

    if st.button("退出登录"):
        st.session_state.user = None
        st.rerun()