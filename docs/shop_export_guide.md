# Use your own shop data

CommerceLab reads one CSV with 14 columns. Download the template from the app sidebar, or open [events_template.csv](../data/template/events_template.csv). Its rows are made-up examples, so delete them before adding your own. Each field is explained in the [data dictionary](data_dictionary.md).

## What an order export can and cannot show

An order export lists sales, not visits. It gives you revenue, products, repeat buying and customer segments. Visitor conversion shows `n/a`, and the funnel only has its purchase step, because the shop file does not say who visited. Those need `session_start` rows from an analytics tool such as GA4.

## Column mapping

| CommerceLab column | Shopify orders export | If your shop has no such field |
|---|---|---|
| `event_date`, `event_timestamp` | `Created at` | Required. Use `2026-01-05` and `2026-01-05T09:08:00Z` |
| `event_name` | always `purchase` | `purchase` |
| `user_pseudo_id` | a number made from `Email` | One code per customer. Do not use names or emails |
| `session_id` | `Name` (order number) | The order number |
| `channel` | not used | `Unassigned` |
| `country` | `Shipping Country`, then `Billing Country` | Leave blank; the app shows `Unknown` |
| `device_category` | not in the export | `unknown` |
| `transaction_id` | `Name` | The order number, the same on every row of one order |
| `item_id`, `item_name` | `Lineitem sku`, `Lineitem name` | Use the product name for both |
| `quantity`, `price` | `Lineitem quantity`, `Lineitem price` | Whole number, and price for one unit without symbols or thousands separators |
| `currency` | `Currency` | A code such as `USD` |

Use one row per product in an order. The Shopify names come from [Shopify's export help page](https://help.shopify.com/en/manual/fulfillment/managing-orders/exporting-orders). For another shop system, change the names in the script to match your file.

## Convert a Shopify orders export

Save this as `convert_orders.py` next to `orders_export.csv`, then run it with the Python from this project's `.venv`. It writes `commercelab_events.csv`, which you can upload in the app.

```python
import pandas as pd

orders = pd.read_csv("orders_export.csv", dtype=str, keep_default_na=False).replace("", pd.NA)

# Shopify leaves order details blank on the second and later products of an order.
details = ["Created at", "Currency", "Email", "Shipping Country", "Billing Country"]
orders[details] = orders.groupby("Name")[details].ffill()

when = pd.to_datetime(orders["Created at"], utc=True)
customer = orders["Email"].str.strip().str.lower().fillna(orders["Name"])

events = pd.DataFrame({
    "event_date": when.dt.strftime("%Y-%m-%d"),
    "event_timestamp": when.dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
    "event_name": "purchase",
    "user_pseudo_id": [f"customer_{n + 1}" for n in pd.factorize(customer)[0]],
    "session_id": orders["Name"],
    "channel": "Unassigned",
    "country": orders["Shipping Country"].fillna(orders["Billing Country"]),
    "device_category": "unknown",
    "transaction_id": orders["Name"],
    "item_id": orders["Lineitem sku"].fillna(orders["Lineitem name"]),
    "item_name": orders["Lineitem name"],
    "quantity": orders["Lineitem quantity"],
    "price": orders["Lineitem price"],
    "currency": orders["Currency"].fillna("Unknown"),
})
events.to_csv("commercelab_events.csv", index=False)
print(f"Wrote {len(events)} rows")
```

The script was tested on a small made-up file with Shopify's column names, not on a real shop's export.

## Before you trust the numbers

- Remove test, cancelled, unpaid and refunded orders first. The script keeps every row.
- Revenue is quantity times price. It leaves out discounts, tax, shipping and refunds.
- Dates are in UTC, so a late-night order can move to the next or previous day.
- Country code `NA` (Namibia) is read as blank. Write `Namibia` in full.
- An order without an email counts as its own customer.
- The converted file has no emails or names, but the original export does. Keep that file private.
