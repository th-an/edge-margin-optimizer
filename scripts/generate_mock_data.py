#!/usr/bin/env python3
"""Generate synthetic POS and footfall Parquet files for development/testing."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.shared.constants import PROCESSED_DIR, RAW_DIR
from src.shared.models import Category


def generate_pos_data(output_path: Path, skus_per_category: int = 200) -> None:
    rng = np.random.RandomState(42)
    rows = []

    product_words = {
        Category.OUTERWEAR: ["Jacket", "Coat", "Parka", "Vest", "Hoodie", "Windbreaker", "Raincoat", "Puffer"],
        Category.SPORTSWEAR: ["Shoes", "Tights", "Shorts", "Tee", "Jogger", "Tank", "Capri", "Trainer"],
        Category.ACCESSORIES: ["Beanie", "Scarf", "Gloves", "Backpack", "Cap", "Belt", "Wallet", "Sunglasses"],
    }
    colors = ["Black", "Navy", "Grey", "White", "Red", "Blue", "Green", "Charcoal"]
    materials = ["Cotton", "Polyester", "Nylon", "Wool", "Fleece", "Merino", "Canvas", "Mesh"]

    for cat in [Category.OUTERWEAR, Category.SPORTSWEAR, Category.ACCESSORIES]:
        prefix = cat.value[:3].upper()
        for i in range(skus_per_category):
            sku = f"{prefix}-{i:04d}"
            word = rng.choice(product_words[cat])
            color = rng.choice(colors)
            material = rng.choice(materials)
            name = f"{color} {material} {word}"

            current_price = round(rng.uniform(15, 250), 2)
            cost_price = round(current_price * rng.uniform(0.25, 0.55), 2)
            daily_sales = round(rng.uniform(1, 50), 1)
            stock = int(rng.randint(20, 800))
            sold = int(stock * rng.uniform(0.1, 0.8))

            rows.append({
                "sku": sku,
                "product_name": name,
                "category": cat.value,
                "current_price": current_price,
                "current_quantity_sold": sold,
                "cost_price": cost_price,
                "historical_avg_daily_sales": daily_sales,
                "stock_on_hand": stock,
            })

    df = pd.DataFrame(rows)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(output_path, index=False)
    print(f"Generated {len(df)} POS records -> {output_path}")


def generate_footfall_data(output_path: Path, days: int = 90) -> None:
    rng = np.random.RandomState(123)
    rows = []

    stores = [
        ("store-nyc-01", "northeast"),
        ("store-chi-01", "midwest"),
        ("store-atl-01", "southeast"),
        ("store-lax-01", "west"),
    ]

    base_date = pd.Timestamp("2026-03-01")
    for store_id, region in stores:
        for d in range(days):
            date = base_date + pd.Timedelta(days=d)
            base_visitors = {"northeast": 1200, "midwest": 900, "southeast": 1100, "west": 1400}[region]
            visitors = int(base_visitors + rng.normal(0, 200))
            visitors = max(100, visitors)
            rows.append({
                "store_id": store_id,
                "date": date,
                "daily_visitors": visitors,
                "region": region,
            })

    df = pd.DataFrame(rows)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(output_path, index=False)
    print(f"Generated {len(df)} footfall records -> {output_path}")


def generate_historical_analogues(output_path: Path, count_per_category: int = 100) -> None:
    import json

    rng = np.random.RandomState(456)
    analogues = []

    weather_descriptions = [
        "light rain, cool temperatures",
        "heavy snow, freezing conditions",
        "clear skies, mild weather",
        "moderate rain, seasonal transition",
        "warm sunshine, high humidity",
        "windy and overcast",
        "severe weather warning, heavy precipitation",
        "cold front approaching, dropping temperatures",
    ]

    for cat in ["outerwear", "sportswear", "accessories"]:
        for i in range(count_per_category):
            days_ago = rng.randint(30, 730)
            date = (pd.Timestamp("2026-06-17") - pd.Timedelta(days=int(days_ago))).strftime("%Y-%m-%d")
            analogues.append({
                "date": date,
                "weather_description": rng.choice(weather_descriptions),
                "footfall_avg": float(rng.uniform(500, 2000)),
                "markdown_pct": float(round(rng.uniform(5, 40), 1)),
                "elasticity_observed": float(round(rng.uniform(-3.0, -0.3), 2)),
                "revenue_impact": float(round(rng.uniform(-5000, 15000), 2)),
                "category": cat,
                "similarity_score": float(round(rng.uniform(0.5, 1.0), 2)),
            })

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(analogues, f, indent=2)
    print(f"Generated {len(analogues)} historical analogues -> {output_path}")


def main() -> None:
    generate_pos_data(PROCESSED_DIR / "pos_export.parquet")
    generate_footfall_data(PROCESSED_DIR / "footfall.parquet")
    generate_historical_analogues(PROCESSED_DIR / "historical_analogues.json")
    print("Mock data generation complete!")


if __name__ == "__main__":
    main()
