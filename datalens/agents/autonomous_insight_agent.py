"""Domain-agnostic autonomous dataset intelligence."""

import numpy as np
import pandas as pd


class AutonomousInsightAgent:
    """Find high-signal patterns without assuming a business domain."""

    @staticmethod
    def _pretty(name):
        return str(name).replace("_", " ").strip().title()

    @staticmethod
    def _is_binary_series(series):
        values = series.dropna().astype(str).str.strip().str.lower().unique()
        if len(values) != 2:
            return False
        return set(values).issubset({"yes", "no", "true", "false", "0", "1"})

    def _binary_group_signal(self, df, schema, add):
        category_columns = [
            c for c in (schema.get("category_columns") or [])
            if c in df.columns
        ]
        if not category_columns:
            category_columns = [
                c for c in df.select_dtypes(include=["object", "category", "bool"]).columns
                if df[c].nunique(dropna=True) <= 20
            ]

        binary_columns = [
            c for c in category_columns
            if self._is_binary_series(df[c])
        ]
        if not binary_columns:
            return

        # Prefer a binary field that looks like an outcome/status field,
        # while keeping the logic independent of any single business domain.
        keywords = ("attrition", "churn", "default", "treatment", "outcome", "status", "target", "converted")
        binary_columns.sort(
            key=lambda c: (
                0 if any(k in str(c).lower() for k in keywords) else 1,
                -df[c].notna().sum(),
            )
        )
        outcome = binary_columns[0]
        raw = df[outcome].astype(str).str.strip().str.lower()
        positive_values = {"yes", "true", "1"}
        positive = raw.isin(positive_values)
        if positive.sum() == 0:
            return

        best = None
        for group in category_columns:
            if group == outcome or df[group].nunique(dropna=True) < 2 or df[group].nunique(dropna=True) > 20:
                continue
            temp = pd.DataFrame({"group": df[group], "positive": positive}).dropna(subset=["group"])
            grouped = temp.groupby("group")["positive"].agg(["mean", "count"])
            grouped = grouped[grouped["count"] >= max(10, int(len(df) * 0.02))]
            if len(grouped) < 2:
                continue
            spread = float(grouped["mean"].max() - grouped["mean"].min())
            if best is None or spread > best[0]:
                best = (spread, group, grouped)

        if best is None or best[0] < 0.05:
            return

        _, group, grouped = best
        highest = grouped["mean"].idxmax()
        lowest = grouped["mean"].idxmin()
        high_rate = float(grouped.loc[highest, "mean"] * 100)
        low_rate = float(grouped.loc[lowest, "mean"] * 100)
        outcome_label = self._pretty(outcome)
        group_label = self._pretty(group)
        add(
            f"{outcome_label} rate varies across {group_label}: {highest} is highest at {high_rate:.1f}%, while {lowest} is lowest at {low_rate:.1f}%.",
            "grouped_outcome",
            min(100, 65 + best[0] * 100),
        )

    def generate(self, df: pd.DataFrame, schema: dict | None = None, max_insights: int = 6):
        if df is None or df.empty:
            return []

        schema = schema or {}
        insights = []
        seen = set()

        def add(text, kind, score=50):
            key = text.lower().strip()
            if key and key not in seen and len(insights) < max_insights:
                seen.add(key)
                insights.append({"type": kind, "insight": text, "score": round(float(score), 1)})

        # 1. Data quality: missing values.
        missing = df.isna().sum()
        missing = missing[missing > 0].sort_values(ascending=False)
        if not missing.empty:
            col = str(missing.index[0])
            pct = float(missing.iloc[0] / len(df) * 100)
            add(f"{col} has {pct:.1f}% missing values, which may affect downstream analysis.", "data_quality", min(100, 60 + pct),)

        # 2. Duplicate records.
        dup_pct = float(df.duplicated().mean() * 100)
        if dup_pct >= 1:
            add(f"{dup_pct:.1f}% of records are duplicates and may require deduplication.", "data_quality", min(100, 55 + dup_pct))

        numeric = df.select_dtypes(include=[np.number]).copy()
        numeric = numeric.dropna(axis=1, how="all")

        # 3b. Adaptive grouped binary-outcome signal.
        self._binary_group_signal(df, schema, add)

        # 3. Strong numeric outliers using IQR.
        outlier_candidates = []
        for col in numeric.columns:
            s = pd.to_numeric(numeric[col], errors="coerce").dropna()
            if len(s) < 20 or s.nunique() < 5:
                continue
            q1, q3 = s.quantile([0.25, 0.75])
            iqr = q3 - q1
            if iqr <= 0:
                continue
            pct = float(((s < q1 - 1.5 * iqr) | (s > q3 + 1.5 * iqr)).mean() * 100)
            if pct >= 2:
                outlier_candidates.append((pct, str(col)))
        if outlier_candidates:
            pct, col = max(outlier_candidates)
            add(f"{col} contains {pct:.1f}% statistical outliers based on the IQR rule.", "outlier", min(100, 55 + pct))

        # 4. Time trend: compare first and last periods when Schema Agent found a date.
        date_col = schema.get("date_column")
        if date_col in df.columns and len(numeric.columns):
            dates = pd.to_datetime(df[date_col], errors="coerce")
            temp = df.copy()
            temp["__date"] = dates
            temp = temp.dropna(subset=["__date"]).sort_values("__date")
            if len(temp) >= 8:
                metric = self._preferred_metric(numeric.columns, schema)
                if metric in temp.columns:
                    series = temp[["__date", metric]].copy()
                    series[metric] = pd.to_numeric(series[metric], errors="coerce")
                    series = series.dropna(subset=[metric])
                    if len(series) >= 8:
                        window = max(2, len(series) // 5)
                        early = float(series.iloc[:window][metric].mean())
                        late = float(series.iloc[-window:][metric].mean())
                        if early != 0:
                            change = (late - early) / abs(early) * 100
                            if abs(change) >= 5:
                                direction = "increased" if change > 0 else "decreased"
                                add(f"{metric} {direction} by approximately {abs(change):.1f}% from the early period to the latest period.", "trend", min(100, 60 + abs(change) / 2))

        # 5. Category concentration.
        category_candidates = []
        for col in df.select_dtypes(include=["object", "category", "bool"]).columns:
            s = df[col].dropna()
            if len(s) < 10 or s.nunique() < 2 or s.nunique() > 50:
                continue
            share = float(s.value_counts(normalize=True).iloc[0] * 100)
            category_candidates.append((share, str(col), str(s.value_counts().index[0])))
        if category_candidates:
            share, col, value = max(category_candidates)
            if share >= 40:
                add(f"{value} accounts for {share:.1f}% of records in {col}, indicating high category concentration.", "concentration", min(100, 55 + share / 3))

        # 6. Strong numeric correlation.
        if len(numeric.columns) >= 2:
            corr = numeric.corr(numeric_only=True).abs()
            best = None
            for i, a in enumerate(corr.columns):
                for b in corr.columns[i + 1:]:
                    value = corr.loc[a, b]
                    if pd.notna(value) and (best is None or value > best[0]):
                        best = (float(value), str(a), str(b))
            if best and best[0] >= 0.75:
                add(f"{best[1]} and {best[2]} show a strong relationship (absolute correlation {best[0]:.2f}).", "relationship", 70 + best[0] * 25)

        if not insights:
            add(
                f"The dataset contains {len(df):,} records across {len(df.columns)} columns, with {len(numeric.columns)} numeric metrics available for analysis.",
                "overview",
                40,
            )

        return sorted(insights, key=lambda x: x["score"], reverse=True)[:max_insights]

    @staticmethod
    def _preferred_metric(columns, schema):
        for key in ("revenue_column", "profit_column", "quantity_column"):
            value = schema.get(key)
            if value in columns:
                return value
        return str(columns[0]) if len(columns) else None
