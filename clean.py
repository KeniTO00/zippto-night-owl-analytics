#!/usr/bin/env python3
"""Deterministic Zippto Night Owl cleaning pipeline."""
from pathlib import Path
import json
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
ZIP_PATH = ROOT / "1797833337810-zippto_night_owl_v1.1.zip"
OUT = ROOT / "data" / "processed"
OUT.mkdir(parents=True, exist_ok=True)

def read_csv(z, name):
    return pd.read_csv(z.open(name))

def audit_step(log, step, before, after, note):
    log.append({"step": step, "rows_before": int(before), "rows_after": int(after),
                "rows_removed": int(before-after), "note": note})

def main():
    import zipfile
    with zipfile.ZipFile(ZIP_PATH) as z:
        raw = read_csv(z, "orders.csv")
        customers = read_csv(z, "customers.csv")
        stores = read_csv(z, "stores.csv")
        riders = read_csv(z, "riders.csv")
        assignment = read_csv(z, "experiment_assignment.csv")

    log = []
    raw_columns = raw.columns.tolist()
    raw_row_count = len(raw)
    audit_step(log, "raw_load", len(raw), len(raw), "Original orders.csv rows")

    # Preserve raw UTC row count for Q11, before any cleaning.
    raw_utc_rows = int(raw["created_at"].astype(str).str.endswith("Z").sum())

    # Parse explicitly UTC Z rows as UTC->IST; app naive timestamps are IST.
    stamp = raw["created_at"].astype(str)
    utc_mask = stamp.str.endswith("Z")
    parsed = pd.to_datetime(stamp, errors="coerce", utc=True)
    parsed.loc[~utc_mask] = pd.to_datetime(stamp.loc[~utc_mask], errors="coerce").dt.tz_localize("Asia/Kolkata").dt.tz_convert("UTC")
    raw["created_at_ist"] = parsed.dt.tz_convert("Asia/Kolkata")
    if raw["created_at_ist"].isna().any():
        raise ValueError(f"Unparseable created_at rows: {raw['created_at_ist'].isna().sum()}")

    # Normalize city labels from known source aliases.
    city_map = {
        "bengaluru":"Bengaluru", "bengaluru ":"Bengaluru", "bangalore":"Bengaluru", "blr":"Bengaluru",
        "mumbai":"Mumbai", "bombay":"Mumbai",
        "gurugram":"Gurugram", "gurgaon":"Gurugram",
        "hyderabad":"Hyderabad", "hyderabad ":"Hyderabad", "hyd":"Hyderabad"
    }
    raw["city_raw"] = raw["city"]
    raw["city"] = raw["city"].astype(str).str.strip().str.lower().map(city_map)
    if raw["city"].isna().any():
        raise ValueError(f"Unmapped city values: {raw.loc[raw.city.isna(),'city_raw'].unique()}")

    # Exact duplicates: same full raw record repeated.
    before = len(raw)
    raw = raw.drop_duplicates(subset=raw_columns + ["city_raw"], keep="first").copy()
    audit_step(log, "exact_duplicate_rows", before, len(raw), "Drop exact duplicate source rows; normalized fields excluded from exact comparison")

    # Separate refunds; refund order IDs are parent IDs with -R suffix.
    refunds = raw.loc[raw.status.eq("REFUNDED")].copy()
    refunds["parent_order_id"] = refunds["order_id"].astype(str).str.replace(r"-R$", "", regex=True)
    original = raw.loc[~raw.status.eq("REFUNDED")].copy()
    audit_step(log, "refund_rows_separated", len(raw), len(original), f"{len(refunds)} negative refund events preserved in separate ledger and parent-linked")

    # Logical duplicates: one original business order per order_id; duplicated app/legacy copies
    # must agree on material attributes and normalized timestamp.
    before = len(original)
    material = ["customer_id","store_id","rider_id","city","created_at_ist","status","gmv","discount",
                "delivery_fee","promised_minutes","delivered_minutes","is_test"]
    conflicts = original.groupby("order_id")[material].nunique(dropna=False).gt(1).any(axis=1)
    if conflicts.any():
        raise ValueError(f"Conflicting logical duplicate order IDs: {conflicts[conflicts].index[:20].tolist()}")
    original = original.sort_values(["order_id","source_system"]).drop_duplicates("order_id", keep="first")
    audit_step(log, "logical_duplicate_order_rows", before, len(original), "One row per order_id after material-field and normalized-time agreement check")

    # Exclude test/internal orders and non-delivered order statuses.
    before = len(original)
    original = original.loc[~original["is_test"].astype(bool)].copy()
    audit_step(log, "test_internal_orders", before, len(original), "Exclude is_test=True")

    before = len(original)
    delivered = original.loc[original.status.eq("DELIVERED")].copy()
    audit_step(log, "non_delivered_statuses", before, len(delivered), "Q1-Q9 scope is delivered orders only; cancelled rows excluded")

    # Verify dimension integrity.
    for key, dim in [("customer_id", customers), ("store_id", stores), ("rider_id", riders)]:
        missing = set(delivered[key]) - set(dim.iloc[:,0])
        if missing:
            raise ValueError(f"Unmatched {key}: {len(missing)}")

    refund_by_parent = refunds.groupby("parent_order_id", as_index=False).agg(refund_gmv=("gmv","sum"))
    delivered = delivered.merge(refund_by_parent, left_on="order_id", right_on="parent_order_id", how="left")
    delivered["refund_gmv"] = delivered["refund_gmv"].fillna(0.0).abs()
    delivered.drop(columns=["parent_order_id"], inplace=True)
    delivered["net_gmv"] = delivered["gmv"] - delivered["refund_gmv"]
    delivered["hour_ist"] = delivered["created_at_ist"].dt.hour
    delivered["hour_band"] = delivered["hour_ist"].map(lambda h: "Night" if 0 <= h < 4 else "Day")
    delivered["week_since_launch"] = ((delivered["created_at_ist"] - pd.Timestamp("2026-09-28", tz="Asia/Kolkata")).dt.days // 7 + 1)
    delivered["since_launch"] = delivered["created_at_ist"] >= pd.Timestamp("2026-09-28 00:00:00", tz="Asia/Kolkata")
    delivered["on_time"] = delivered["delivered_minutes"] <= delivered["promised_minutes"]

    # Refund reconciliation: every refund must map to a parent order and be negative GMV.
    if not refunds["parent_order_id"].isin(original["order_id"]).all():
        raise ValueError("Refund row with no parent order")
    if not (refunds["gmv"] < 0).all():
        raise ValueError("Refund row has non-negative GMV")

    try:
        delivered.to_parquet(OUT / "cleaned_orders.parquet", index=False)
        export_format = "parquet"
    except ImportError:
        # The pipeline still runs in minimal environments; install pyarrow to produce
        # the required Parquet artifact. CSV fallback is for local verification only.
        delivered.to_csv(OUT / "cleaned_orders_fallback.csv", index=False)
        export_format = "csv_fallback (install pyarrow for parquet)"
    refunds.to_csv(OUT / "refunds_linked.csv", index=False)
    pd.DataFrame(log).to_csv(OUT / "cleaning_audit.csv", index=False)
    (OUT / "metadata.json").write_text(json.dumps({
        "raw_rows": int(raw_row_count),
        "raw_utc_rows": raw_utc_rows,
        "delivered_clean_rows": int(len(delivered)),
        "refund_rows": int(len(refunds)),
        "refund_parent_links": int(refunds["parent_order_id"].isin(original["order_id"]).sum()),
        "export_format": export_format
    }, indent=2))
    print(pd.DataFrame(log).to_string(index=False))
    print(f"Raw UTC-stamped rows: {raw_utc_rows}")
    print(f"Clean delivered orders: {len(delivered)}")
    print(f"Refund rows linked: {len(refunds)} / {refunds['parent_order_id'].isin(original['order_id']).sum()}")

if __name__ == "__main__":
    main()
