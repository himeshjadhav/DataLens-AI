"""Extend the source-grounded benchmark to 100 questions.

Expected rows are calculated directly from the bundled CSVs with pandas; no
LLM-generated answers are used as grading references.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from build_benchmark_cases import (
    HOSPITAL_ID,
    HR_ID,
    SUPERSTORE_ID,
    UPLOADS,
    build_cases,
    count_case,
    group_case,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = Path(__file__).with_name("cases.expanded100.json")


def main() -> None:
    hr = pd.read_csv(UPLOADS / f"{HR_ID}.csv")
    retail = pd.read_csv(UPLOADS / "Sample - Superstore_UTF8.csv", encoding="utf-8-sig")
    hospital = pd.read_csv(UPLOADS / "HospitalSynthetic1_cleaned.csv")
    cases = build_cases()

    def add_group(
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
    ) -> None:
        cases.append(group_case(
            case_id=case_id,
            group=group,
            dataset_id=dataset_id,
            question=question,
            frame=frame,
            group_columns=group_columns,
            aggregation=aggregation,
            metric=metric,
            limit=limit,
            chart=chart,
        ))

    def add_count(
        case_id: str,
        group: str,
        dataset_id: str,
        question: str,
        frame: pd.DataFrame,
        mask: pd.Series | None = None,
        sql_contains: list[str] | None = None,
    ) -> None:
        cases.append(count_case(
            case_id=case_id,
            group=group,
            dataset_id=dataset_id,
            question=question,
            frame=frame,
            mask=mask,
            sql_contains=sql_contains,
        ))

    # HR additions: categorical distributions, metric choices, filters,
    # numeric ranges, and combined filters.
    hr_additions = [
        ("hr-travel-count", "hr-categorical-count", "Count employees by business travel frequency", ["BusinessTravel"]),
        ("hr-job-role-count", "hr-categorical-count", "Count employees by job role", ["JobRole"]),
        ("hr-education-field-count", "hr-categorical-count", "Count employees by education field", ["EducationField"]),
        ("hr-marital-status-count", "hr-categorical-count", "Count employees by marital status", ["MaritalStatus"]),
    ]
    for case_id, group, question, dimensions in hr_additions:
        add_group(case_id, group, HR_ID, question, hr, dimensions, "count")

    hr_groups = [
        ("hr-income-by-role", "Show average monthly income by job role", ["JobRole"], "avg", "MonthlyIncome", None, 10),
        ("hr-income-by-level", "Show average monthly income by job level", ["JobLevel"], "avg", "MonthlyIncome", None, None),
        ("hr-income-by-education-field", "Show average monthly income by education field", ["EducationField"], "avg", "MonthlyIncome", None, 10),
        ("hr-tenure-by-role", "Show average years at company by job role", ["JobRole"], "avg", "YearsAtCompany", None, 10),
        ("hr-income-by-overtime", "Show average monthly income by overtime status", ["OverTime"], "avg", "MonthlyIncome", None, None),
        ("hr-age-by-job-level", "Show average age by job level", ["JobLevel"], "avg", "Age", None, None),
        ("hr-distance-by-department", "Show average distance from home by department", ["Department"], "avg", "DistanceFromHome", None, None),
        ("hr-max-tenure-by-department", "Show maximum years at company by department", ["Department"], "max", "YearsAtCompany", None, None),
        ("hr-min-income-by-level", "Show minimum monthly income by job level", ["JobLevel"], "min", "MonthlyIncome", None, None),
    ]
    for case_id, question, dims, aggregation, metric, _unused, limit in hr_groups:
        add_group(case_id, "hr-aggregation", HR_ID, question, hr, dims, aggregation, metric, limit)

    add_count("hr-sales-department-count", "hr-categorical-filter", HR_ID,
              "How many employees are in the Sales department?", hr,
              hr["Department"].eq("Sales"))
    add_count("hr-null-income-count", "hr-null-filter", HR_ID,
              "Count employees where MonthlyIncome is null", hr, hr["MonthlyIncome"].isna())
    add_count("hr-attrition-yes-count", "hr-categorical-filter", HR_ID,
              "Count employees where Attrition = 'Yes'", hr, hr["Attrition"].eq("Yes"))
    add_count("hr-age-30-40-count", "hr-numeric-filter", HR_ID,
              "Count employees where Age is between 30 and 40", hr,
              hr["Age"].between(30, 40), ["30", "40"])
    add_count("hr-income-over-5000-count", "hr-numeric-filter", HR_ID,
              "Count employees where MonthlyIncome > 5000", hr,
              hr["MonthlyIncome"].gt(5000), ["5000"])
    add_count("hr-overtime-yes-filter", "hr-combined-filter", HR_ID,
              "Count employees where OverTime = 'Yes'", hr,
              hr["OverTime"].eq("Yes"))
    add_count("hr-sales-attrition-no", "hr-combined-filter", HR_ID,
              "Count employees where Department = 'Sales' and Attrition = 'No'", hr,
              hr["Department"].eq("Sales") & hr["Attrition"].eq("No"))
    overtime_yes = hr["OverTime"].eq("Yes")
    add_group("hr-overtime-income-by-department", "hr-combined-filter", HR_ID,
              "Show average monthly income by department where OverTime = 'Yes'",
              hr.loc[overtime_yes], ["Department"], "avg", "MonthlyIncome")
    add_count("hr-human-resources-count", "hr-categorical-filter", HR_ID,
              "Count employees where Department = 'Human Resources'", hr,
              hr["Department"].eq("Human Resources"))

    # Retail additions: extra measures and dimensions, categorical and numeric
    # filters, and combinations of grouping dimensions.
    retail_groups = [
        ("retail-average-sales-region", "Show average sales by region", ["Region"], "avg", "Sales", None, None),
        ("retail-max-profit-category", "Show maximum profit by category", ["Category"], "max", "Profit", None, None),
        ("retail-average-quantity-category", "Show average quantity by category", ["Category"], "avg", "Quantity", None, None),
        ("retail-discount-subcategory", "Show total discount by sub-category", ["Sub-Category"], "sum", "Discount", None, 10),
        ("retail-sales-region-segment", "Show sales by region and segment", ["Region", "Segment"], "sum", "Sales", None, 10),
        ("retail-discount-category-shipmode", "Show average discount by category and ship mode", ["Category", "Ship Mode"], "avg", "Discount", None, 10),
        ("retail-top-states-sales", "Top 3 states by sales", ["State"], "sum", "Sales", None, 3),
        ("retail-top-categories-profit", "Top 5 categories by profit", ["Category"], "sum", "Profit", None, 5),
        ("retail-sales-by-ship-mode", "Show total sales by ship mode", ["Ship Mode"], "sum", "Sales", None, None),
        ("retail-profit-by-segment", "Show total profit by segment", ["Segment"], "sum", "Profit", None, None),
        ("retail-east-profit-by-segment", "Show average profit by segment where Region = 'East'", ["Segment"], "avg", "Profit", retail["Region"].eq("East"), None),
        ("retail-sales-category-shipmode", "Show total sales by category and ship mode", ["Category", "Ship Mode"], "sum", "Sales", None, 10),
        ("retail-average-profit-subcategory", "Show average profit by sub-category", ["Sub-Category"], "avg", "Profit", None, 10),
        ("retail-west-sales-category", "Show sales by category where Region = 'West'", ["Category"], "sum", "Sales", retail["Region"].eq("West"), None),
        ("retail-top-state-profit", "Top 5 states by profit", ["State"], "sum", "Profit", None, 5),
    ]
    for case_id, question, dims, aggregation, metric, mask, limit in retail_groups:
        frame = retail if mask is None else retail.loc[mask]
        add_group(case_id, "retail-aggregation", SUPERSTORE_ID, question, frame, dims, aggregation, metric, limit)

    furniture = retail["Category"].eq("Furniture")
    technology = retail["Category"].eq("Technology")
    west = retail["Region"].eq("West")
    add_group("retail-furniture-average-profit", "retail-category-filter", SUPERSTORE_ID,
              "Show average profit by category for Furniture", retail.loc[furniture],
              ["Category"], "avg", "Profit")
    add_count("retail-null-discount-count", "retail-null-filter", SUPERSTORE_ID,
              "Count records where Discount is null", retail, retail["Discount"].isna())
    add_count("retail-furniture-west-count", "retail-combined-filter", SUPERSTORE_ID,
              "Count records where Category = 'Furniture' and Region = 'West'", retail,
              furniture & west)
    add_count("retail-quantity-at-least-three", "retail-numeric-filter", SUPERSTORE_ID,
              "Count records where Quantity is at least 3", retail,
              retail["Quantity"].ge(3), ["3"])
    add_count("retail-sales-over-1000-count", "retail-numeric-filter", SUPERSTORE_ID,
              "Count records where Sales >= 1000", retail, retail["Sales"].ge(1000), ["1000"])
    add_count("retail-sales-range-count", "retail-numeric-filter", SUPERSTORE_ID,
              "Count records where Sales is between 100 and 500", retail,
              retail["Sales"].between(100, 500), ["100", "500"])
    retail_dates = pd.to_datetime(retail["Order Date"], format="mixed")
    year_2017 = retail_dates.between("2017-01-01", "2017-12-31")
    add_count("retail-date-range-2017-count", "retail-date-filter", SUPERSTORE_ID,
              "Count records where Order Date is between '01/01/2017' and '12/31/2017'",
              retail, year_2017, ["01/01/2017", "12/31/2017"])
    add_group("retail-date-range-sales-by-region", "retail-date-filter", SUPERSTORE_ID,
              "Show total sales by region where Order Date is between '01/01/2017' and '12/31/2017'",
              retail.loc[year_2017], ["Region"], "sum", "Sales")

    # Healthcare additions: encoded categories, numeric measures and filters,
    # plus multiple requested dimensions.
    healthcare_groups = [
        ("healthcare-count-by-severity", "Count admissions by severity of illness", ["Severity_of_Illness"], "count", None, None, None),
        ("healthcare-average-deposit-hospital-type", "Show average admission deposit by hospital type", ["Hospital_type_code"], "avg", "Admission_Deposit", None, None),
        ("healthcare-total-deposit-region", "Show total admission deposit by hospital region code", ["Hospital_region_code"], "sum", "Admission_Deposit", None, None),
        ("healthcare-age-by-severity", "Show average patient age by severity of illness", ["Severity_of_Illness"], "avg", "Age", None, None),
        ("healthcare-max-age-hospital-type", "Show maximum patient age by hospital type", ["Hospital_type_code"], "max", "Age", None, None),
        ("healthcare-visitors-admission-type", "Show average visitors by type of admission", ["Type_of_Admission"], "avg", "Visitors_with_Patient", None, None),
        ("healthcare-stay-admission-type", "Show average stay by type of admission", ["Type_of_Admission"], "avg", "Stay", None, None),
        ("healthcare-min-deposit-severity", "Show minimum admission deposit by severity of illness", ["Severity_of_Illness"], "min", "Admission_Deposit", None, None),
        ("healthcare-deposit-admission-hospital", "Show average admission deposit by type of admission and hospital type", ["Type_of_Admission", "Hospital_type_code"], "avg", "Admission_Deposit", None, 10),
        ("healthcare-age-admission-severity", "Show average age by type of admission and severity of illness", ["Type_of_Admission", "Severity_of_Illness"], "avg", "Age", None, 10),
        ("healthcare-count-hospital-region", "Count admissions by hospital region code", ["Hospital_region_code"], "count", None, None, None),
        ("healthcare-count-by-department", "Count admissions by department", ["Department"], "count", None, None, None),
        ("healthcare-deposit-by-ward", "Show average admission deposit by ward type", ["Ward_Type"], "avg", "Admission_Deposit", None, None),
        ("healthcare-emergency-age-severity", "Show average patient age by severity of illness for emergency admissions", ["Severity_of_Illness"], "avg", "Age", hospital["Type_of_Admission"].eq(1), None),
        ("healthcare-average-stay-hospital", "Show average stay by hospital type", ["Hospital_type_code"], "avg", "Stay", None, None),
        ("healthcare-max-visitors-severity", "Show maximum visitors by severity of illness", ["Severity_of_Illness"], "max", "Visitors_with_Patient", None, None),
        ("healthcare-total-deposit-admission", "Show total admission deposit by type of admission", ["Type_of_Admission"], "sum", "Admission_Deposit", None, None),
    ]
    for case_id, question, dims, aggregation, metric, mask, limit in healthcare_groups:
        frame = hospital if mask is None else hospital.loc[mask]
        add_group(case_id, "healthcare-aggregation", HOSPITAL_ID, question, frame, dims, aggregation, metric, limit)

    add_count("healthcare-deposit-over-6000", "healthcare-numeric-filter", HOSPITAL_ID,
              "Count admissions where Admission_Deposit > 6000", hospital,
              hospital["Admission_Deposit"].gt(6000), ["6000"])
    add_count("healthcare-stay-30-plus", "healthcare-numeric-filter", HOSPITAL_ID,
              "Count admissions where Stay >= 30", hospital, hospital["Stay"].ge(30), ["30"])
    add_count("healthcare-age-range-count", "healthcare-numeric-filter", HOSPITAL_ID,
              "Count admissions where Age is between 30 and 40", hospital,
              hospital["Age"].between(30, 40), ["30", "40"])
    add_count("healthcare-visitors-five-plus", "healthcare-numeric-filter", HOSPITAL_ID,
              "Count admissions where Visitors_with_Patient >= 5", hospital,
              hospital["Visitors_with_Patient"].ge(5), ["5"])
    add_count("healthcare-null-deposit-count", "healthcare-null-filter", HOSPITAL_ID,
              "Count admissions where Admission_Deposit is null", hospital,
              hospital["Admission_Deposit"].isna())
    emergency = hospital["Type_of_Admission"].eq(1)
    cases.append({
        "id": "healthcare-emergency-average-deposit",
        "group": "healthcare-encoded-filter",
        "dataset_id": HOSPITAL_ID,
        "question": "Show average admission deposit for emergency admissions",
        "expected_rows": [{
            "avg_admission_deposit": float(hospital.loc[emergency, "Admission_Deposit"].mean())
        }],
    })

    ids = [case["id"] for case in cases]
    if len(cases) != 100 or len(set(ids)) != 100:
        raise RuntimeError(f"Expected 100 unique cases, found {len(cases)} cases and {len(set(ids))} IDs")

    OUTPUT.write_text(json.dumps({"cases": cases}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {len(cases)} source-grounded cases to {OUTPUT}")


if __name__ == "__main__":
    main()
