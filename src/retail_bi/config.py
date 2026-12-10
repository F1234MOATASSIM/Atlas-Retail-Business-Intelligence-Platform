# Ce fichier permet de rassembler toutes les configurations du projet Retail BI dans un seul endroit
from dataclasses import dataclass
from pathlib import Path

# Définir le chemin du dossier principal du projet Retail_BI
BASE_DIR = Path(__file__).resolve().parents[2]

# Définir les colonnes obligatoires que chaque source de données doit contenir
EXPECTED_COLUMNS: dict[str, frozenset[str]] = {
    "sales": frozenset({
        "line_id", "order_id", "order_date", "product_id", "customer_id",
        "store_id", "quantity", "unit_price_mad", "discount_rate", "status",
    }),
    "products": frozenset({
        "product_id", "product_name", "category", "unit_cost_mad",
    }),
    "customers": frozenset({
        "customer_id", "customer_name", "segment", "city",
    }),
    "stores": frozenset({
        "store_id", "store_name", "city", "region",
    }),
}


# Créer une classe de configuration
@dataclass(frozen=True)
class Config:
    # Sources (the ETL reads the DIRTY sales file by default)
    sales_file: Path = BASE_DIR / "data" / "source" / "dirty" / "sales_dirty.csv"
    products_file: Path = BASE_DIR / "data" / "source" / "clean" / "products.xlsx"
    customers_file: Path = BASE_DIR / "data" / "source" / "clean" / "customers.sqlite"
    customers_table: str = "customers"
    stores_url: str = "http://127.0.0.1:8000/stores"

    # HTTP behaviour
    http_timeout_s: float = 5.0
    http_max_retries: int = 3
    http_backoff_s: float = 1.0

    # CSV reading
    csv_chunk_size: int = 10_000

    # Output folders
    raw_dir: Path = BASE_DIR / "data" / "raw"
    logs_dir: Path = BASE_DIR / "logs"


    # Transform -----------------------------------------------------------------
    date_start: str = "2025-01-01"
    date_end: str = "2026-11-30"
    valid_statuses: tuple[str, ...] = ("completed", "cancelled")

    # Output folders
    processed_dir: Path = BASE_DIR / "data" / "processed"
    rejected_dir: Path = BASE_DIR / "data" / "rejected"


    # Quality policy
    max_rejection_rate: float = 0.05   # stop if more than 5% of checked lines are rejected
    # Data Warehouse configuration
    warehouse_dir: Path = BASE_DIR / "warehouse"