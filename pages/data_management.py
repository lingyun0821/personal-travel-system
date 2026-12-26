import streamlit as st

from modules.data_admin import add_facility, add_place


st.set_page_config(
    page_title="数据管理",
    page_icon="🗂️",
    layout="wide",
)

st.title("基础数据管理")

place_tab, facility_tab = st.tabs(
    ["添加地点", "添加服务设施"]
)

with place_tab:
    st.subheader("添加景点或校园地点")

    with st.form("place_form"):
        name = st.text_input("地点名称")
        category = st.selectbox(
            "地点类别",
            ["景区", "校园"],
        )
        description = st.text_area("地点介绍")
        popularity = st.number_input(
            "热度",
            min_value=0.0,
            max_value=100.0,
            value=50.0,
        )
        rating = st.number_input(
            "评分",
            min_value=0.0,
            max_value=5.0,
            value=4.0,
        )
        tags = st.text_input(
            "关键词",
            placeholder="例如：历史;建筑;摄影",
        )

        submitted = st.form_submit_button("添加地点")

        if submitted:
            success, message = add_place(
                name=name,
                category=category,
                description=description,
                popularity=popularity,
                rating=rating,
                tags=tags,
            )

            if success:
                st.success(message)
            else:
                st.error(message)

with facility_tab:
    st.subheader("添加服务设施")

    with st.form("facility_form"):
        facility_name = st.text_input("设施名称")
        facility_category = st.text_input(
            "设施类别",
            placeholder="例如：商店、卫生间、食堂",
        )
        location = st.text_input("所在位置")
        facility_description = st.text_area("设施介绍")

        submitted = st.form_submit_button("添加设施")

        if submitted:
            success, message = add_facility(
                name=facility_name,
                category=facility_category,
                location=location,
                description=facility_description,
            )

            if success:
                st.success(message)
            else:
                st.error(message)