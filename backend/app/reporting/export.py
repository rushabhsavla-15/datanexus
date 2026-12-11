"""Render the same authorized report payload in each download format."""

import csv
from io import BytesIO, StringIO
from xml.sax.saxutils import escape

WORKSTATION_METRICS = {
    "json_created",
    "json_modified",
    "json_modifications",
    "images_worked_on",
    "annotation_ready",
    "last_synchronization",
    "remaining_without_activity",
}
WORKFLOW_ACTIONS = {
    "ALLOCATED",
    "SUBMITTED",
    "VALIDATED",
    "REJECTED",
    "RESUBMITTED",
    "REWORK_DISPATCHED",
}
METRIC_LABELS = {
    "allocated": "Images allocated in period",
    "submitted": "Images submitted in period",
    "validated": "Images approved in period",
    "rejected": "Images rejected in period",
    "sent_for_rework": "Images sent for correction in period",
    "resubmitted": "Images resubmitted in period",
    "pending_validation": "Awaiting review at snapshot",
    "pending_rework": "Awaiting correction at snapshot",
    "unfinished_allocated": "Unfinished allocated at snapshot",
}


def without_workstation_metrics(row):
    return {key: value for key, value in row.items() if key not in WORKSTATION_METRICS}


def sheets(report):
    summary = [
        {
            "metric": "Reporting period",
            "value": f"{report['first']} to {report['last']}",
        },
        {"metric": "Time zone", "value": report["timezone"]},
        {"metric": "Activity through", "value": report["activity_through"]},
        {"metric": "Generated at", "value": report.get("generated_at")},
    ]
    total = next((row for row in report["activity"] if row["level"] == "total"), {})
    snapshot = [
        without_workstation_metrics(row)
        for row in report["snapshot"] or []
        if row.get("level") in ("total", "project")
    ]
    backlog = next((row for row in snapshot if row.get("level") == "total"), {})
    summary.extend(
        {"metric": key, "value": source[key]}
        for source, keys in (
            (
                total,
                (
                    "allocated",
                    "submitted",
                    "validated",
                    "rejected",
                    "sent_for_rework",
                    "resubmitted",
                ),
            ),
            (backlog, ("pending_validation", "pending_rework", "unfinished_allocated")),
        )
        for key in keys
        if source.get(key) is not None
    )
    return {
        "Executive Summary": summary,
        "Annotator Performance": [
            without_workstation_metrics(r)
            for r in report["activity"]
            if r["level"] in ("annotator", "contribution")
        ],
        "Project Progress": [
            without_workstation_metrics(r)
            for r in report["activity"]
            if r["level"] == "project"
        ],
        "Task Details": report["tasks"],
        "Re-annotation History": [
            r for r in report["decisions"] if r["action"] in ("REJECTED", "RESUBMITTED")
        ],
        "Backlog Snapshot": snapshot,
        "Rejection Reasons": report["reasons"],
        "Activity Trend": [
            row for row in report["trend"] if row.get("action") in WORKFLOW_ACTIONS
        ],
    }


def safe_cell(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def render(report, kind, report_type="management"):
    tables = sheets(report)
    sections = {
        "annotators": (
            "Executive Summary",
            "Annotator Performance",
            "Task Details",
            "Re-annotation History",
        ),
        "projects": (
            "Executive Summary",
            "Project Progress",
            "Annotator Performance",
            "Backlog Snapshot",
            "Rejection Reasons",
        ),
        "summary": ("Executive Summary", "Backlog Snapshot", "Rejection Reasons"),
    }
    if report_type in sections:
        tables = {section: tables[section] for section in sections[report_type]}
    if kind == "csv":
        output = StringIO()
        columns = list(
            dict.fromkeys(
                key for data in tables.values() for row in data for key in row
            )
        )
        writer = csv.DictWriter(output, fieldnames=["section", *columns])
        writer.writeheader()
        for section, data in tables.items():
            writer.writerows(
                {
                    "section": section,
                    **{key: safe_cell(value) for key, value in row.items()},
                }
                for row in data
            )
        return output.getvalue().encode("utf-8-sig"), "text/csv"

    output = BytesIO()
    if kind == "xlsx":
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill

        workbook = Workbook(write_only=True)
        from openpyxl.cell import WriteOnlyCell
        from openpyxl.utils import get_column_letter

        for name, data in tables.items():
            tab = workbook.create_sheet(name)
            tab.freeze_panes = "A2"
            columns = list(data[0]) if data else ["No records"]
            headers = []
            for index, column in enumerate(columns, 1):
                cell = WriteOnlyCell(tab, column.replace("_", " ").title())
                cell.font = Font(color="FFFFFF", bold=True)
                cell.fill = PatternFill("solid", fgColor="17365D")
                headers.append(cell)
                tab.column_dimensions[get_column_letter(index)].width = 24
            tab.append(headers)
            for row in data:
                tab.append([safe_cell(row.get(column)) for column in columns])
        workbook.save(output)
        return (
            output.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.platypus import (
        LongTable,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    styles = getSampleStyleSheet()
    cell = ParagraphStyle("ReportCell", fontSize=7, leading=9, splitLongWords=True)
    navy = colors.HexColor("#17365D")
    doc = SimpleDocTemplate(
        output,
        pagesize=landscape(A4),
        title="DataNexus Daily Annotation Report",
        topMargin=42,
        bottomMargin=42,
    )
    elements = [
        Paragraph("DataNexus", styles["Heading2"]),
        Paragraph("Annotation Productivity &amp; Project Progress", styles["Title"]),
        Paragraph(
            f"{report['first']} to {report['last']} · {escape(report['timezone'])}",
            styles["Normal"],
        ),
        Spacer(1, 12),
    ]
    total = next((r for r in report["activity"] if r["level"] == "total"), {})
    keys = ("allocated", "submitted", "validated", "rejected", "resubmitted")
    cards = Table(
        [
            [
                Paragraph(
                    f"<b>{total.get(key, 0):,}</b><br/>{key.title()}", styles["Normal"]
                )
                for key in keys
            ]
        ],
        colWidths=[doc.width / len(keys)] * len(keys),
    )
    cards.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#E8EFF8")),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
            ]
        )
    )
    elements.extend([cards, Spacer(1, 12)])
    from reportlab.graphics.shapes import Drawing, Rect, String

    chart = Drawing(460, 100)
    maximum = max((total.get(key, 0) for key in keys), default=0) or 1
    for index, key in enumerate(keys):
        y = 82 - 17 * index
        value = total.get(key, 0)
        chart.add(String(0, y, key.title(), fontSize=8, fillColor=navy))
        chart.add(
            Rect(75, y - 2, 315 * value / maximum, 9, strokeColor=None, fillColor=navy)
        )
        chart.add(String(400, y, str(value), fontSize=8, fillColor=navy))
    elements.append(chart)
    for name, data in tables.items():
        elements.append(Paragraph(escape(name), styles["Heading2"]))
        if not data:
            elements.append(
                Paragraph("No records available for this period.", styles["Normal"])
            )
            continue
        columns = [
            key
            for key in data[0]
            if key not in ("project_id", "annotator_id", "level", "is_total")
        ]
        def _is_seconds_col(col_key: str) -> bool:
            return col_key.endswith("_seconds") or col_key == "elapsed_seconds_per_image"

        def _format_header(col_key: str) -> str:
            if col_key == "elapsed_seconds_per_image":
                return "Elapsed Hours Per Image"
            if col_key.endswith("_seconds"):
                return col_key[:-8].replace("_", " ").title() + " Hours"
            return col_key.replace("_", " ").title()

        def _format_cell(col_key: str, val) -> str:
            if val is None:
                return "—"
            if col_key == "metric":
                return str(METRIC_LABELS.get(val, val))
            if _is_seconds_col(col_key) and isinstance(val, (int, float)) and not isinstance(val, bool):
                hrs = float(val) / 3600.0
                return f"{hrs:.2f}" if (hrs == 0 or abs(hrs) >= 0.01) else f"{hrs:.4f}"
            return str(val)

        header = [
            Paragraph(
                f'<font color="white">{escape(_format_header(key))}</font>',
                cell,
            )
            for key in columns
        ]
        content = [
            [
                Paragraph(
                    escape(_format_cell(key, row.get(key))),
                    cell,
                )
                for key in columns
            ]
            for row in data
        ]
        table = LongTable(
            [header, *content],
            repeatRows=1,
            colWidths=[doc.width / len(columns)] * len(columns),
            splitInRow=1,
        )
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), navy),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.HexColor("#F1F5F9")],
                    ),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        elements.append(table)

    def footer(canvas, document):
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(navy)
        canvas.drawString(72, 24, "DataNexus  •  Management reporting")
        canvas.drawRightString(document.pagesize[0] - 72, 24, f"Page {document.page}")

    doc.build(elements, onFirstPage=footer, onLaterPages=footer)
    return output.getvalue(), "application/pdf"
