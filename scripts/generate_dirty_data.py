import pandas as pd
import numpy as np
from pathlib import Path

# Define project directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Define data directories
CLEAN_DIR = BASE_DIR / "data" / "source" / "clean"
DIRTY_DIR = BASE_DIR / "data" / "source" / "dirty"

# Create dirty directory if it does not exist
DIRTY_DIR.mkdir(parents=True, exist_ok=True)

# Set random seed for reproducibility
rng = np.random.default_rng(42)

# Load clean sales data
sales = pd.read_csv(CLEAN_DIR / "sales.csv")

# Create a copy of sales data
dirty_sales = sales.copy()

print("Clean sales data loaded successfully!")
print("Total sales lines:", len(dirty_sales))


# Add missing dates

missing_date_indices = dirty_sales.sample(
    n=50,
    random_state=43
).index

dirty_sales.loc[missing_date_indices, "order_date"] = np.nan


# Add invalid quantities

invalid_quantity_indices = dirty_sales.sample(
    n=50,
    random_state=44
).index

dirty_sales.loc[invalid_quantity_indices, "quantity"] = 0


# Add invalid discount rates

invalid_discount_indices = dirty_sales.sample(
    n=50,
    random_state=45
).index

dirty_sales.loc[invalid_discount_indices, "discount_rate"] = 1.5


# Add invalid product IDs

invalid_product_indices = dirty_sales.sample(
    n=50,
    random_state=46
).index

dirty_sales.loc[invalid_product_indices, "product_id"] = 101

# Add invalid customer IDs

invalid_customer_indices = dirty_sales.sample(
    n=50,
    random_state=47
).index

dirty_sales.loc[invalid_customer_indices, "customer_id"] = 1001

# Add invalid store IDs

invalid_store_indices = dirty_sales.sample(
    n=50,
    random_state=48
).index

dirty_sales.loc[invalid_store_indices, "store_id"] = 9


# Add conflicting order IDs

# Get the original customer of order 1
original_customer_id = sales.loc[
    sales["order_id"] == 1, "customer_id"
].iloc[0]

# Choose another valid customer ID
conflicting_customer_id = original_customer_id % 1000 + 1

# Select 50 rows from other orders
conflicting_indices = dirty_sales[
    (dirty_sales["order_id"] != 1) &
    (dirty_sales["customer_id"].between(1, 1000))
].sample(n=50, random_state=49).index

# Assign order 1 to these rows with another customer
dirty_sales.loc[conflicting_indices, "order_id"] = 1
dirty_sales.loc[conflicting_indices, "customer_id"] = conflicting_customer_id


# Add duplicate rows

duplicate_rows = dirty_sales.sample(
    n=100,
    random_state=42
)

dirty_sales = pd.concat(
    [dirty_sales, duplicate_rows],
    ignore_index=True
)

# Save dirty sales data

dirty_sales.to_csv(
    DIRTY_DIR / "sales_dirty.csv",
    index=False
)

print("Dirty sales dataset generated successfully!")
print("Total dirty sales lines:", len(dirty_sales))