"""Build the original 32-case, source-grounded benchmark from bundled CSVs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
UPLOADS = ROOT / "data" / "uploads"
OUTPUT = Path(__file__).with_name("cases.benchmark.json")

HR_ID = "IBM-HR-Analytics-Employee-Attrition-and-Performance-Revised"
SUPERSTORE_ID = "Sample_-_Superstore_UTF8"
HOSPITAL_ID = "HospitalSynthetic1_cleaned"

DISPLAY_MAPS = {
    "type_of_admission": {1: "Emergency", 2: "Trauma", 3: "Urgent"},
    "hospital_type_code": {i: f"Hospital Type {chr(65 + i)}" for i in range(7)},
    "ward_type": {i: f"Ward Type {i}" for i in range(3)},
    "severity_of_illness": {i: f"Severity {i}" for i in range(3)},
}


def scalar(value: Any) -> Any:
    if pd.isna(value):
        return None
    if hasattr(value, "item"):
        return value.item()
    return value


def group_case(
    *,
    case_id: str,
    group: str,
    dataset_id: str,
    question: str,
    frame: pd.DataFrame,
    group_columns: list[str],
    aggregation: str,
    metric: str | None = None,
    limit: int | None = None,
    chart: bool = False,
    sql_contains: list[str] | None = None,
) -> dict[str, Any]:
    grouped = frame.groupby(group_columns, dropna=False, sort=False)
    if aggregation == "count":
        result = grouped.size().rename("total_count").reset_index()
        value_column = "total_count"
    else:
        operations = {"sum": "sum", "avg": "mean", "min": "min", "max": "max"}
        value_column = f"{aggregation}_{metric.replace(' ', '_').lower()}"
        result = grouped[metric].agg(operations[aggregation]).rename(value_column).reset_index()

    result = result.sort_values(value_column, ascending=False)
    if limit is not None:
        result = result.head(limit)
    expected_rows = []
    for _, row in result.iterrows():
        item: dict[str, Any] = {}
        for column in group_columns:
            value = scalar(row[column])
            display_map = DISPLAY_MAPS.get(column.lower(), {})
            try:
                value = display_map.get(int(value), value)
            except (TypeError, ValueError):
                pass
            item[column.lower()] = value
        item[value_column] = scalar(row[value_column])
        expected_rows.append(item)

    case: dict[str, Any] = {
        "id": case_id,
        "group": group,
        "dataset_id": dataset_id,
        "question": question,
        "expected_rows": expected_rows,
    }
    if chart:
        case["expect_chart"] = True
    if sql_contains:
        case["expected_sql_contains"] = sql_contains
    return case


def count_case(
    *,
    case_id: str,
    group: str,
    dataset_id: str,
    question: str,
    frame: pd.DataFrame,
    mask: pd.Series | None = None,
    sql_contains: list[str] | None = None,
) -> dict[str, Any]:
    count = len(frame) if mask is None else int(mask.sum())
    case: dict[str, Any] = {
        "id": case_id,
        "group": group,
        "dataset_id": dataset_id,
        "question": question,
        "expected_rows": [{"total_count": count}],
    }
    if sql_contains:
        case["expected_sql_contains"] = sql_contains
    return case


def build_cases() -> list[dict[str, Any]]:
    hr = pd.read_csv(UPLOADS / f"{HR_ID}.csv")
    retail = pd.read_csv(UPLOADS / "Sample - Superstore_UTF8.csv", encoding="utf-8-sig")
    hospital = pd.read_csv(UPLOADS / "HospitalSynthetic1_cleaned.csv")

    cases: list[dict[str, Any]] = []

    # HR: ten cases covering counts, filters, categorical rates and dimensions.
    cases.extend([
        group_case(case_id="hr-count-by-department", group="hr-count", dataset_id=HR_ID,
                   question="Show the number of employees in each department", frame=hr,
                   group_columns=["Department"], aggregation="count", chart=True),
        count_case(case_id="hr-income-range-count", group="hr-numeric-filter", dataset_id=HR_ID,
                   question="How many employees have monthly income between 3000 and 8000?",
                   frame=hr, mask=hr["MonthlyIncome"].between(3000, 8000),
                   sql_contains=["3000", "8000"]),
    ])
    profile = hr.assign(_left=hr["Attrition"].astype(str).str.strip().str.casefold().eq("yes"))
    profile_rows = []
    for department, rows in profile.groupby("Department"):
        total = len(rows)
        left = int(rows["_left"].sum())
        profile_rows.append({
            "department": department,
            "total_employees": total,
            "employees_left": left,
            "attrition_rate": left * 100.0 / total,
        })
    cases.append({"id": "hr-attrition-profile", "group": "hr-attrition",
                  "dataset_id": HR_ID, "question": "Show attrition by department",
                  "expected_rows": profile_rows})
    cases.extend([
        group_case(case_id="hr-average-age-by-gender", group="hr-aggregation", dataset_id=HR_ID,
                   question="Show average age by gender", frame=hr,
                   group_columns=["Gender"], aggregation="avg", metric="Age"),
        group_case(case_id="hr-income-by-department", group="hr-aggregation", dataset_id=HR_ID,
                   question="Show total monthly income by department", frame=hr,
                   group_columns=["Department"], aggregation="sum", metric="MonthlyIncome"),
        group_case(case_id="hr-gender-and-attrition", group="hr-multiple-dimensions", dataset_id=HR_ID,
                   question="Count employees by gender and attrition", frame=hr,
                   group_columns=["Gender", "Attrition"], aggregation="count"),
        count_case(case_id="hr-age-over-50", group="hr-numeric-filter", dataset_id=HR_ID,
                   question="How many employees are older than 50?", frame=hr,
                   mask=hr["Age"] > 50, sql_contains=["50"]),
    ])
    rate = (profile.groupby("Gender")["_left"].mean() * 100).rename("attrition_rate").reset_index()
    cases.append({"id": "hr-attrition-rate-by-gender", "group": "hr-binary-rate",
                  "dataset_id": HR_ID, "question": "What is the attrition rate by gender?",
                  "expected_rows": [{"gender": row.Gender, "attrition_rate": row.attrition_rate}
                                    for row in rate.itertuples()]})
    cases.extend([
        group_case(case_id="hr-tenure-by-department", group="hr-aggregation", dataset_id=HR_ID,
                   question="Show average years at company by department", frame=hr,
                   group_columns=["Department"], aggregation="avg", metric="YearsAtCompany"),
        group_case(case_id="hr-overtime-count", group="hr-categorical-count", dataset_id=HR_ID,
                   question="Count employees by overtime status", frame=hr,
                   group_columns=["OverTime"], aggregation="count"),
        count_case(case_id="hr-sales-overtime", group="hr-combined-filter", dataset_id=HR_ID,
                   question="How many Sales employees work overtime?", frame=hr,
                   mask=hr["Department"].eq("Sales") & hr["OverTime"].astype(str).str.casefold().eq("yes")),
        group_case(case_id="hr-top-job-role-income", group="hr-top-n", dataset_id=HR_ID,
                   question="Top 3 job roles by average monthly income", frame=hr,
                   group_columns=["JobRole"], aggregation="avg", metric="MonthlyIncome", limit=3),
    ])

    # Retail: ten cases cover totals, filters, multi-dimension grouping and trends.
    cases.extend([
        group_case(case_id="retail-sales-by-region", group="retail-aggregation", dataset_id=SUPERSTORE_ID,
                   question="Show total sales by region", frame=retail,
                   group_columns=["Region"], aggregation="sum", metric="Sales", chart=True),
    ])
    retail_dates = pd.to_datetime(retail["Order Date"], format="mixed")
    monthly = retail.assign(_period=retail_dates.dt.to_period("M")).groupby("_period")["Sales"].sum().sort_index().head(10)
    cases.append({"id": "retail-monthly-sales-trend", "group": "retail-trend",
                  "dataset_id": SUPERSTORE_ID, "question": "Show monthly sales trend",
                  "expect_chart": True, "expected_row_count": 10,
                  "numeric_tolerance": 0.00001,
                  "expected_sql_contains": ["DATE_TRUNC('month'", "GROUP BY"],
                  "expected_rows": [{"sum_sales": scalar(value)} for value in monthly]})
    cases.extend([
        group_case(case_id="retail-profit-by-category", group="retail-aggregation", dataset_id=SUPERSTORE_ID,
                   question="Show total profit by category", frame=retail,
                   group_columns=["Category"], aggregation="sum", metric="Profit"),
        group_case(case_id="retail-discount-by-ship-mode", group="retail-aggregation", dataset_id=SUPERSTORE_ID,
                   question="Show average discount by ship mode", frame=retail,
                   group_columns=["Ship Mode"], aggregation="avg", metric="Discount"),
        group_case(case_id="retail-quantity-by-segment", group="retail-aggregation", dataset_id=SUPERSTORE_ID,
                   question="Show total quantity by segment", frame=retail,
                   group_columns=["Segment"], aggregation="sum", metric="Quantity"),
        group_case(case_id="retail-category-subcategory", group="retail-multiple-dimensions", dataset_id=SUPERSTORE_ID,
                   question="Show sales by category and sub-category", frame=retail,
                   group_columns=["Category", "Sub-Category"], aggregation="sum", metric="Sales", limit=10),
        group_case(case_id="retail-top-subcategories", group="retail-top-n", dataset_id=SUPERSTORE_ID,
                   question="Top 5 sub-categories by total sales", frame=retail,
                   group_columns=["Sub-Category"], aggregation="sum", metric="Sales", limit=5),
    ])
    furniture = retail["Category"].astype(str).str.casefold().eq("furniture")
    cases.append({"id": "retail-furniture-sales", "group": "retail-category-filter",
                  "dataset_id": SUPERSTORE_ID, "question": "What are total sales for Furniture?",
                  "expected_rows": [{"sum_sales": scalar(retail.loc[furniture, "Sales"].sum())}]})
    cases.extend([
        count_case(case_id="retail-quantity-at-least-five", group="retail-numeric-filter", dataset_id=SUPERSTORE_ID,
                   question="Count records where quantity is at least 5", frame=retail,
                   mask=retail["Quantity"] >= 5, sql_contains=["5"]),
        group_case(case_id="retail-profit-by-region", group="retail-aggregation", dataset_id=SUPERSTORE_ID,
                   question="Show average profit by region", frame=retail,
                   group_columns=["Region"], aggregation="avg", metric="Profit"),
    ])

    # Healthcare: ten cases exercise encoded categories, numeric filters,
    # and multi-dimension aggregation.
    cases.extend([
        {"id": "healthcare-average-deposit", "group": "healthcare-aggregation",
         "dataset_id": HOSPITAL_ID, "question": "What is the average admission deposit?",
         "expected_rows": [{"avg_admission_deposit": scalar(hospital["Admission_Deposit"].mean())}]},
        group_case(case_id="healthcare-age-by-admission-type", group="healthcare-encoded-category",
                   dataset_id=HOSPITAL_ID, question="Show average patient age by type of admission",
                   frame=hospital, group_columns=["Type_of_Admission"], aggregation="avg", metric="Age"),
        group_case(case_id="healthcare-count-by-admission-type", group="healthcare-encoded-category",
                   dataset_id=HOSPITAL_ID, question="Count admissions by type of admission",
                   frame=hospital, group_columns=["Type_of_Admission"], aggregation="count"),
        count_case(case_id="healthcare-emergency-filter", group="healthcare-encoded-filter",
                   dataset_id=HOSPITAL_ID, question="How many emergency admissions are there?",
                   frame=hospital, mask=hospital["Type_of_Admission"].eq(1), sql_contains=["1"]),
        group_case(case_id="healthcare-stay-by-severity", group="healthcare-encoded-category",
                   dataset_id=HOSPITAL_ID, question="Show average stay by severity of illness",
                   frame=hospital, group_columns=["Severity_of_Illness"], aggregation="avg", metric="Stay"),
        group_case(case_id="healthcare-count-by-hospital-type", group="healthcare-encoded-category",
                   dataset_id=HOSPITAL_ID, question="Count admissions by hospital type",
                   frame=hospital, group_columns=["Hospital_type_code"], aggregation="count"),
        group_case(case_id="healthcare-visitors-by-severity", group="healthcare-aggregation",
                   dataset_id=HOSPITAL_ID, question="Show average visitors by severity of illness",
                   frame=hospital, group_columns=["Severity_of_Illness"], aggregation="avg", metric="Visitors_with_Patient"),
        group_case(case_id="healthcare-deposit-by-region", group="healthcare-aggregation",
                   dataset_id=HOSPITAL_ID, question="Show maximum admission deposit by hospital region code",
                   frame=hospital, group_columns=["Hospital_region_code"], aggregation="max", metric="Admission_Deposit"),
    ])
    deposit_range = hospital["Admission_Deposit"].between(5000, 6000)
    cases.append(count_case(case_id="healthcare-deposit-range", group="healthcare-numeric-filter",
                            dataset_id=HOSPITAL_ID, question="Count admissions with deposit between 5000 and 6000",
                            frame=hospital, mask=deposit_range, sql_contains=["5000", "6000"]))
    cases.append(group_case(case_id="healthcare-admission-severity", group="healthcare-multiple-dimensions",
                            dataset_id=HOSPITAL_ID, question="Show average admission deposit by type of admission and severity of illness",
                            frame=hospital, group_columns=["Type_of_Admission", "Severity_of_Illness"],
                            aggregation="avg", metric="Admission_Deposit", limit=10))

    if len(cases) < 30:
        raise RuntimeError(f"Expected at least 30 benchmark cases, built {len(cases)}")
    return cases


if __name__ == "__main__":
    cases = build_cases()
    OUTPUT.write_text(json.dumps({"cases": cases}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {len(cases)} verified cases to {OUTPUT}")
