#1 imports, constantes, lecture du snapshot
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from .config import Config
from .exceptions import SourceNotFoundError, ValidationError
from .utils import log_event, timed
import json 

KEY_COLUMNS = ["line_id", "order_id", "product_id", "customer_id", "store_id"]

# Rounding policy: money is handled as INTEGER CENTIMES (no float errors).
CENTS_PER_MAD = 100
RATE_SCALE = 10_000      # discount rate stored with 4 decimals (0.25 -> 2500)


def latest_snapshot(raw_dir: Path) -> Path:
    """Most recent raw snapshot (folder names start with a timestamp)."""
    folders = sorted(p for p in raw_dir.glob("*") if p.is_dir())
    if not folders:
        raise SourceNotFoundError(f"no raw snapshot found in {raw_dir}")
    return folders[-1]


def read_snapshot(folder: Path) -> dict[str, pd.DataFrame]:
    tables = {}
    for name in ("sales", "products", "customers", "stores"):
        path = folder / f"{name}.parquet"
        if not path.is_file():
            raise SourceNotFoundError(f"[{name}] snapshot file not found: {path}")
        tables[name] = pd.read_parquet(path)
    return tables



#2 Fonctions de nettoyage 
def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """' Order ID ' -> 'order_id'."""
    out = df.copy()
    out.columns = (out.columns.str.strip().str.lower()
                   .str.replace(r"\s+", "_", regex=True))
    return out


def strip_text(df: pd.DataFrame) -> pd.DataFrame:
    """Remove leading/trailing spaces in all text columns."""
    out = df.copy()
    for col in out.select_dtypes(include=["object", "string"]).columns:
        out[col] = out[col].str.strip()
    return out


def to_int(series: pd.Series) -> pd.Series:
    """Parse to integer. Anything that is not a whole number becomes missing (NA)."""
    numbers = pd.to_numeric(series, errors="coerce")
    return numbers.where(numbers % 1 == 0).astype("Int64")




#3 les dimensions (clés validées avant toute jointure)
def _check_dimension(df: pd.DataFrame, key: str, name: str) -> None:
    if df[key].isna().any():
        raise ValidationError(f"[{name}] null values in key '{key}'")
    duplicated = df[key].duplicated()
    if duplicated.any():
        raise ValidationError(
            f"[{name}] duplicated '{key}': {df.loc[duplicated, key].tolist()[:5]}"
        )


def clean_products(raw: pd.DataFrame) -> pd.DataFrame:
    df = strip_text(normalize_columns(raw))
    df["product_id"] = to_int(df["product_id"])
    df["category"] = (df["category"].str.replace(r"\s+", " ", regex=True)
                      .str.title())                     # standardized labels
    df["unit_cost_mad"] = pd.to_numeric(df["unit_cost_mad"], errors="coerce")
    _check_dimension(df, "product_id", "products")
    if not (df["unit_cost_mad"] >= 0).all():            # also catches missing
        raise ValidationError("[products] unit_cost_mad must be >= 0")
    df["product_id"] = df["product_id"].astype("int64")
    return df


def clean_customers(raw: pd.DataFrame) -> pd.DataFrame:
    df = strip_text(normalize_columns(raw))
    df["customer_id"] = to_int(df["customer_id"])
    _check_dimension(df, "customer_id", "customers")
    df["customer_id"] = df["customer_id"].astype("int64")
    return df


def clean_stores(raw: pd.DataFrame) -> pd.DataFrame:
    df = strip_text(normalize_columns(raw))
    df["store_id"] = to_int(df["store_id"])
    _check_dimension(df, "store_id", "stores")
    df["store_id"] = df["store_id"].astype("int64")
    return df


#4 préparer les ventes (parser les types)
def _prepare_sales(raw_sales: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    raw = normalize_columns(raw_sales)
    typed = strip_text(raw)

    typed["status"] = typed["status"].str.lower()
    for col in KEY_COLUMNS + ["quantity"]:
        typed[col] = to_int(typed[col])
    typed["order_date"] = pd.to_datetime(
    typed["order_date"],
    format="%Y-%m-%d",
    errors="coerce",
)
    typed["unit_price_mad"] = pd.to_numeric(typed["unit_price_mad"], errors="coerce")
    typed["discount_rate"] = pd.to_numeric(typed["discount_rate"], errors="coerce")
    return raw, typed


# 5 résultat de la transformation
@dataclass(frozen=True)
class TransformResult:
    snapshot: str
    fact_lines: pd.DataFrame        # accepted completed lines + money
    rejected: pd.DataFrame          # quarantine, with reject_reason
    cancelled: pd.DataFrame         # cancelled lines, reported separately
    products: pd.DataFrame
    customers: pd.DataFrame
    stores: pd.DataFrame
    counts: dict[str, int]          # raw / duplicates / cancelled / rejected / accepted
    rejection_counts: dict[str, int]


# 6 doublons, quarantaine, annulées
def transform_sales(raw_sales: pd.DataFrame, products: pd.DataFrame,
                    customers: pd.DataFrame, stores: pd.DataFrame,
                    config: Config, snapshot: str = "") -> TransformResult:
    raw, df = _prepare_sales(raw_sales)
    n_raw = len(df)

    # 1. Remove exact duplicates (keep the first copy)
    is_duplicate = df.duplicated(keep="first")
    n_duplicates = int(is_duplicate.sum())
    df = df[~is_duplicate]
    raw = raw.loc[df.index]

    # 2. Rejection reasons: one per row, first matching rule wins
    reasons = pd.Series(pd.NA, index=df.index, dtype="object")
    is_completed = df["status"] == "completed"

    def flag(mask, reason: str, completed_only: bool = True) -> None:
        mask = pd.Series(mask, index=df.index).fillna(False).astype(bool)
        target = mask & reasons.isna()          # only rows without a reason yet
        if completed_only:
            target &= is_completed
        reasons[target] = reason

    # 2a. Rules for ALL rows (keys and status)
    flag(df[KEY_COLUMNS].isna().any(axis=1), "missing_key", completed_only=False)
    flag(df["line_id"].duplicated(keep=False), "conflicting_line_id",
         completed_only=False)
    flag(~df["status"].isin(config.valid_statuses), "invalid_status",
         completed_only=False)

    # 2b. Cancelled orders are valid operational records:
    #     set aside and reported separately (not validated further)
    # is_cancelled = (df["status"] == "cancelled") & reasons.isna() 

    # 2c. Business validity rules (completed lines only)
    start, end = pd.Timestamp(config.date_start), pd.Timestamp(config.date_end)
    flag(df["order_date"].isna(), "invalid_date")
    flag(~df["order_date"].between(start, end), "date_out_of_range")
    flag(~(df["quantity"] >= 1).fillna(False), "invalid_quantity")
    flag(~(df["unit_price_mad"] >= 0), "invalid_price")
    flag(~df["discount_rate"].between(0, 1), "invalid_discount")

    # 2d. Orphan references (key not found in the dimension)
    flag(~df["product_id"].isin(products["product_id"]), "unknown_product_id")
    flag(~df["customer_id"].isin(customers["customer_id"]), "unknown_customer_id")
    flag(~df["store_id"].isin(stores["store_id"]), "unknown_store_id")

    # 2e. Order coherence: all lines of an order must share the same
    #     customer, date, store and status (specification, section 02 / 03-C).
    #     The WHOLE order is quarantined (we cannot know which line is right).
    #     Only lines WITHOUT a reason yet are compared, so a line already
    #     rejected (e.g. store 9) does not drag its healthy sibling lines.
    for column, reason in [
        ("customer_id", "order_conflicting_customer"),
        ("order_date", "order_conflicting_date"),
        ("store_id", "order_conflicting_store"),
        ("status", "order_conflicting_status"),
    ]:
        candidates = df[reasons.isna()]
        values_per_order = candidates.groupby("order_id")[column].nunique()
        conflicting_orders = values_per_order[values_per_order > 1].index
        flag(df["order_id"].isin(conflicting_orders), reason,
             completed_only=False)

    # 2f. Cancelled orders are valid operational records: set aside and
    #     reported separately. Computed AFTER all rejection rules so that
    #     rejected and cancelled lines never overlap.
    is_cancelled = (df["status"] == "cancelled") & reasons.isna()


    # 3. Split the rows
    rejected_mask = reasons.notna()
    accepted_mask = is_completed & ~rejected_mask

    rejected = raw[rejected_mask].assign(reject_reason=reasons[rejected_mask])
    cancelled = df[is_cancelled].reset_index(drop=True)
    accepted = df[accepted_mask]

    # 4. Money (vectorized)
    fact_lines = add_financials(accepted, products)

    counts = {
        "raw": n_raw,
        "duplicates_removed": n_duplicates,
        "cancelled": int(is_cancelled.sum()),
        "rejected": int(rejected_mask.sum()),
        "accepted": len(fact_lines),
    }
    rejection_counts = reasons.dropna().value_counts().to_dict()
    log_event("transform_finished", **counts)

    return TransformResult(snapshot, fact_lines, rejected, cancelled,
                           products, customers, stores, counts, rejection_counts)



# 7 calculs financiers (centimes entiers, arrondi explicite)
def add_financials(lines: pd.DataFrame, products: pd.DataFrame) -> pd.DataFrame:
    # Many-to-one join: each line must match exactly one product
    lines = lines.merge(products[["product_id", "unit_cost_mad"]],
                        on="product_id", how="left", validate="many_to_one")
    if lines["unit_cost_mad"].isna().any():
        raise ValidationError("orphan product_id after join (should not happen)")

    quantity = lines["quantity"].to_numpy(dtype="int64")
    price_cents = np.rint(lines["unit_price_mad"].to_numpy() * CENTS_PER_MAD).astype("int64")
    cost_cents = np.rint(lines["unit_cost_mad"].to_numpy() * CENTS_PER_MAD).astype("int64")
    rate = np.rint(lines["discount_rate"].to_numpy() * RATE_SCALE).astype("int64")

    # net = quantity x price x (1 - discount), rounded half up at line level
    numerator = quantity * price_cents * (RATE_SCALE - rate)
    net_revenue = (numerator + RATE_SCALE // 2) // RATE_SCALE
    cost = quantity * cost_cents

    lines["unit_price_cents"] = price_cents
    lines["unit_cost_cents"] = cost_cents            # unit cost used in the transaction
    lines["net_revenue_cents"] = net_revenue
    lines["cost_cents"] = cost
    lines["gross_profit_cents"] = net_revenue - cost

    for col in KEY_COLUMNS + ["quantity"]:
        lines[col] = lines[col].astype("int64")

    return lines[[
        "line_id", "order_id", "order_date", "product_id", "customer_id",
        "store_id", "quantity", "unit_price_mad", "discount_rate",
        "unit_cost_mad", "unit_price_cents", "unit_cost_cents",
        "net_revenue_cents", "cost_cents", "gross_profit_cents",
    ]].reset_index(drop=True)




# 8  exécuter et sauvegarder
@timed
def run_transform(config: Config, snapshot_dir: Path | None = None) -> TransformResult:
    folder = snapshot_dir or latest_snapshot(config.raw_dir)
    log_event("transform_started", snapshot=folder.name)
    tables = read_snapshot(folder)

    products = clean_products(tables["products"])
    customers = clean_customers(tables["customers"])
    stores = clean_stores(tables["stores"])

    result = transform_sales(tables["sales"], products, customers, stores,
                             config, snapshot=folder.name)
    write_outputs(result, config)
    return result


def write_outputs(result: TransformResult, config: Config) -> None:
    processed = config.processed_dir / result.snapshot
    rejected = config.rejected_dir / result.snapshot
    processed.mkdir(parents=True, exist_ok=True)
    rejected.mkdir(parents=True, exist_ok=True)

    result.fact_lines.to_parquet(processed / "fact_lines.parquet", index=False)
    result.cancelled.to_parquet(processed / "cancelled_sales.parquet", index=False)
    result.products.to_parquet(processed / "products.parquet", index=False)
    result.customers.to_parquet(processed / "customers.parquet", index=False)
    result.stores.to_parquet(processed / "stores.parquet", index=False)
    result.rejected.to_parquet(rejected / "rejected_sales.parquet", index=False)

    # partie 3
    summary = {
        "counts": result.counts,
        "rejection_counts": result.rejection_counts,
    }
    (processed / "transform_summary.json").write_text(
        json.dumps(summary, indent=2, default=int), encoding="utf-8"
    )

