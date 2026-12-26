import streamlit as st

from modules.place import search_places


st.set_page_config(
    page_title="地点查询",
    page_icon="🔎",
    layout="wide",
)

st.title("地点查询")


keyword = st.text_input(
    "请输入地点名称、介绍或关键词",
    placeholder="例如：校园、历史、建筑",
)

category = st.selectbox(
    "选择地点类别",
    ["全部", "景区", "校园"],
)

selected_category = None if category == "全部" else category

if st.button("查询"):
    results = search_places(
        keyword=keyword,
        category=selected_category,
    )

    if not results:
        st.warning("没有找到符合条件的地点")
    else:
        st.success(f"找到 {len(results)} 个地点")

        for place in results:
            st.subheader(place["name"])
            st.write(f"类别：{place['category']}")
            st.write(f"介绍：{place['description']}")
            st.write(f"热度：{place['popularity']}")
            st.write(f"评分：{place['rating']}")
            st.write(f"关键词：{place['tags']}")
            st.divider()