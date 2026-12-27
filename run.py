"""Build the SQLite database from data/raw, run sql/*.sql, write outputs/ and the dashboard extract."""
import json, sqlite3, re
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).parent
RAW, OUT = ROOT / "data" / "raw", ROOT / "outputs"
OUT.mkdir(exist_ok=True)

def connect():
    con = sqlite3.connect(ROOT / "zippto.db")
    orders = pd.read_csv(RAW / "orders.csv.gz", dtype={"is_test": str})
    orders.to_sql("raw_orders", con, if_exists="replace", index=False)
    for name, file in [("stores", "stores"), ("customers", "customers"),
                       ("experiment_assignment", "experiment_assignment"), ("rider_cost", "cost_rider_by_hour")]:
        pd.read_csv(RAW / f"{file}.csv", dtype={"night_enabled": str}).to_sql(name, con, if_exists="replace", index=False)
    c = json.loads((RAW / "cost_sheet.json").read_text())
    pd.DataFrame([{"margin": c["gross_margin_on_goods"], "packaging": c["packaging_cost_per_order"],
                   "night_store_cost": c["night_store_cost_per_store_per_night_inr"]}]
                 ).to_sql("cost_sheet", con, if_exists="replace", index=False)
    return con

def queries(path):
    parts = re.split(r"^-- name: (\w+).*$", path.read_text(), flags=re.M)
    return dict(zip(parts[1::2], (p.strip() for p in parts[2::2])))

def main():
    con = connect()
    con.executescript((ROOT / "sql" / "01_clean.sql").read_text())
    for f in ["02_questions.sql", "03_unit_economics.sql"]:
        for name, sql in queries(ROOT / "sql" / f).items():
            df = pd.read_sql(sql, con)
            df.to_csv(OUT / f"{name}.csv", index=False)
            print(f"\n== {name}\n{df.to_string(index=False)}")
    cols = ("order_id, customer_id, store_id, city, ist, week, hour, since_launch, is_night, experiment_group, "
            "gmv, refund, discount, net_revenue, rider_cost, packaging_cost, store_cost, on_time")
    pd.read_sql(f"SELECT {cols} FROM orders", con).to_csv(ROOT / "data" / "dashboard.csv.gz", index=False)
    con.commit()

if __name__ == "__main__":
    main()
