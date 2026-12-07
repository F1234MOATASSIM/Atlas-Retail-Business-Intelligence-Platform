## 1. Introduction

This document describes the structure, attributes, and data types
of the four data sources used in the Retail BI project.

## 2. Sales Data

Source file: `sales.csv`

| Column | Data Type | Description |
|---|---|---|
| line_id | int | Unique identifier of a sales line |
| order_id | int | Unique identifier of an order |
| order_date | date | Date of the order |
| product_id | int | Product identifier |
| customer_id | int | Customer identifier |
| store_id | int | Store identifier |
| quantity | int | Quantity sold |
| unit_price_mad | float | Unit selling price in MAD |
| discount_rate | float | Discount rate between 0 and 1 |
| status | str | Order status |

## 3. Products Data

Source file: `products.xlsx`

| Column | Data Type | Description |
| ---|---|---|
| product_id | int | Identifiant produit |
| product_name | str | Nom produit |
| category | str | Catégorie |
| unit_cost_mad | float | Coût unitaire |

## 4. Customers Data

Source file: `customers.sqlite`

| column | Data Type | Description | 
|---|---|---|
| customer_id | int | Identifiant client |
| customer_name | str | Nom client |
| segment | str | Segment client |
| city | str | Ville |

## 5. Stores Data

Source file: `stores.json`

| column | Data Type | Description |
|---|---|---|
| store_id | int | Identifiant magasin |
| store_name | str | Nom magasin |
| city | str | Ville |
| region | str | Région |
