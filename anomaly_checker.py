import sqlite3
import pandas as pd


def check_order_anomalies(
    product_id: int,
    requested_qty: int,
    quoted_price: float | None = None,
    customer_id: int | None = None,
    db_path: str = "wholesale.db",
) -> dict:
    conn = sqlite3.connect(db_path)

    inv_df = pd.read_sql_query(
        "SELECT * FROM inventory WHERE product_id = ?",
        conn,
        params=(product_id,),
    )

    if inv_df.empty:
        conn.close()
        return {
            "status": "FLAGGED",
            "product_id": product_id,
            "requested_qty": requested_qty,
            "anomalies": [f"Unknown product_id: {product_id} not found in inventory."],
            "recommended_action": "Hold order and confirm SKU / product catalog entry with buyer.",
        }

    item = inv_df.iloc[0]
    stock_qty = int(item["stock_qty"])
    catalog_price = float(item["product_price"])
    threshold = int(
        item["recorder_threshold"]
        if "recorder_threshold" in item and pd.notna(item["recorder_threshold"])
        else item.get("reorder_threshold", 25)
    )
    max_normal_qty = int(item.get("max_normal_qty", 100))

    anomalies = []

    if requested_qty <= 0:
        anomalies.append(f"Invalid requested quantity: {requested_qty}.")

    if requested_qty > stock_qty:
        anomalies.append(
            f"Insufficient stock: requested {requested_qty}, only {stock_qty} available."
        )
    else:
        remaining_stock = stock_qty - requested_qty
        if remaining_stock < threshold:
            anomalies.append(
                f"Low stock warning: remaining stock ({remaining_stock}) will fall below threshold ({threshold})."
            )

    if requested_qty > max_normal_qty:
        anomalies.append(
            f"Quantity spike: requested {requested_qty} exceeds normal max order threshold ({max_normal_qty})."
        )

    if quoted_price is not None and not pd.isna(quoted_price):
        if abs(float(quoted_price) - catalog_price) > 0.01:
            anomalies.append(
                f"Price mismatch: quoted ${float(quoted_price):.2f} vs catalog price ${catalog_price:.2f}."
            )

    if customer_id is not None:
        hist_df = pd.read_sql_query(
            'SELECT "Order Item Quantity" AS qty FROM orders WHERE "Customer Id" = ?',
            conn,
            params=(customer_id,),
        )
        if not hist_df.empty:
            avg_qty = hist_df["qty"].mean()
            if requested_qty > avg_qty * 3:
                anomalies.append(
                    f"Customer order spike: requested {requested_qty} is >3x customer average ({avg_qty:.1f})."
                )

    conn.close()

    status = "FLAGGED" if anomalies else "APPROVED"
    action = (
        "Route to ops review and draft clarification/backorder reply."
        if anomalies
        else "Proceed to sales order creation and reserve stock."
    )

    return {
        "status": status,
        "product_id": int(product_id),
        "product_name": item["product_name"],
        "requested_qty": int(requested_qty),
        "available_stock": stock_qty,
        "catalog_price": catalog_price,
        "anomalies": anomalies,
        "recommended_action": action,
    }


if __name__ == "__main__":
    conn = sqlite3.connect("wholesale.db")
    sample_skus = pd.read_sql_query(
        "SELECT product_id, product_name, product_price, stock_qty FROM inventory LIMIT 3",
        conn,
    )
    conn.close()

    print("Sample SKUs in wholesale.db:")
    print(sample_skus.to_string(index=False))

    if not sample_skus.empty:
        first_id = int(sample_skus.iloc[0]["product_id"])
        print(r"\nTest 1 (Normal/Small Order):")
        print(check_order_anomalies(product_id=first_id, requested_qty=2))

        print(r"\nTest 2 (Spike + Price Mismatch):")
        print(
            check_order_anomalies(
                product_id=first_id,
                requested_qty=500,
                quoted_price=1.00,
            )
        )

    # Optional interactive user input
    try:
        user_pid = int(input("\nEnter Product ID to check (e.g. 1360): ").strip())
        user_qty = int(input("Enter Requested Quantity: ").strip())
        print("\nCustom User Check:")
        print(check_order_anomalies(product_id=user_pid, requested_qty=user_qty))
    except ValueError:
        print("Skipping custom input (invalid number entered).")