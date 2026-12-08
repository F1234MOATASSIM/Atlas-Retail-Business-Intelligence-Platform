# script de verification 
import pandas as pd

d = pd.read_csv("data/source/dirty/sales_dirty.csv")

print("Total lines:", len(d))  #	50 100
print("Exact duplicates:", d.duplicated().sum())  #100
print("Missing dates:", d["order_date"].isna().sum()) #	50
print("Quantity <= 0:", (d["quantity"] <= 0).sum()) #	50
print("Discount > 1:", (d["discount_rate"] > 1).sum()) #	50
print("Product 101:", (d["product_id"] == 101).sum()) #	50
print("Customer 1001:", (d["customer_id"] == 1001).sum()) #	50
print("Store 9:", (d["store_id"] == 9).sum())#	50

n_cust = d.groupby("order_id")["customer_id"].nunique() #	50
conflicts = n_cust[n_cust > 1]
print("Orders with conflicting customers:", len(conflicts))#	50
print("Lines in those orders:", d["order_id"].isin(conflicts.index).sum()) # N entre 150 et 200
print("Cancelled lines:", (d["status"] == "cancelled").sum()) #C environ 5000