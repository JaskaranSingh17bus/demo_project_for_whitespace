import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

# load the data-set
df  = pd.read_csv("DataCoSupplyChainDataset.csv", encoding='latin1')
# print(f"First 5 rows:\n{df.head()}")
# print(f"Data info:\n{df.info()}")
# print(f"Data description:\n{df.describe()}")

print("First 5 rows of the data-set:")
print(df.head())

print("\nData-set information")
print(df.info())

print("\Data-set description")
print(df.describe())

#checking the missing values
print("\nMissing values in Data-set:")
print(df.isnull().sum())

# we are dropping "Product Description" because it has almost 100% missing values.
df.drop(columns = ["Product Description", "Order Zipcode"], inplace = True)

# now we have succesfully dropped/removed Product Description and we are also removing Order Zipcode

# now we are going to fill the missing values like "customer Lname" , "customer zipcode".

df["Customer Lname"] = df["Customer Lname"].fillna("unknown")
zip_mode = df["Customer Zipcode"].mode()[0]
df["Customer Zipcode"] = df["Customer Zipcode"].fillna(zip_mode)

#checking the dataset again 
print("this is the new clean data")
print(df.isnull().sum())

df.to_csv("cleaned_data.csv", index = False)
print("Cleaned data has been saved to cleaned_data.csv file")