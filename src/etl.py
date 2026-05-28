import os
import sqlite3
import pandas as pd
import numpy as np
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils.dataframe import dataframe_to_rows

# Define paths
RAW_DIR = "csv_raw"
EXCEL_PATH = "Retail_Sales_and_Inventory_Cleaned.xlsx"
DB_PATH = "retail_sales_inventory.db"

def clean_dataframe(df):
    """
    Clean columns by stripping whitespace, replacing string representations of NULLs
    with actual None, and converting column names to lowercase.
    """
    df = df.copy()
    # Strip whitespace from column names
    df.columns = [col.strip().lower() for col in df.columns]
    
    # Strip whitespace and handle nulls in object columns
    for col in df.select_dtypes(include=['object']).columns:
        df[col] = df[col].astype(str).str.strip()
        # Replace variations of null strings
        df[col] = df[col].replace({'NULL': None, 'null': None, 'None': None, 'nan': None, '': None})
        
    return df

def run_etl():
    print("Starting ETL Process...")
    
    # 1. Load raw datasets
    tables = {
        "brands": pd.read_csv(os.path.join(RAW_DIR, "brands.csv")),
        "categories": pd.read_csv(os.path.join(RAW_DIR, "categories.csv")),
        "stores": pd.read_csv(os.path.join(RAW_DIR, "stores.csv")),
        "staffs": pd.read_csv(os.path.join(RAW_DIR, "staffs.csv")),
        "products": pd.read_csv(os.path.join(RAW_DIR, "products.csv")),
        "stocks": pd.read_csv(os.path.join(RAW_DIR, "stocks.csv")),
        "customers": pd.read_csv(os.path.join(RAW_DIR, "customers.csv")),
        "orders": pd.read_csv(os.path.join(RAW_DIR, "orders.csv")),
        "order_items": pd.read_csv(os.path.join(RAW_DIR, "order_items.csv")),
    }
    
    # 2. Preprocess and clean data
    cleaned_tables = {}
    for name, df in tables.items():
        print(f"Cleaning table: {name}")
        cleaned_tables[name] = clean_dataframe(df)
        
    # Date formatting specifically for orders
    orders_df = cleaned_tables["orders"]
    date_cols = ["order_date", "required_date", "shipped_date"]
    for col in date_cols:
        if col in orders_df.columns:
            orders_df[col] = pd.to_datetime(orders_df[col], errors='coerce')
            # Convert back to YYYY-MM-DD string format for sqlite, keeping NaT as None
            orders_df[col] = orders_df[col].dt.strftime('%Y-%m-%d').where(orders_df[col].notnull(), None)

    # Convert specific numeric types
    cleaned_tables["products"]["list_price"] = pd.to_numeric(cleaned_tables["products"]["list_price"], errors='coerce')
    cleaned_tables["order_items"]["list_price"] = pd.to_numeric(cleaned_tables["order_items"]["list_price"], errors='coerce')
    cleaned_tables["order_items"]["discount"] = pd.to_numeric(cleaned_tables["order_items"]["discount"], errors='coerce')
    cleaned_tables["order_items"]["quantity"] = pd.to_numeric(cleaned_tables["order_items"]["quantity"], errors='coerce').astype('Int64')
    cleaned_tables["stocks"]["quantity"] = pd.to_numeric(cleaned_tables["stocks"]["quantity"], errors='coerce').astype('Int64')

    # Convert active and manager_id in staffs
    cleaned_tables["staffs"]["active"] = pd.to_numeric(cleaned_tables["staffs"]["active"], errors='coerce').astype(int)
    # manager_id needs to be Int64 to allow null values
    cleaned_tables["staffs"]["manager_id"] = pd.to_numeric(cleaned_tables["staffs"]["manager_id"], errors='coerce').astype('Int64')
    
    # 3. Verify Integrity (check orphan records)
    print("Verifying Relational Integrity...")
    
    # Check products reference valid categories and brands
    prod = cleaned_tables["products"]
    cat_ids = set(cleaned_tables["categories"]["category_id"])
    brand_ids = set(cleaned_tables["brands"]["brand_id"])
    
    orphan_cat = prod[~prod["category_id"].isin(cat_ids)]
    orphan_brand = prod[~prod["brand_id"].isin(brand_ids)]
    
    if not orphan_cat.empty:
        print(f"Warning: Products found with invalid category IDs: {orphan_cat['product_id'].tolist()}")
    if not orphan_brand.empty:
        print(f"Warning: Products found with invalid brand IDs: {orphan_brand['product_id'].tolist()}")
        
    # Check order items reference valid orders and products
    items = cleaned_tables["order_items"]
    order_ids = set(orders_df["order_id"])
    prod_ids = set(prod["product_id"])
    
    orphan_orders = items[~items["order_id"].isin(order_ids)]
    orphan_prod = items[~items["product_id"].isin(prod_ids)]
    
    if not orphan_orders.empty:
        print(f"Warning: Order items found with invalid order IDs: {orphan_orders['order_id'].unique().tolist()}")
    if not orphan_prod.empty:
        print(f"Warning: Order items found with invalid product IDs: {orphan_prod['product_id'].unique().tolist()}")

    print("Integrity verification completed.")

    # 4. Export Cleaned Dataset to a Single Excel Workbook (with premium styling)
    print(f"Exporting to Excel: {EXCEL_PATH}")
    wb = Workbook()
    # Remove the default sheet
    default_sheet = wb.active
    wb.remove(default_sheet)
    
    # Styling definitions
    header_fill = PatternFill(start_color="2B4C7E", end_color="2B4C7E", fill_type="solid") # Dark Blue Slate
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    data_font = Font(name="Calibri", size=11)
    align_left = Alignment(horizontal="left", vertical="center")
    align_right = Alignment(horizontal="right", vertical="center")
    align_center = Alignment(horizontal="center", vertical="center")
    
    thin_border = Border(
        left=Side(style='thin', color='DDDDDD'),
        right=Side(style='thin', color='DDDDDD'),
        top=Side(style='thin', color='DDDDDD'),
        bottom=Side(style='thin', color='DDDDDD')
    )

    # Mapping tables to sheet names
    sheet_mapping = {
        "categories": "Categories",
        "brands": "Brands",
        "products": "Products",
        "stores": "Stores",
        "staffs": "Staffs",
        "customers": "Customers",
        "orders": "Orders",
        "order_items": "Order_Items",
        "stocks": "Stocks"
    }

    for tbl_name, sheet_name in sheet_mapping.items():
        df = cleaned_tables[tbl_name]
        ws = wb.create_sheet(title=sheet_name)
        
        # Write headers
        ws.append(list(df.columns))
        
        # Write data rows
        # We replace NaT/NaN/None with empty string in excel representation
        for r in dataframe_to_rows(df, index=False, header=False):
            cleaned_row = ["" if pd.isna(val) else val for val in r]
            ws.append(cleaned_row)
            
        # Format Headers
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = align_center
            cell.border = thin_border
            
        # Format Data Rows
        for row in ws.iter_rows(min_row=2, max_row=ws.max_row, min_col=1, max_col=ws.max_column):
            for cell in row:
                cell.font = data_font
                cell.border = thin_border
                
                # Check data type of cell and align accordingly
                val = cell.value
                if isinstance(val, (int, float)):
                    cell.alignment = align_right
                elif str(val).startswith("2016-") or str(val).startswith("2017-") or str(val).startswith("2018-"):
                    cell.alignment = align_center
                else:
                    cell.alignment = align_left
                    
        # Auto-fit columns
        for col in ws.columns:
            max_len = max(len(str(cell.value or '')) for cell in col)
            col_letter = col[0].column_letter
            ws.column_dimensions[col_letter].width = max(max_len + 3, 12)
            
    wb.save(EXCEL_PATH)
    print("Excel export successful.")
    
    # 5. Populate SQLite Database
    print(f"Creating and populating SQLite Database: {DB_PATH}")
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH) # Start fresh
        
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Enable foreign keys
    cursor.execute("PRAGMA foreign_keys = ON;")
    
    # Create tables
    cursor.executescript("""
    CREATE TABLE categories (
        category_id INTEGER PRIMARY KEY,
        category_name TEXT NOT NULL
    );

    CREATE TABLE brands (
        brand_id INTEGER PRIMARY KEY,
        brand_name TEXT NOT NULL
    );

    CREATE TABLE products (
        product_id INTEGER PRIMARY KEY,
        product_name TEXT NOT NULL,
        brand_id INTEGER NOT NULL,
        category_id INTEGER NOT NULL,
        model_year INTEGER NOT NULL,
        list_price REAL NOT NULL,
        FOREIGN KEY (brand_id) REFERENCES brands (brand_id) ON DELETE CASCADE,
        FOREIGN KEY (category_id) REFERENCES categories (category_id) ON DELETE CASCADE
    );

    CREATE TABLE stores (
        store_id INTEGER PRIMARY KEY,
        store_name TEXT NOT NULL,
        phone TEXT,
        email TEXT,
        street TEXT,
        city TEXT,
        state TEXT,
        zip_code TEXT
    );

    CREATE TABLE staffs (
        staff_id INTEGER PRIMARY KEY,
        first_name TEXT NOT NULL,
        last_name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        phone TEXT,
        active INTEGER NOT NULL,
        store_id INTEGER NOT NULL,
        manager_id INTEGER,
        FOREIGN KEY (store_id) REFERENCES stores (store_id) ON DELETE CASCADE,
        FOREIGN KEY (manager_id) REFERENCES staffs (staff_id) ON DELETE SET NULL
    );

    CREATE TABLE customers (
        customer_id INTEGER PRIMARY KEY,
        first_name TEXT NOT NULL,
        last_name TEXT NOT NULL,
        phone TEXT,
        email TEXT NOT NULL,
        street TEXT,
        city TEXT,
        state TEXT,
        zip_code TEXT
    );

    CREATE TABLE orders (
        order_id INTEGER PRIMARY KEY,
        customer_id INTEGER,
        order_status INTEGER NOT NULL,
        order_date TEXT NOT NULL,
        required_date TEXT NOT NULL,
        shipped_date TEXT,
        store_id INTEGER NOT NULL,
        staff_id INTEGER NOT NULL,
        FOREIGN KEY (customer_id) REFERENCES customers (customer_id) ON DELETE SET NULL,
        FOREIGN KEY (store_id) REFERENCES stores (store_id) ON DELETE CASCADE,
        FOREIGN KEY (staff_id) REFERENCES staffs (staff_id) ON DELETE CASCADE
    );

    CREATE TABLE order_items (
        order_id INTEGER,
        item_id INTEGER,
        product_id INTEGER NOT NULL,
        quantity INTEGER NOT NULL,
        list_price REAL NOT NULL,
        discount REAL NOT NULL DEFAULT 0.0,
        PRIMARY KEY (order_id, item_id),
        FOREIGN KEY (order_id) REFERENCES orders (order_id) ON DELETE CASCADE,
        FOREIGN KEY (product_id) REFERENCES products (product_id) ON DELETE CASCADE
    );

    CREATE TABLE stocks (
        store_id INTEGER,
        product_id INTEGER,
        quantity INTEGER NOT NULL,
        PRIMARY KEY (store_id, product_id),
        FOREIGN KEY (store_id) REFERENCES stores (store_id) ON DELETE CASCADE,
        FOREIGN KEY (product_id) REFERENCES products (product_id) ON DELETE CASCADE
    );
    """)
    
    # Helper to insert dataframes to sqlite
    # We insert row by row or using to_sql (making sure we don't violate constraints)
    # Tables must be inserted in order of dependency
    insertion_order = ["categories", "brands", "products", "stores", "staffs", "customers", "orders", "order_items", "stocks"]
    
    for tbl_name in insertion_order:
        df = cleaned_tables[tbl_name]
        # Replace pd.NA/NaN with None for sqlite insertion
        # We convert to a list of dicts to easily run SQL insertions, or use to_sql
        # to_sql is fine, but DDL has already been created. So we write insertion commands.
        cols = list(df.columns)
        placeholders = ", ".join(["?"] * len(cols))
        sql = f"INSERT INTO {tbl_name} ({', '.join(cols)}) VALUES ({placeholders})"
        
        rows_to_insert = []
        for index, row in df.iterrows():
            cleaned_row = []
            for col in cols:
                val = row[col]
                # Check for nan-like values
                if pd.isna(val):
                    cleaned_row.append(None)
                else:
                    # SQLite doesn't natively support numpy types well, convert to native python types
                    if isinstance(val, np.integer):
                        cleaned_row.append(int(val))
                    elif isinstance(val, np.floating):
                        cleaned_row.append(float(val))
                    else:
                        cleaned_row.append(val)
            rows_to_insert.append(cleaned_row)
            
        cursor.executemany(sql, rows_to_insert)
        print(f"Inserted {len(rows_to_insert)} rows into table '{tbl_name}'")
        
    conn.commit()
    conn.close()
    print("SQLite Database populated successfully.")
    print("ETL Process Complete!")

if __name__ == "__main__":
    run_etl()
