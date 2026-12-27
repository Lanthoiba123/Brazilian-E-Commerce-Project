import os
import sqlite3
import zipfile
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Olist E-Commerce SQL Dashboard", layout="wide")
st.title("Olist E-Commerce Analytics Dashboard")

# Always point to the folder where app.py lives
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "olist_ecommerce.db")
ZIP_PATH = os.path.join(BASE_DIR, "olist_ecommerce.zip")

# Unzip cleanly if the .db file is missing or empty
if not os.path.exists(DB_PATH) or os.path.getsize(DB_PATH) == 0:
    if os.path.exists(ZIP_PATH):
        with zipfile.ZipFile(ZIP_PATH, "r") as zf:
            zf.extractall(BASE_DIR)
    else:
        st.error(f"olist_ecommerce.zip not found in {BASE_DIR}. Files found: {os.listdir(BASE_DIR)}")
        st.stop()

conn = sqlite3.connect(DB_PATH)

def run_query(query):
    return pd.read_sql_query(query, conn)

# Quick safety check: verify tables exist
tables = run_query("SELECT name FROM sqlite_master WHERE type='table';")["name"].tolist()
if not tables:
    st.error("Database connected, but it has NO tables inside. Re-upload your slimmed olist_ecommerce.zip.")
    st.stop()
# 1. KPIs
kpi_query = """
SELECT
    COUNT(DISTINCT o.order_id) AS total_orders,
    COUNT(DISTINCT c.customer_unique_id) AS unique_customers,
    ROUND(SUM(p.payment_value), 2) AS total_revenue
FROM orders o
JOIN customers c ON o.customer_id = c.customer_id
JOIN payments p ON o.order_id = p.order_id
WHERE o.order_status = 'delivered';
"""
kpis = run_query(kpi_query).iloc[0]

col1, col2, col3 = st.columns(3)
col1.metric("Total Delivered Orders", f"{int(kpis['total_orders']):,}")
col2.metric("Unique Customers", f"{int(kpis['unique_customers']):,}")
col3.metric("Total Revenue (BRL)", f"R$ {kpis['total_revenue']:,.2f}")

# 2. Monthly Revenue Trend
trend_query = """
SELECT
    strftime('%Y-%m', o.order_purchase_timestamp) AS month,
    ROUND(SUM(p.payment_value), 2) AS revenue
FROM orders o
JOIN payments p ON o.order_id = p.order_id
WHERE o.order_status = 'delivered'
GROUP BY month
ORDER BY month;
"""
trend_df = run_query(trend_query)
fig_trend = px.line(trend_df, x='month', y='revenue', title="Monthly Revenue Trend")
st.plotly_chart(fig_trend, use_container_width=True)
with st.expander("View SQL Query - Monthly Revenue"):
    st.code(trend_query, language='sql')

# 3. Delivery Delay vs Review Score
review_query = """
SELECT
    r.review_score,
    ROUND(AVG(julianday(o.order_delivered_customer_date) - julianday(o.order_estimated_delivery_date)), 2) AS avg_days_vs_estimated,
    COUNT(*) AS order_count
FROM orders o
JOIN reviews r ON o.order_id = r.order_id
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL
  AND o.order_estimated_delivery_date IS NOT NULL
GROUP BY r.review_score
ORDER BY r.review_score;
"""
review_df = run_query(review_query)
fig_review = px.bar(
    review_df, x='review_score', y='avg_days_vs_estimated',
    title="Average Delivery Delay (Days vs Estimated) by Review Score"
)
st.plotly_chart(fig_review, use_container_width=True)
with st.expander("View SQL Query - Delivery Delay vs Reviews"):
    st.code(review_query, language='sql')

# 4. Top 10 States by Revenue
state_query = """
SELECT
    c.customer_state,
    COUNT(DISTINCT o.order_id) AS orders,
    ROUND(SUM(p.payment_value), 2) AS revenue
FROM orders o
JOIN customers c ON o.customer_id = c.customer_id
JOIN payments p ON o.order_id = p.order_id
WHERE o.order_status = 'delivered'
GROUP BY c.customer_state
ORDER BY revenue DESC
LIMIT 10;
"""
state_df = run_query(state_query)
fig_state = px.bar(state_df, x='customer_state', y='revenue', title="Top 10 States by Revenue")
st.plotly_chart(fig_state, use_container_width=True)
with st.expander("View SQL Query - Top 10 States"):
    st.code(state_query, language='sql')

conn.close()
