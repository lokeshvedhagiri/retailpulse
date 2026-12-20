
from pathlib import Path
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]

SILVER_FILE = (
    PROJECT_ROOT
    / "data"
    / "silver"
    / "online_retail"
    / "online_retail_silver.parquet"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "gold"
    / "online_retail"
    / "star_schema"
)


def build_product_dimension(df):
    # Select the most frequently occurring description
    # for each StockCode.
    descriptions = (
        df.groupby(["StockCode", "Description"], dropna=False)
        .size()
        .reset_index(name="Frequency")
        .sort_values(
            ["StockCode", "Frequency", "Description"],
            ascending=[True, False, True],
        )
        .drop_duplicates(subset=["StockCode"])
    )

    dim_product = descriptions[
        ["StockCode", "Description"]
    ].rename(columns={"Description": "ProductDescription"})

    dim_product = dim_product.sort_values("StockCode").reset_index(drop=True)

    dim_product.insert(
        0,
        "ProductKey",
        range(1, len(dim_product) + 1),
    )

    return dim_product


def build_customer_dimension(df):
    customers = (
        df["CustomerID"]
        .dropna()
        .drop_duplicates()
        .sort_values()
        .reset_index(drop=True)
    )

    dim_customer = pd.DataFrame({
        "CustomerKey": range(1, len(customers) + 1),
        "CustomerID": customers,
    })

    # Reserve key 0 for missing customer identifiers.
    unknown_customer = pd.DataFrame([{
        "CustomerKey": 0,
        "CustomerID": pd.NA,
    }])

    dim_customer = pd.concat(
        [unknown_customer, dim_customer],
        ignore_index=True,
    )

    return dim_customer


def build_date_dimension(df):
    dates = (
        pd.Series(df["InvoiceDate"].dt.normalize().unique())
        .sort_values()
        .reset_index(drop=True)
    )

    dim_date = pd.DataFrame({"FullDate": dates})

    dim_date["DateKey"] = (
        dim_date["FullDate"].dt.strftime("%Y%m%d").astype("int64")
    )

    dim_date["Day"] = dim_date["FullDate"].dt.day
    dim_date["Month"] = dim_date["FullDate"].dt.month
    dim_date["MonthName"] = dim_date["FullDate"].dt.month_name()
    dim_date["Quarter"] = dim_date["FullDate"].dt.quarter
    dim_date["Year"] = dim_date["FullDate"].dt.year

    return dim_date[
        [
            "DateKey",
            "FullDate",
            "Day",
            "Month",
            "MonthName",
            "Quarter",
            "Year",
        ]
    ]


def build_country_dimension(df):
    countries = (
        df["Country"]
        .drop_duplicates()
        .sort_values()
        .reset_index(drop=True)
    )

    dim_country = pd.DataFrame({
        "CountryKey": range(1, len(countries) + 1),
        "Country": countries,
    })

    return dim_country


def build_fact_table(
    df,
    dim_product,
    dim_customer,
    dim_date,
    dim_country,
):
    fact = df.copy()

    # Preserve each original source row separately.
    fact.insert(
        0,
        "SalesLineKey",
        range(1, len(fact) + 1),
    )

    # Product foreign key.
    product_map = dim_product.set_index("StockCode")["ProductKey"]
    fact["ProductKey"] = fact["StockCode"].map(product_map)

    # Customer foreign key.
    customer_map = dim_customer.dropna(
        subset=["CustomerID"]
    ).set_index("CustomerID")["CustomerKey"]

    fact["CustomerKey"] = (
        fact["CustomerID"].map(customer_map).fillna(0).astype("int64")
    )

    # Date foreign key.
    date_map = dim_date.set_index("FullDate")["DateKey"]

    fact["DateKey"] = (
        fact["InvoiceDate"].dt.normalize().map(date_map).astype("int64")
    )

    # Country foreign key.
    country_map = dim_country.set_index("Country")["CountryKey"]
    fact["CountryKey"] = fact["Country"].map(country_map).astype("int64")

    # Keep the original source description and business fields.
    fact = fact[
        [
            "SalesLineKey",
            "InvoiceNo",
            "ProductKey",
            "CustomerKey",
            "DateKey",
            "CountryKey",
            "StockCode",
            "Description",
            "CustomerID",
            "InvoiceDate",
            "Quantity",
            "UnitPrice",
            "LineTotal",
            "IsCancellation",
            "IsNegativeQuantity",
            "HasMissingCustomerID",
            "HasMissingDescription",
            "HasNonPositiveUnitPrice",
            "IsExactDuplicate",
            "IsDuplicateAfterFirst",
        ]
    ]

    return fact


def validate_star_schema(
    source,
    fact,
    dim_product,
    dim_customer,
    dim_date,
    dim_country,
):
    print("\n===== STAR SCHEMA VALIDATION =====")

    assert len(source) == len(fact), "Fact row count mismatch"

    assert fact["SalesLineKey"].is_unique, "Duplicate fact primary key"

    for dim, key in [
        (dim_product, "ProductKey"),
        (dim_customer, "CustomerKey"),
        (dim_date, "DateKey"),
        (dim_country, "CountryKey"),
    ]:
        assert dim[key].is_unique, f"Duplicate primary key: {key}"

    assert fact["ProductKey"].isin(
        dim_product["ProductKey"]
    ).all(), "Invalid ProductKey"

    assert fact["CustomerKey"].isin(
        dim_customer["CustomerKey"]
    ).all(), "Invalid CustomerKey"

    assert fact["DateKey"].isin(
        dim_date["DateKey"]
    ).all(), "Invalid DateKey"

    assert fact["CountryKey"].isin(
        dim_country["CountryKey"]
    ).all(), "Invalid CountryKey"

    # Confirm the original financial total is preserved.
    assert abs(
        source["LineTotal"].sum() - fact["LineTotal"].sum()
    ) < 0.01, "LineTotal reconciliation failed"

    print("Fact row count:", f"{len(fact):,}")
    print("Product dimension rows:", f"{len(dim_product):,}")
    print("Customer dimension rows:", f"{len(dim_customer):,}")
    print("Date dimension rows:", f"{len(dim_date):,}")
    print("Country dimension rows:", f"{len(dim_country):,}")

    print("Fact primary key: PASS")
    print("Dimension primary keys: PASS")
    print("Foreign key relationships: PASS")
    print("LineTotal reconciliation: PASS")


def main():
    print("Reading Silver dataset...")

    df = pd.read_parquet(SILVER_FILE)
    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"])

    print("Building dimensions...")

    dim_product = build_product_dimension(df)
    dim_customer = build_customer_dimension(df)
    dim_date = build_date_dimension(df)
    dim_country = build_country_dimension(df)

    print("Building fact table...")

    fact = build_fact_table(
        df,
        dim_product,
        dim_customer,
        dim_date,
        dim_country,
    )

    validate_star_schema(
        df,
        fact,
        dim_product,
        dim_customer,
        dim_date,
        dim_country,
    )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    outputs = {
        "dim_product.parquet": dim_product,
        "dim_customer.parquet": dim_customer,
        "dim_date.parquet": dim_date,
        "dim_country.parquet": dim_country,
        "fact_sales_line.parquet": fact,
    }

    for filename, table in outputs.items():
        path = OUTPUT_DIR / filename
        table.to_parquet(path, index=False)
        print(f"Saved: {path}")

    print("\nStar schema build completed.")


if __name__ == "__main__":
    main()
