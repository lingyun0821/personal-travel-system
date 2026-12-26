import sqlite3

import pandas as pd
import streamlit as st


DATABASE_PATH = "database/travel.db"


def read_table(table_name):
    connection = sqlite3.connect(DATABASE_PATH)

    try:
        return pd.read_sql_query(
            f"SELECT * FROM {table_name}",
            connection,
        )
    finally:
        connection.close()


st.set_page_config(
    page_title="数据概览",
    page_icon="📊",
    layout="wide",
)

st.title("系统数据概览")

places = read_table("places")
facilities = read_table("facilities")
roads = read_table("roads")
users = read_table("users")

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric("地点数量", len(places))

with col2:
    st.metric("服务设施数量", len(facilities))

with col3:
    st.metric("道路数量", len(roads))

with col4:
    st.metric("用户数量", len(users))

st.subheader("地点数据")
st.dataframe(places, use_container_width=True)

st.subheader("服务设施数据")
st.dataframe(facilities, use_container_width=True)

st.subheader("道路数据")
st.dataframe(roads, use_container_width=True)
st.subheader("OpenStreetMap 校园数据")

osm_places = read_table("osm_places")
osm_facilities = read_table("osm_facilities")
osm_roads = read_table("osm_roads")
osm_nodes = read_table("osm_graph_nodes")
osm_edges = read_table("osm_graph_edges")

osm_col1, osm_col2, osm_col3, osm_col4 = st.columns(4)

with osm_col1:
    st.metric("OSM地点", len(osm_places))

with osm_col2:
    st.metric("OSM设施", len(osm_facilities))

with osm_col3:
    st.metric("OSM道路", len(osm_roads))

with osm_col4:
    st.metric("图顶点", len(osm_nodes))

st.subheader("OSM地点数据")
st.dataframe(osm_places, use_container_width=True)

st.subheader("OSM道路图边数据")
st.dataframe(osm_edges, use_container_width=True)