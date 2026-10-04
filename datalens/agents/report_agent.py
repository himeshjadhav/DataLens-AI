"""
DataLens AI — Report Agent

Generates professional PDF business reports from
the output of the DataLens multi-agent analytics pipeline.
"""

from pathlib import Path
from datetime import datetime
from typing import Optional, Any
import math

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


class ReportAgent:

    def __init__(
        self,
        output_dir: str = "reports"
    ):

        self.output_dir = Path(
            output_dir
        )

        self.output_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        self.font_regular = "Helvetica"
        self.font_bold = "Helvetica-Bold"

        self._register_fonts()

    # =========================================================
    # FONT SETUP
    # =========================================================

    def _register_fonts(self):

        """
        Register DejaVu Sans if available.

        The report uses INR instead of the ₹ glyph to guarantee
        consistent currency rendering across PDF viewers.
        """

        try:

            import matplotlib.font_manager as fm

            regular_path = fm.findfont(
                "DejaVu Sans",
                fallback_to_default=True
            )

            bold_path = fm.findfont(
                "DejaVu Sans:style=bold",
                fallback_to_default=True
            )

            if Path(
                regular_path
            ).exists():

                pdfmetrics.registerFont(
                    TTFont(
                        "DataLensDejaVu",
                        regular_path
                    )
                )

                self.font_regular = (
                    "DataLensDejaVu"
                )

            if Path(
                bold_path
            ).exists():

                pdfmetrics.registerFont(
                    TTFont(
                        "DataLensDejaVuBold",
                        bold_path
                    )
                )

                self.font_bold = (
                    "DataLensDejaVuBold"
                )

        except Exception:

            # Safe fallback
            pass

    # =========================================================
    # SAFE TEXT
    # =========================================================

    def _safe_text(
        self,
        value: Any
    ) -> str:

        if value is None:
            return ""

        text = str(value)

        text = (
            text
            .replace(
                "\x00",
                ""
            )
            .replace(
                "\r",
                ""
            )
        )

        return text

    # =========================================================
    # NUMBER FORMAT
    # =========================================================

    def _format_number(
        self,
        value: Any
    ) -> str:

        try:

            if value is None:
                return ""

            if isinstance(
                value,
                bool
            ):

                return str(value)

            number = float(
                value
            )

            if math.isnan(
                number
            ):

                return ""

            if math.isinf(
                number
            ):

                return str(number)

            return f"{number:,.2f}"

        except Exception:

            return self._safe_text(
                value
            )

    # =========================================================
    # CURRENCY FORMAT
    # =========================================================

    def _format_currency(
        self,
        value: Any
    ) -> str:

        """
        Use INR rather than ₹ to avoid missing-glyph
        rendering problems in generated PDFs.
        """

        formatted = (
            self._format_number(
                value
            )
        )

        if not formatted:
            return ""

        return f"INR {formatted}"

    # =========================================================
    # TABLE VALUE FORMAT
    # =========================================================

    def _format_table_value(
        self,
        value: Any
    ) -> str:

        """
        Convert values into clean PDF table values.

        Example:

        2297200.860299955

        becomes:

        2,297,200.86
        """

        if value is None:
            return ""

        try:

            if isinstance(
                value,
                bool
            ):

                return str(value)

            if isinstance(
                value,
                (int, float)
            ):

                return self._format_number(
                    value
                )

            if isinstance(
                value,
                str
            ):

                cleaned = (
                    value.strip()
                )

                if cleaned == "":
                    return ""

                try:

                    numeric_value = float(
                        cleaned
                    )

                    return self._format_number(
                        numeric_value
                    )

                except Exception:

                    pass

            return self._safe_text(
                value
            )

        except Exception:

            return self._safe_text(
                value
            )

    # =========================================================
    # CLEAN DATA
    # =========================================================

    def _clean_value(
        self,
        value: Any
    ) -> Any:

        if value is None:
            return ""

        try:

            if hasattr(
                value,
                "item"
            ):

                value = value.item()

        except Exception:

            pass

        if isinstance(
            value,
            float
        ):

            if math.isnan(
                value
            ):

                return ""

            if math.isinf(
                value
            ):

                return str(
                    value
                )

        return value

    # =========================================================
    # TABLE CREATION
    # =========================================================

    def _create_table(
        self,
        data,
        col_widths=None
    ):

        if not data:
            return None

        table = Table(
            data,
            colWidths=col_widths,
            repeatRows=1
        )

        table.setStyle(
            TableStyle(
                [

                    # Header background
                    (
                        "BACKGROUND",
                        (0, 0),
                        (-1, 0),
                        colors.HexColor(
                            "#1F2937"
                        ),
                    ),

                    # Header text
                    (
                        "TEXTCOLOR",
                        (0, 0),
                        (-1, 0),
                        colors.white,
                    ),

                    (
                        "FONTNAME",
                        (0, 0),
                        (-1, 0),
                        self.font_bold,
                    ),

                    # Body font
                    (
                        "FONTNAME",
                        (0, 1),
                        (-1, -1),
                        self.font_regular,
                    ),

                    # Font size
                    (
                        "FONTSIZE",
                        (0, 0),
                        (-1, -1),
                        8,
                    ),

                    # Borders
                    (
                        "GRID",
                        (0, 0),
                        (-1, -1),
                        0.4,
                        colors.grey,
                    ),

                    # Vertical alignment
                    (
                        "VALIGN",
                        (0, 0),
                        (-1, -1),
                        "TOP",
                    ),

                    # Padding
                    (
                        "LEFTPADDING",
                        (0, 0),
                        (-1, -1),
                        5,
                    ),

                    (
                        "RIGHTPADDING",
                        (0, 0),
                        (-1, -1),
                        5,
                    ),

                    (
                        "TOPPADDING",
                        (0, 0),
                        (-1, -1),
                        5,
                    ),

                    (
                        "BOTTOMPADDING",
                        (0, 0),
                        (-1, -1),
                        5,
                    ),
                ]
            )
        )

        return table

    # =========================================================
    # SECTION HELPER
    # =========================================================

    def _add_section(
        self,
        story,
        section_number,
        title,
        content
    ):

        if not content:
            return section_number

        story.append(
            Paragraph(
                f"{section_number}. {title}",
                self.styles[
                    "SectionHeading"
                ]
            )
        )

        story.append(
            Spacer(
                1,
                4 * mm
            )
        )

        if isinstance(
            content,
            list
        ):

            for item in content:

                if not item:
                    continue

                text = self._safe_text(
                    item
                )

                # Prevent duplicate bullets
                text = (
                    text
                    .lstrip("• ")
                    .strip()
                )

                # Prevent unsupported currency glyph
                text = text.replace(
                    "₹",
                    "INR "
                )

                story.append(
                    Paragraph(
                        f"• {text}",
                        self.styles[
                            "Body"
                        ]
                    )
                )

                story.append(
                    Spacer(
                        1,
                        1.5 * mm
                    )
                )

        else:

            text = self._safe_text(
                content
            )

            text = text.replace(
                "₹",
                "INR "
            )

            story.append(
                Paragraph(
                    text,
                    self.styles[
                        "Body"
                    ]
                )
            )

        story.append(
            Spacer(
                1,
                5 * mm
            )
        )

        return (
            section_number + 1
        )

    # =========================================================
    # MAIN REPORT GENERATOR
    # =========================================================

    def generate(
        self,
        question: str,
        dataset_id: str,
        answer: Optional[str] = None,
        sql: Optional[str] = None,
        chart_data: Optional[dict] = None,
        kpis: Optional[list] = None,
        table_data: Optional[Any] = None,
        anomalies: Optional[list] = None,
        root_causes: Optional[list] = None,
        recommendations: Optional[list] = None,
        forecast_result: Optional[Any] = None,
    ):

        try:

            timestamp = datetime.now()

            safe_dataset = (
                str(dataset_id)
                .replace(
                    "/",
                    "_"
                )
                .replace(
                    "\\",
                    "_"
                )
                .replace(
                    " ",
                    "_"
                )
            )

            filename = (
                "DataLens_Report_"
                f"{safe_dataset}_"
                f"{timestamp.strftime('%Y%m%d_%H%M%S')}.pdf"
            )

            filepath = (
                self.output_dir /
                filename
            )

            # =================================================
            # STYLES
            # =================================================

            styles = (
                getSampleStyleSheet()
            )

            self.styles = {

                "Title": ParagraphStyle(
                    "DataLensTitle",
                    parent=styles["Title"],
                    fontName=self.font_bold,
                    fontSize=22,
                    leading=26,
                    alignment=TA_CENTER,
                    spaceAfter=6,
                ),

                "Subtitle": ParagraphStyle(
                    "DataLensSubtitle",
                    parent=styles["Normal"],
                    fontName=self.font_regular,
                    fontSize=11,
                    leading=15,
                    alignment=TA_CENTER,
                    textColor=colors.HexColor(
                        "#4B5563"
                    ),
                ),

                "Meta": ParagraphStyle(
                    "DataLensMeta",
                    parent=styles["Normal"],
                    fontName=self.font_regular,
                    fontSize=9,
                    leading=13,
                    alignment=TA_LEFT,
                    textColor=colors.HexColor(
                        "#4B5563"
                    ),
                ),

                "SectionHeading": ParagraphStyle(
                    "DataLensSection",
                    parent=styles["Heading2"],
                    fontName=self.font_bold,
                    fontSize=13,
                    leading=17,
                    textColor=colors.HexColor(
                        "#111827"
                    ),
                    spaceBefore=5,
                    spaceAfter=5,
                ),

                "Body": ParagraphStyle(
                    "DataLensBody",
                    parent=styles["BodyText"],
                    fontName=self.font_regular,
                    fontSize=9.5,
                    leading=14,
                    textColor=colors.HexColor(
                        "#1F2937"
                    ),
                ),

                "Small": ParagraphStyle(
                    "DataLensSmall",
                    parent=styles["BodyText"],
                    fontName=self.font_regular,
                    fontSize=8,
                    leading=11,
                    textColor=colors.HexColor(
                        "#4B5563"
                    ),
                ),

                "SQL": ParagraphStyle(
                    "DataLensSQL",
                    parent=styles["Code"],
                    fontName=self.font_regular,
                    fontSize=7.5,
                    leading=10,
                    textColor=colors.HexColor(
                        "#111827"
                    ),
                    backColor=colors.HexColor(
                        "#F3F4F6"
                    ),
                    borderPadding=6,
                ),
            }

            # =================================================
            # DOCUMENT
            # =================================================

            doc = SimpleDocTemplate(
                str(filepath),
                pagesize=A4,
                rightMargin=15 * mm,
                leftMargin=15 * mm,
                topMargin=16 * mm,
                bottomMargin=17 * mm,
                title=(
                    "DataLens AI Business "
                    "Analytics Report"
                ),
                author="DataLens AI",
            )

            story = []

            # =================================================
            # HEADER
            # =================================================

            story.append(
                Paragraph(
                    "DataLens AI",
                    self.styles[
                        "Title"
                    ]
                )
            )

            story.append(
                Paragraph(
                    "Intelligent Business Analytics Report",
                    self.styles[
                        "Subtitle"
                    ]
                )
            )

            story.append(
                Spacer(
                    1,
                    6 * mm
                )
            )

            metadata = [

                [
                    "Dataset",
                    self._safe_text(
                        dataset_id
                    ),
                ],

                [
                    "Generated",
                    timestamp.strftime(
                        "%d %B %Y, %I:%M %p"
                    ),
                ],

                [
                    "User Query",
                    self._safe_text(
                        question
                    ),
                ],
            ]

            meta_table = Table(
                metadata,
                colWidths=[
                    30 * mm,
                    145 * mm
                ]
            )

            meta_table.setStyle(
                TableStyle(
                    [

                        (
                            "FONTNAME",
                            (0, 0),
                            (0, -1),
                            self.font_bold,
                        ),

                        (
                            "FONTNAME",
                            (1, 0),
                            (1, -1),
                            self.font_regular,
                        ),

                        (
                            "FONTSIZE",
                            (0, 0),
                            (-1, -1),
                            8.5,
                        ),

                        (
                            "TEXTCOLOR",
                            (0, 0),
                            (-1, -1),
                            colors.HexColor(
                                "#374151"
                            ),
                        ),

                        (
                            "VALIGN",
                            (0, 0),
                            (-1, -1),
                            "TOP",
                        ),

                        (
                            "BOTTOMPADDING",
                            (0, 0),
                            (-1, -1),
                            4,
                        ),
                    ]
                )
            )

            story.append(
                meta_table
            )

            story.append(
                Spacer(
                    1,
                    6 * mm
                )
            )

            # =================================================
            # DYNAMIC SECTION NUMBER
            # =================================================

            section_number = 1

            # =================================================
            # EXECUTIVE SUMMARY
            # =================================================

            executive_summary = []

            if answer:

                cleaned_answer = (
                    self._safe_text(
                        answer
                    )
                )

                cleaned_answer = (
                    cleaned_answer
                    .lstrip("• ")
                    .strip()
                )

                cleaned_answer = (
                    cleaned_answer
                    .replace(
                        "₹",
                        "INR "
                    )
                )

                executive_summary.append(
                    cleaned_answer
                )

            elif kpis:

                executive_summary.append(
                    "The analysis generated business "
                    "performance metrics and supporting "
                    "analytical findings."
                )

            else:

                executive_summary.append(
                    "DataLens AI completed the requested "
                    "analysis using the available dataset."
                )

            section_number = (
                self._add_section(
                    story,
                    section_number,
                    "Executive Summary",
                    executive_summary
                )
            )

            # =================================================
            # KPI SECTION
            # =================================================

            if kpis:

                story.append(
                    Paragraph(
                        f"{section_number}. "
                        "Key Performance Indicators",
                        self.styles[
                            "SectionHeading"
                        ]
                    )
                )

                story.append(
                    Spacer(
                        1,
                        2 * mm
                    )
                )

                kpi_rows = [
                    [
                        "KPI",
                        "Value"
                    ]
                ]

                for kpi in kpis:

                    if isinstance(
                        kpi,
                        dict
                    ):

                        name = (
                            kpi.get(
                                "name"
                            )
                            or kpi.get(
                                "metric"
                            )
                            or kpi.get(
                                "label"
                            )
                            or "KPI"
                        )

                        if "value" in kpi:

                            value = (
                                kpi.get(
                                    "value"
                                )
                            )

                        else:

                            value = (
                                kpi.get(
                                    "result"
                                )
                            )

                        if isinstance(
                            value,
                            (int, float)
                        ):

                            value = (
                                self._format_number(
                                    value
                                )
                            )

                        elif value is not None:

                            value = (
                                self._safe_text(
                                    value
                                )
                            )

                        kpi_rows.append(
                            [
                                self._safe_text(
                                    name
                                ),
                                self._safe_text(
                                    value
                                ),
                            ]
                        )

                    else:

                        kpi_rows.append(
                            [
                                "KPI",
                                self._safe_text(
                                    kpi
                                ),
                            ]
                        )

                table = (
                    self._create_table(
                        kpi_rows,
                        [
                            100 * mm,
                            75 * mm
                        ]
                    )
                )

                if table:

                    story.append(
                        table
                    )

                story.append(
                    Spacer(
                        1,
                        4 * mm
                    )
                )

                section_number += 1

            # =================================================
            # QUERY RESULTS
            # =================================================

            if table_data:

                story.append(
                    Paragraph(
                        f"{section_number}. "
                        "Query Results",
                        self.styles[
                            "SectionHeading"
                        ]
                    )
                )

                story.append(
                    Spacer(
                        1,
                        2 * mm
                    )
                )

                result_rows = []

                # -------------------------------------------------
                # STANDARD DATALENS FORMAT
                # -------------------------------------------------

                if isinstance(
                    table_data,
                    dict
                ):

                    headers = (
                        table_data.get(
                            "headers",
                            []
                        )
                    )

                    rows = (
                        table_data.get(
                            "rows",
                            []
                        )
                    )

                    if headers:

                        result_rows.append(
                            [
                                self._safe_text(
                                    header
                                )
                                for header in headers
                            ]
                        )

                        for row in rows:

                            if isinstance(
                                row,
                                dict
                            ):

                                result_rows.append(
                                    [
                                        self._format_table_value(
                                            row.get(
                                                header,
                                                ""
                                            )
                                        )
                                        for header in headers
                                    ]
                                )

                            elif isinstance(
                                row,
                                (list, tuple)
                            ):

                                result_rows.append(
                                    [
                                        self._format_table_value(
                                            value
                                        )
                                        for value in row
                                    ]
                                )

                    # -------------------------------------------------
                    # Alternative format
                    # -------------------------------------------------

                    elif (
                        "columns" in table_data
                        and "data" in table_data
                    ):

                        headers = (
                            table_data[
                                "columns"
                            ]
                        )

                        result_rows.append(
                            [
                                self._safe_text(
                                    header
                                )
                                for header in headers
                            ]
                        )

                        for row in (
                            table_data[
                                "data"
                            ]
                        ):

                            if isinstance(
                                row,
                                dict
                            ):

                                result_rows.append(
                                    [
                                        self._format_table_value(
                                            row.get(
                                                header,
                                                ""
                                            )
                                        )
                                        for header in headers
                                    ]
                                )

                    # -------------------------------------------------
                    # Generic fallback
                    # -------------------------------------------------

                    else:

                        result_rows.append(
                            [
                                "Column",
                                "Value"
                            ]
                        )

                        for key, value in (
                            table_data.items()
                        ):

                            if key == "total_rows":
                                continue

                            result_rows.append(
                                [
                                    self._safe_text(
                                        key
                                    ),
                                    self._format_table_value(
                                        value
                                    ),
                                ]
                            )

                # =================================================
                # LIST FORMAT
                # =================================================

                elif isinstance(
                    table_data,
                    list
                ):

                    if (
                        table_data
                        and isinstance(
                            table_data[0],
                            dict
                        )
                    ):

                        headers = list(
                            table_data[
                                0
                            ].keys()
                        )

                        result_rows.append(
                            [
                                self._safe_text(
                                    header
                                )
                                for header in headers
                            ]
                        )

                        for row in table_data:

                            result_rows.append(
                                [
                                    self._format_table_value(
                                        row.get(
                                            header,
                                            ""
                                        )
                                    )
                                    for header in headers
                                ]
                            )

                # =================================================
                # DATAFRAME FORMAT
                # =================================================

                elif hasattr(
                    table_data,
                    "columns"
                ):

                    headers = list(
                        table_data.columns
                    )

                    result_rows.append(
                        [
                            self._safe_text(
                                header
                            )
                            for header in headers
                        ]
                    )

                    for _, row in (
                        table_data.iterrows()
                    ):

                        result_rows.append(
                            [
                                self._format_table_value(
                                    value
                                )
                                for value in row.tolist()
                            ]
                        )

                # =================================================
                # CREATE RESULT TABLE
                # =================================================

                if len(
                    result_rows
                ) > 1:

                    # Limit large result sets
                    result_rows = (
                        result_rows[:21]
                    )

                    number_of_columns = (
                        len(
                            result_rows[0]
                        )
                    )

                    if (
                        number_of_columns
                        == 1
                    ):

                        column_widths = [
                            175 * mm
                        ]

                    elif (
                        number_of_columns
                        == 2
                    ):

                        column_widths = [
                            87 * mm,
                            88 * mm
                        ]

                    else:

                        column_widths = None

                    table = (
                        self._create_table(
                            result_rows,
                            column_widths
                        )
                    )

                    if table:

                        story.append(
                            table
                        )

                    story.append(
                        Spacer(
                            1,
                            4 * mm
                        )
                    )

                    section_number += 1

            # =================================================
            # GENERATED SQL
            # =================================================

            if sql:

                story.append(
                    Paragraph(
                        f"{section_number}. "
                        "Generated SQL",
                        self.styles[
                            "SectionHeading"
                        ]
                    )
                )

                story.append(
                    Spacer(
                        1,
                        2 * mm
                    )
                )

                sql_text = (
                    self._safe_text(
                        sql
                    )
                )

                sql_text = (
                    sql_text
                    .replace(
                        "&",
                        "&amp;"
                    )
                    .replace(
                        "<",
                        "&lt;"
                    )
                    .replace(
                        ">",
                        "&gt;"
                    )
                    .replace(
                        "\n",
                        "<br/>"
                    )
                )

                story.append(
                    Paragraph(
                        sql_text,
                        self.styles[
                            "SQL"
                        ]
                    )
                )

                story.append(
                    Spacer(
                        1,
                        4 * mm
                    )
                )

                section_number += 1

            # =================================================
            # ANOMALY DETECTION
            # =================================================

            if anomalies:

                anomaly_items = []

                for anomaly in anomalies:

                    if isinstance(
                        anomaly,
                        dict
                    ):

                        entity = (
                            anomaly.get(
                                "entity"
                            )
                            or anomaly.get(
                                "entity_name"
                            )
                            or anomaly.get(
                                "customer"
                            )
                            or ""
                        )

                        metric = (
                            anomaly.get(
                                "metric"
                            )
                            or ""
                        )

                        direction = (
                            anomaly.get(
                                "direction"
                            )
                            or ""
                        )

                        severity = (
                            anomaly.get(
                                "severity"
                            )
                            or ""
                        )

                        deviation = (
                            anomaly.get(
                                "deviation_pct"
                            )
                            or anomaly.get(
                                "deviation"
                            )
                        )

                        explanation = (
                            anomaly.get(
                                "explanation"
                            )
                            or ""
                        )

                        text = (
                            self._safe_text(
                                entity
                            )
                        )

                        if metric:

                            text += (
                                " — "
                                + self._safe_text(
                                    metric
                                )
                            )

                        if direction:

                            text += (
                                " — "
                                + self._safe_text(
                                    direction
                                )
                            )

                        if severity:

                            text += (
                                " — Severity: "
                                + self._safe_text(
                                    severity
                                )
                            )

                        if deviation not in (
                            None,
                            ""
                        ):

                            text += (
                                " — Deviation: "
                                + self._safe_text(
                                    deviation
                                )
                                + "%"
                            )

                        if explanation:

                            text += (
                                " — "
                                + self._safe_text(
                                    explanation
                                )
                            )

                        anomaly_items.append(
                            text
                        )

                    else:

                        anomaly_items.append(
                            self._safe_text(
                                anomaly
                            )
                        )

                section_number = (
                    self._add_section(
                        story,
                        section_number,
                        "Anomaly Detection",
                        anomaly_items
                    )
                )

            # =================================================
            # ROOT CAUSE ANALYSIS
            # =================================================

            if root_causes:

                root_items = []

                for item in root_causes:

                    if isinstance(
                        item,
                        dict
                    ):

                        explanation = (
                            item.get(
                                "explanation"
                            )
                            or item.get(
                                "finding"
                            )
                            or item.get(
                                "reason"
                            )
                            or item.get(
                                "description"
                            )
                        )

                        if explanation:

                            root_items.append(
                                self._safe_text(
                                    explanation
                                )
                            )

                        else:

                            root_items.append(
                                self._safe_text(
                                    item
                                )
                            )

                    else:

                        root_items.append(
                            self._safe_text(
                                item
                            )
                        )

                section_number = (
                    self._add_section(
                        story,
                        section_number,
                        "Root Cause Analysis",
                        root_items
                    )
                )

            # =================================================
            # STRATEGIC RECOMMENDATIONS
            # =================================================

            if recommendations:

                recommendation_items = []

                for item in recommendations:

                    if isinstance(
                        item,
                        dict
                    ):

                        recommendation = (
                            item.get(
                                "recommendation"
                            )
                            or item.get(
                                "action"
                            )
                            or item.get(
                                "text"
                            )
                            or item.get(
                                "description"
                            )
                        )

                        if recommendation:

                            recommendation_items.append(
                                self._safe_text(
                                    recommendation
                                )
                            )

                        else:

                            recommendation_items.append(
                                self._safe_text(
                                    item
                                )
                            )

                    else:

                        recommendation_items.append(
                            self._safe_text(
                                item
                            )
                        )

                section_number = (
                    self._add_section(
                        story,
                        section_number,
                        "Strategic Recommendations",
                        recommendation_items
                    )
                )

            # =================================================
            # FORECAST
            # =================================================

            if forecast_result:

                forecast_items = []

                if isinstance(
                    forecast_result,
                    dict
                ):

                    message = (
                        forecast_result.get(
                            "message"
                        )
                        or forecast_result.get(
                            "summary"
                        )
                    )

                    if message:

                        forecast_items.append(
                            self._safe_text(
                                message
                            )
                        )

                    forecast_data = (
                        forecast_result.get(
                            "data"
                        )
                        or forecast_result.get(
                            "forecast"
                        )
                        or forecast_result.get(
                            "results"
                        )
                    )

                    if isinstance(
                        forecast_data,
                        list
                    ):

                        for item in forecast_data:

                            if isinstance(
                                item,
                                dict
                            ):

                                period = (
                                    item.get(
                                        "period"
                                    )
                                    or item.get(
                                        "date"
                                    )
                                    or item.get(
                                        "ds"
                                    )
                                    or ""
                                )

                                value = (
                                    item.get(
                                        "forecast"
                                    )
                                    or item.get(
                                        "prediction"
                                    )
                                    or item.get(
                                        "value"
                                    )
                                )

                                if value is not None:

                                    value = (
                                        self._format_number(
                                            value
                                        )
                                    )

                                forecast_items.append(
                                    (
                                        f"{period}: "
                                        f"{value}"
                                    )
                                )

                    elif forecast_data:

                        forecast_items.append(
                            self._safe_text(
                                forecast_data
                            )
                        )

                elif isinstance(
                    forecast_result,
                    list
                ):

                    for item in (
                        forecast_result
                    ):

                        forecast_items.append(
                            self._safe_text(
                                item
                            )
                        )

                else:

                    forecast_items.append(
                        self._safe_text(
                            forecast_result
                        )
                    )

                section_number = (
                    self._add_section(
                        story,
                        section_number,
                        "Forecast",
                        forecast_items
                    )
                )

            # =================================================
            # PAGE FOOTER
            # =================================================

            def add_page_footer(
                canvas,
                doc
            ):

                canvas.saveState()

                canvas.setFont(
                    self.font_regular,
                    7
                )

                canvas.setFillColor(
                    colors.HexColor(
                        "#6B7280"
                    )
                )

                # Footer text
                canvas.drawCentredString(
                    A4[0] / 2,
                    12 * mm,
                    (
                        "Generated automatically by "
                        "DataLens AI Multi-Agent "
                        "Analytics Platform."
                    )
                )

                # Page number
                canvas.drawCentredString(
                    A4[0] / 2,
                    7 * mm,
                    (
                        "DataLens AI  •  "
                        f"Page {doc.page}"
                    )
                )

                canvas.restoreState()

            # =================================================
            # BUILD PDF
            # =================================================

            doc.build(
                story,
                onFirstPage=add_page_footer,
                onLaterPages=add_page_footer,
            )

            return {
                "success": True,
                "filename": filename,
                "path": str(filepath),
                "message": (
                    "PDF report generated successfully."
                ),
            }

        except Exception as e:

            return {
                "success": False,
                "filename": None,
                "path": None,
                "message": str(e),
            }