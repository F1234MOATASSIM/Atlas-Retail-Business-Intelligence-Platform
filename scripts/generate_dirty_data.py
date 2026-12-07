
import pandas as pd
import numpy as np
from pathlib import Path

# Project paths
BASE_DIR = Path(__file__).resolve().parent.parent

CLEAN_DIR = BASE_DIR / "data" / "source" / "clean"
DIRTY_DIR = BASE_DIR / "data" / "source" / "dirty"

DIRTY_DIR.mkdir(parents=True, exist_ok=True)

# Reproducibility
rng = np.random.default_rng(42)

# Load clean sales data
sales = pd.read_csv(CLEAN_DIR / "sales.csv")

# Create a copy
dirty_sales = sales.copy()


# 1. Add conflicting customer IDs

completed_sales = dirty_sales[
    dirty_sales["status"] == "completed"
]

order_counts = completed_sales["order_id"].value_counts()

multi_line_orders = order_counts[
    order_counts >= 3
].index.to_numpy()

conflict_order_ids = rng.choice(
    multi_line_orders,
    size=50,
    replace=False
)

conflicting_indices = []

for order_id in conflict_order_ids:

    order_index = dirty_sales[
        dirty_sales["order_id"] == order_id
    ].index[0]

    conflicting_indices.append(order_index)

    original_customer_id = dirty_sales.loc[
        order_index, "customer_id"
    ]

    if original_customer_id == 1:
        dirty_sales.loc[order_index, "customer_id"] = 2
    else:
        dirty_sales.loc[order_index, "customer_id"] = 1

# 2. Select 50 single-line orders for invalid customer IDs

single_line_orders = order_counts[
    order_counts == 1
].index.to_numpy()

invalid_customer_orders = rng.choice(
    single_line_orders,
    size=50,
    replace=False
)

invalid_customer_indices = dirty_sales[
    dirty_sales["order_id"].isin(invalid_customer_orders)
].index.to_numpy()


# 3. Select 250 other different completed orders

available_rows = dirty_sales[
    (dirty_sales["status"] == "completed") &
    (~dirty_sales["order_id"].isin(conflict_order_ids)) &
    (~dirty_sales["order_id"].isin(invalid_customer_orders))
].drop_duplicates(subset="order_id")

selected_indices = rng.choice(
    available_rows.index.to_numpy(),
    size=250,
    replace=False
)


# 4. Separate anomaly groups

missing_date_indices = selected_indices[0:50]
invalid_quantity_indices = selected_indices[50:100]
invalid_discount_indices = selected_indices[100:150]
invalid_product_indices = selected_indices[150:200]
invalid_store_indices = selected_indices[200:250]


# 5. Add missing dates

dirty_sales.loc[missing_date_indices, "order_date"] = np.nan


# 6. Add invalid quantities

dirty_sales.loc[invalid_quantity_indices, "quantity"] = 0


# 7. Add invalid discounts

dirty_sales.loc[invalid_discount_indices, "discount_rate"] = 1.5


# 8. Add invalid product IDs

dirty_sales.loc[invalid_product_indices, "product_id"] = 101


# 9. Add invalid customer IDs

dirty_sales.loc[invalid_customer_indices, "customer_id"] = 1001


# 10. Add invalid store IDs

dirty_sales.loc[invalid_store_indices, "store_id"] = 9


# 11. Get all orders containing anomalies

anomaly_indices = np.concatenate([
    conflicting_indices,
    invalid_customer_indices,
    selected_indices
])

anomaly_order_ids = dirty_sales.loc[
    anomaly_indices, "order_id"
].unique()

duplicate_candidates = sales[
    (sales["status"] == "completed") &
    (~sales["order_id"].isin(anomaly_order_ids))
]

duplicate_rows = duplicate_candidates.sample(
    n=100,
    random_state=49
)

dirty_sales = pd.concat(
    [dirty_sales, duplicate_rows],
    ignore_index=True
)


# 12. Save dirty sales data

dirty_sales.to_csv(
    DIRTY_DIR / "sales_dirty.csv",
    index=False
)

print("Dirty sales dataset generated successfully!")
print("Total dirty sales lines:", len(dirty_sales))

