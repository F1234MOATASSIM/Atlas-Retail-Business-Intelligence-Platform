
import pandas as pd
import numpy as np
import sqlite3
import json
from pathlib import Path

# Reproducibility
SEED = 42
rng = np.random.default_rng(SEED)

# Project paths
BASE_DIR = Path(__file__).resolve().parent.parent

CLEAN_DIR = BASE_DIR / "data" / "source" / "clean"
CLEAN_DIR.mkdir(parents=True, exist_ok=True)

print("Data generation environment is ready!")
print("Output directory:", CLEAN_DIR)



# 1. Generate Products

categories = [
    "Electronics",
    "Furniture",
    "Clothing",
    "Accessories"
]

cost_ranges = {
    "Electronics": (150, 20000),
    "Furniture": (200, 15000),
    "Clothing": (50, 1500),
    "Accessories": (20, 1000)
}

products = pd.DataFrame({
    "product_id": range(1, 101),

    "product_name": [
        f"Product_{i:03d}" for i in range(1, 101)
    ],

    "category": rng.choice(categories, size=100)
})

products["unit_cost_mad"] = [
    round(rng.uniform(*cost_ranges[category]), 2)
    for category in products["category"]
]

# 2. Export to Excel

products.to_excel(
    CLEAN_DIR / "products.xlsx",
    index=False
)

print("Products generated successfully!")
print(products.head())
print("Total products:", len(products))



# 3. Generate Customers

first_names = [
    "Ahmed", "Mohamed", "Youssef", "Kamal", "Omar",
    "Hamza", "Mehdi", "Anas", "Ayoub", "Amine",
    "Imane", "Salma", "Sara", "Nadia", "Meryem",
    "Khadija", "Hajar", "Aya", "Sanae", "Zineb",
    "Yassine", "Rachid", "Adil", "Soufiane", "Ilyas",
    "Fatima", "Hind", "Nawal", "Chaimae", "Ikram",
    "Rihab", "Douaa", "Ferdaous"
]

last_names = [
    "Alaoui", "Berrada", "Jaouhari", "El Amrani",
    "Bennani", "Tazi", "Idrissi", "Fassi",
    "Chraibi", "Mansouri", "Lahlou", "Benjelloun",
    "Tahiri", "El Fassi", "Belhaj", "Amrani",
    "Ouazzani", "Bouzidi", "Lamrani", "Kadiri",
    "Ziani", "Saidi", "El Haddad", "Naciri",
    "Bennis", "Ait Lahcen", "Mouline", "El Gharbi",
    "Salhi", "Elyoussfi", "Sedrati", "Sahib"
]

# Generate uniquenames

all_names = [
    first + " " + last
    for first in first_names
    for last in last_names
]

customer_names = rng.choice(
    all_names,
    size=1000,
    replace=False
)

# Define customer segments

segments = ["Standard", "Fidele", "Premium"]

# Define  cities

cities = [
    "Agadir",
    "Casablanca",
    "Marrakech",
    "Rabat",
    "Tangier",
    "Fes",
    "Oujda",
    "Meknes"
]

# Create Customers DataFrame

customers = pd.DataFrame({
    "customer_id": range(1, 1001),

    "customer_name": customer_names,

    "segment": rng.choice(
        segments,
        size=1000,
        p=[0.60, 0.30, 0.10]
    ),

    "city": rng.choice(
        cities,
        size=1000
    )
})

# Export to SQLite

with sqlite3.connect(CLEAN_DIR / "customers.sqlite") as conn:
    customers.to_sql(
        "customers",
        conn,
        if_exists="replace",
        index=False
    )

# Display results

print("Customers generated successfully!")
print(customers.head())
print("Total customers:", len(customers))
print("Unique names:", customers["customer_name"].nunique())
print("Segment distribution:")
print(customers["segment"].value_counts())


# 4. Generate Stores

stores = pd.DataFrame({
    "store_id": range(1, 9),

    "store_name": [
        "Atlas Agadir Centre",
        "Atlas Agadir Marina",
        "Atlas Casablanca Centre",
        "Atlas Casablanca Maarif",
        "Atlas Marrakech Centre",
        "Atlas Marrakech Gueliz",
        "Atlas Rabat Centre",
        "Atlas Rabat Agdal"
    ],

    "city": [
        "Agadir",
        "Agadir",
        "Casablanca",
        "Casablanca",
        "Marrakech",
        "Marrakech",
        "Rabat",
        "Rabat"
    ],

    "region": [
        "Souss-Massa",
        "Souss-Massa",
        "Casablanca-Settat",
        "Casablanca-Settat",
        "Marrakech-Safi",
        "Marrakech-Safi",
        "Rabat-Sale-Kenitra",
        "Rabat-Sale-Kenitra"
    ]
})

# Export to JSON

stores.to_json(
    CLEAN_DIR / "stores.json",
    orient="records",
    indent=4,
    force_ascii=False
)

print("Stores generated successfully!")
print(stores)
print("Total stores:", len(stores))

# 5. Generate Sales

# Load Products
products = pd.read_excel(CLEAN_DIR / "products.xlsx")

# Load Customers
with sqlite3.connect(CLEAN_DIR / "customers.sqlite") as conn:
    customers = pd.read_sql("SELECT * FROM customers", conn)

# Load Stores
with open(CLEAN_DIR / "stores.json", "r", encoding="utf-8") as file:
    stores = pd.DataFrame(json.load(file))

print("All source data loaded successfully!")

print("Products:", len(products))
print("Customers:", len(customers))
print("Stores:", len(stores))

# Generate Orders

NUM_ORDERS = 20000

# Define seasonal periods

ramadan_periods = [
    (pd.Timestamp("2025-03-02"), pd.Timestamp("2025-03-30")),
    (pd.Timestamp("2026-02-19"), pd.Timestamp("2026-03-19"))
]

eid_fitr_periods = [
    (pd.Timestamp("2025-03-24"), pd.Timestamp("2025-03-31")),
    (pd.Timestamp("2026-03-13"), pd.Timestamp("2026-03-20"))
]

eid_adha_periods = [
    (pd.Timestamp("2025-05-31"), pd.Timestamp("2025-06-07")),
    (pd.Timestamp("2026-05-20"), pd.Timestamp("2026-05-27"))
]

summer_periods = [
    (pd.Timestamp("2025-06-01"), pd.Timestamp("2025-08-19")),
    (pd.Timestamp("2026-06-01"), pd.Timestamp("2026-08-19"))
]

school_periods = [
    (pd.Timestamp("2025-08-20"), pd.Timestamp("2025-09-15")),
    (pd.Timestamp("2026-08-20"), pd.Timestamp("2026-09-15"))
]

# Define all sales dates

all_dates = pd.date_range(
    "2025-01-01",
    "2026-11-30"
)

# Set default date weights

date_weights = np.ones(len(all_dates))

# Increase demand during seasonal periods

for start_date, end_date in ramadan_periods:
    date_weights[
        (all_dates >= start_date) & (all_dates <= end_date)
    ] = 1.10

for start_date, end_date in summer_periods:
    date_weights[
        (all_dates >= start_date) & (all_dates <= end_date)
    ] = 1.05

for start_date, end_date in eid_adha_periods:
    date_weights[
        (all_dates >= start_date) & (all_dates <= end_date)
    ] = 1.25

for start_date, end_date in eid_fitr_periods:
    date_weights[
        (all_dates >= start_date) & (all_dates <= end_date)
    ] = 1.30

for start_date, end_date in school_periods:
    date_weights[
        (all_dates >= start_date) & (all_dates <= end_date)
    ] = 1.25

# Convert weights into probabilities

date_probabilities = date_weights / date_weights.sum()


orders = pd.DataFrame({
    "order_id": range(1, NUM_ORDERS + 1),

    "customer_id": rng.choice(
        customers["customer_id"],
        size=NUM_ORDERS
    ),

    "store_id": rng.choice(
        stores["store_id"],
        size=NUM_ORDERS
    ),

    "order_date": rng.choice(
        all_dates,
        size=NUM_ORDERS,
        p=date_probabilities
    ),

    "status": rng.choice(
        ["completed", "cancelled"],
        size=NUM_ORDERS,
        p=[0.90, 0.10]
    )
})

print("Orders generated successfully!")
print(orders.head())
print("Total orders:", len(orders))
print("Status distribution:")
print(orders["status"].value_counts())

# Generate number of sales lines per order

line_counts = np.repeat(
    [1, 2, 3, 4],
    NUM_ORDERS // 4
)

# Shuffle the line counts randomly
rng.shuffle(line_counts)

# Add the number of lines to each order
orders["num_lines"] = line_counts

print("Total sales lines:", orders["num_lines"].sum())
print("Minimum lines per order:", orders["num_lines"].min())
print("Maximum lines per order:", orders["num_lines"].max())

# Group products by category

category_product_ids = {}

for category in categories:
    category_product_ids[category] = products.loc[
        products["category"] == category,
        "product_id"
    ].tolist()

# Create sales lines

sales_lines = []

line_id = 1

for index, order in orders.iterrows():

    for i in range(order["num_lines"]):

        order_date = order["order_date"]

        # Select category based on the seasonal event

        if any(start <= order_date <= end for start, end in school_periods):
            category_probabilities = [0.25, 0.10, 0.25, 0.40]

        elif any(start <= order_date <= end for start, end in eid_fitr_periods):
            category_probabilities = [0.15, 0.10, 0.40, 0.35]

        elif any(start <= order_date <= end for start, end in eid_adha_periods):
            category_probabilities = [0.35, 0.20, 0.20, 0.25]

        elif any(start <= order_date <= end for start, end in ramadan_periods):
            category_probabilities = [0.20, 0.15, 0.35, 0.30]

        elif any(start <= order_date <= end for start, end in summer_periods):
            category_probabilities = [0.20, 0.15, 0.40, 0.25]

        else:
            category_probabilities = [0.25, 0.25, 0.25, 0.25]

        # Select a category
        selected_category = rng.choice(
            categories,
            p=category_probabilities
        )

        # Select a product from the category
        product_id = rng.choice(
            category_product_ids[selected_category]
        )

        sales_lines.append({
            "line_id": line_id,
            "order_id": order["order_id"],
            "order_date": order_date,
            "product_id": product_id,
            "customer_id": order["customer_id"],
            "store_id": order["store_id"],
            "status": order["status"]
        })

        line_id += 1


# Convert the list into a DataFrame
sales = pd.DataFrame(sales_lines)

print("Sales lines created successfully!")
print(sales.head(10))
print("Total sales lines:", len(sales))
print("Unique orders:", sales["order_id"].nunique())

# Generate product quantities

sales["quantity"] = rng.integers(
    1,
    6,
    size=len(sales)
)

print("Quantity generated successfully!")
print(sales[["line_id", "product_id", "quantity"]].head(10))
print("Minimum quantity:", sales["quantity"].min())
print("Maximum quantity:", sales["quantity"].max())

# Define product margin types

margin_types = (
    ["profitable"] * 70 +
    ["low_margin"] * 30 
)

rng.shuffle(margin_types)

products["margin_type"] = margin_types


# Generate selling prices

selling_prices = []

for index, product in products.iterrows():

    cost = product["unit_cost_mad"]

    if product["margin_type"] == "profitable":
        price = rng.uniform(cost * 1.20, cost * 1.60)

    else:
        price = rng.uniform(cost * 1.01, cost * 1.10)

    selling_prices.append(round(price, 2))


products["unit_price_mad"] = selling_prices


# Assign selling prices to sales lines

sales["unit_price_mad"] = sales["product_id"].map(
    products.set_index("product_id")["unit_price_mad"]
)

print("Selling prices generated successfully!")
print(sales[["product_id", "unit_price_mad"]].head(10))

# Generate discount rates

sales["discount_rate"] = rng.choice(
    [0, 0.05, 0.10, 0.15, 0.20,
     0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90, 1.00],
    size=len(sales),
    p=[0.50, 0.10, 0.10, 0.10, 0.10,
       0.02, 0.02, 0.02, 0.01, 0.01, 0.01, 0.005, 0.005]
)

print("Discount rates generated successfully!")
print(sales[["line_id", "unit_price_mad", "discount_rate"]].head(10))

print("Minimum discount:", sales["discount_rate"].min())
print("Maximum discount:", sales["discount_rate"].max())

# Arrange sales columns

sales = sales[
    [
        "line_id",
        "order_id",
        "order_date",
        "product_id",
        "customer_id",
        "store_id",
        "quantity",
        "unit_price_mad",
        "discount_rate",
        "status"
    ]
]

# Save sales data to CSV

sales.to_csv(
    CLEAN_DIR / "sales.csv",
    index=False
)

print("Sales dataset generated successfully!")
print("Total sales lines:", len(sales))
print("Total orders:", sales["order_id"].nunique())

