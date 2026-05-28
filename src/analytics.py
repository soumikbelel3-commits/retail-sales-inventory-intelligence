import os
import sqlite3
import json
import pandas as pd
import numpy as np
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

DB_PATH = "retail_sales_inventory.db"
JSON_OUT_DIR = "dashboard"
JSON_OUT_PATH = os.path.join(JSON_OUT_DIR, "data.json")

def perform_rfm_segmentation(conn):
    """
    Perform RFM analysis and K-Means clustering on customers.
    """
    print("Performing RFM Customer Segmentation...")
    
    # 1. Fetch transaction metrics for customers
    # Recency: days since last order relative to max date + 1 day
    # Frequency: count of distinct orders
    # Monetary: total spent
    query = """
        SELECT 
            c.customer_id,
            c.first_name || ' ' || c.last_name AS customer_name,
            c.email AS customer_email,
            c.city,
            c.state,
            CAST(julianday((SELECT MAX(order_date) FROM orders)) + 1 - julianday(MAX(o.order_date)) AS INTEGER) AS recency,
            COUNT(DISTINCT o.order_id) AS frequency,
            SUM(oi.quantity * oi.list_price * (1 - oi.discount)) AS monetary
        FROM customers c
        JOIN orders o ON c.customer_id = o.customer_id
        JOIN order_items oi ON o.order_id = oi.order_id
        GROUP BY c.customer_id, c.first_name, c.last_name, c.email, c.city, c.state
    """
    rfm_df = pd.read_sql_query(query, conn)
    
    # Handle any nulls or zeroes (just in case)
    rfm_df['recency'] = rfm_df['recency'].fillna(rfm_df['recency'].max())
    rfm_df['frequency'] = rfm_df['frequency'].fillna(0)
    rfm_df['monetary'] = rfm_df['monetary'].fillna(0.0)
    
    # 2. Scale features for K-Means
    scaler = StandardScaler()
    scaled_features = scaler.fit_transform(rfm_df[['recency', 'frequency', 'monetary']])
    
    # 3. Apply K-Means Clustering (4 clusters)
    kmeans = KMeans(n_clusters=4, random_state=42, n_init=10)
    rfm_df['cluster'] = kmeans.fit_predict(scaled_features)
    
    # 4. Profile clusters and assign descriptive names
    cluster_means = rfm_df.groupby('cluster').agg({
        'recency': 'mean',
        'frequency': 'mean',
        'monetary': 'mean'
    }).reset_index()
    
    # Sort clusters by monetary value to identify Champions vs Lost
    sorted_by_monetary = cluster_means.sort_values(by='monetary', ascending=False)
    
    # Map cluster index to label
    cluster_mapping = {}
    
    # Top cluster by monetary is Champions
    champions_idx = sorted_by_monetary.iloc[0]['cluster']
    cluster_mapping[champions_idx] = "Champions"
    
    # Second is Loyal Customers
    loyal_idx = sorted_by_monetary.iloc[1]['cluster']
    cluster_mapping[loyal_idx] = "Loyal Customers"
    
    # Out of the remaining two, find which one has higher Recency (Lost / At Risk) vs lower Recency (Promising / New)
    rem_clusters = sorted_by_monetary.iloc[2:4]
    if rem_clusters.iloc[0]['recency'] > rem_clusters.iloc[1]['recency']:
        cluster_mapping[rem_clusters.iloc[0]['cluster']] = "At Risk / Lost"
        cluster_mapping[rem_clusters.iloc[1]['cluster']] = "New Customers"
    else:
        cluster_mapping[rem_clusters.iloc[0]['cluster']] = "New Customers"
        cluster_mapping[rem_clusters.iloc[1]['cluster']] = "At Risk / Lost"
        
    rfm_df['segment'] = rfm_df['cluster'].map(cluster_mapping)
    
    # 5. Save segments table back to SQLite database
    print("Saving customer segments back to database...")
    segments_to_save = rfm_df[['customer_id', 'recency', 'frequency', 'monetary', 'segment']]
    segments_to_save.to_sql("customer_segments", conn, if_exists="replace", index=False)
    
    # Re-run index on customer_id for query performance
    cursor = conn.cursor()
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_cust_segments ON customer_segments(customer_id);")
    conn.commit()
    
    print("Customer segmentation completed.")
    return rfm_df

def generate_dashboard_json(conn, rfm_df):
    """
    Query the database views and RFM DataFrame to compile a single data.json file
    for the frontend dashboard.
    """
    print(f"Generating dashboard JSON data at {JSON_OUT_PATH}...")
    os.makedirs(JSON_OUT_DIR, exist_ok=True)
    
    data = {}
    
    # 1. Unified Joined Transactions Table (for client-side dynamic filtering)
    print("Loading unified transactions data...")
    transactions_query = """
        SELECT 
            oi.order_id,
            o.order_date,
            strftime('%Y-%m', o.order_date) AS month,
            o.required_date,
            o.shipped_date,
            CASE 
                WHEN o.shipped_date IS NULL THEN 'Pending'
                WHEN o.shipped_date > o.required_date THEN 'Delayed'
                ELSE 'On Time'
            END AS shipping_status,
            CASE 
                WHEN o.shipped_date IS NULL THEN NULL
                ELSE CAST(julianday(o.shipped_date) - julianday(o.required_date) AS INTEGER)
            END AS days_delay,
            c.customer_id,
            c.city AS customer_city,
            c.state AS customer_state,
            cs.segment AS customer_segment,
            s.store_name,
            st.first_name || ' ' || st.last_name AS staff_name,
            p.product_name,
            cat.category_name,
            b.brand_name,
            oi.quantity,
            oi.list_price,
            oi.discount,
            ROUND((oi.quantity * oi.list_price * (1 - oi.discount)), 2) AS revenue
        FROM order_items oi
        JOIN orders o ON oi.order_id = o.order_id
        JOIN customers c ON o.customer_id = c.customer_id
        LEFT JOIN customer_segments cs ON c.customer_id = cs.customer_id
        JOIN stores s ON o.store_id = s.store_id
        JOIN staffs st ON o.staff_id = st.staff_id
        JOIN products p ON oi.product_id = p.product_id
        JOIN categories cat ON p.category_id = cat.category_id
        JOIN brands b ON p.brand_id = b.brand_id
    """
    tx_df = pd.read_sql_query(transactions_query, conn)
    # Replace NaN with None so json handles it as null
    tx_df = tx_df.where(pd.notnull(tx_df), None)
    data["transactions"] = tx_df.to_dict(orient="records")
    
    # 2. Customer Segments Summary (static summary for legend profiles)
    segments_summary = rfm_df.groupby('segment').agg(
        total_customers=('customer_id', 'count'),
        avg_recency=('recency', 'mean'),
        avg_frequency=('frequency', 'mean'),
        avg_monetary=('monetary', 'mean')
    ).round(2).reset_index()
    data["customer_segments"] = segments_summary.to_dict(orient="records")
    
    # 3. Stock Levels by Category & Store (static stocks data)
    stock_query = """
        SELECT 
            s.store_name,
            c.category_name,
            COALESCE(SUM(st.quantity), 0) AS stock_quantity
        FROM stores s
        CROSS JOIN categories c
        LEFT JOIN products p ON c.category_id = p.category_id
        LEFT JOIN stocks st ON s.store_id = st.store_id AND p.product_id = st.product_id
        GROUP BY s.store_name, c.category_name
    """
    stock_df = pd.read_sql_query(stock_query, conn)
    data["stock_by_store_category"] = stock_df.to_dict(orient="records")
    
    # Save to file — use a custom encoder to convert NaN/Infinity to null (valid JSON)
    def clean_nan(obj):
        """Recursively replace NaN and Infinity with None so JSON is valid for browsers."""
        if isinstance(obj, float):
            if obj != obj or obj == float('inf') or obj == float('-inf'):  # NaN or Inf check
                return None
            return obj
        if isinstance(obj, dict):
            return {k: clean_nan(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [clean_nan(v) for v in obj]
        return obj

    clean_data = clean_nan(data)

    with open(JSON_OUT_PATH, "w") as f:
        json.dump(clean_data, f, indent=4)
        
    print(f"JSON export completed. Saved to {JSON_OUT_PATH}")

def run_analytics():
    conn = sqlite3.connect(DB_PATH)
    
    # 1. Perform customer segmentation
    rfm_df = perform_rfm_segmentation(conn)
    
    # 2. Export pre-aggregated metrics to JSON
    generate_dashboard_json(conn, rfm_df)
    
    conn.close()
    print("Advanced Analytics execution completed successfully!")

if __name__ == "__main__":
    run_analytics()
