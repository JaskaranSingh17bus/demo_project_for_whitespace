import sqlite3
import pandas as pd
import numpy as np

df =  pd.read_csv("cleaned_data.csv", encoding='latin1')
# print(df.isnull().sum())

inventory = (
    df[["Product Card Id", "Product Name", "Category Name", "Product Price"]].drop_duplicates(subset = ["Product Card Id"]).rename(
columns = {
        "Product Card Id" : "product_id",
        "Product Name" : "product_name",
        "Category Name" : "category_name",
        "Product Price" : "product_price"
    }
    )
    .copy()
)  

np.random.seed(42)
inventory["stock_qty"] = np.random.randint(0, 200, size=len(inventory))
inventory["recorder_threshold"] = 25
inventory["max_normal_qty"] = 100

conn = sqlite3.connect("wholesale.db")
inventory.to_sql("inventory", conn, if_exists="replace", index=False)

order_samples = df[
    [
     "Order Id", "Customer Id", "Product Card Id", "Order Item Quantity", "Order Item Discount", "Order Item Discount Rate", "Order Status",
    ]
].head(10000)

order_samples.to_sql("orders", conn, if_exists="replace", index=False)
conn.close()

print("\nSaved wholesale.db succesfully!")
print(inventory[["product_id", "product_name", "product_price", "stock_qty"]].head(5).to_string(index=False))