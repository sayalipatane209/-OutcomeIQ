import io
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


INDIGO = colors.HexColor("#4F46E5")
VIOLET = colors.HexColor("#7C3AED")
SLATE_DARK = colors.HexColor("#0F172A")
SLATE_MUTED = colors.HexColor("#64748B")
SURFACE_LIGHT = colors.HexColor("#F8FAFC")


def build_attainment_bar_chart(labels: List[str], values: List[float], title: str) -> Drawing:
    drawing = Drawing(460, 190)
    drawing.add(String(10, 174, title, fontName="Helvetica-Bold", fontSize=10, fillColor=SLATE_DARK))

    if not labels or not values:
        return drawing

    chart = VerticalBarChart()
    chart.x = 40
    chart.y = 30
    chart.height = 125
    chart.width = 400
    chart.data = [values]
    chart.strokeColor = colors.HexColor("#CBD5E1")
    chart.valueAxis.valueMin = 0
    chart.valueAxis.valueMax = 100
    chart.valueAxis.valueStep = 20
    chart.categoryAxis.categoryNames = labels
    chart.categoryAxis.labels.boxAnchor = "n"
    chart.categoryAxis.labels.fontSize = 8
    chart.bars[0].fillColor = INDIGO
    chart.bars[0].strokeColor = INDIGO
    drawing.add(chart)
    return drawing


def generate_pdf_report_bytes(report_payload: Dict[str, Any]) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=0.6 * inch,
        leftMargin=0.6 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "OutcomeIQTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=16,
        textColor=INDIGO,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "OutcomeIQSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        textColor=SLATE_MUTED,
        spaceAfter=10,
    )
    h2_style = ParagraphStyle(
        "OutcomeIQH2",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12,
        textColor=SLATE_DARK,
        spaceBefore=10,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "OutcomeIQBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        textColor=SLATE_DARK,
        leading=14,
    )

    elements: List[Any] = []

    institution = report_payload.get("institution_name", "Ashokrao Mane Group of Institutions (AMGOI), Kolhapur")
    elements.append(Paragraph(institution, title_style))
    elements.append(
        Paragraph(
            f"OutcomeIQ Academic Intelligence Report &bull; Report ID: {report_payload.get('report_number')} &bull; Generated: {report_payload.get('generated_at')}",
            subtitle_style,
        )
    )

    meta_rows = [
        ["Report Title", report_payload.get("title", "Academic Attainment Report"), "Approval Status", report_payload.get("approval_status", "Generated")],
        ["Department", report_payload.get("department_name", "All Departments"), "Academic Year", report_payload.get("academic_year", "2026-27")],
        ["Course", report_payload.get("course_label", "All Courses"), "Faculty", report_payload.get("faculty_name", "Faculty / HOD")],
        ["Policy Applied", report_payload.get("policy_summary", "Threshold 60%, L3 >= 70%, 80/20 Direct/Indirect"), "Report Type", report_payload.get("report_type", "Course Outcome Attainment")],
    ]
    meta_table = Table(meta_rows, colWidths=[1.1 * inch, 2.5 * inch, 1.1 * inch, 2.3 * inch])
    meta_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), SURFACE_LIGHT),
            ("BACKGROUND", (2, 0), (2, -1), SURFACE_LIGHT),
            ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ])
    )
    elements.append(meta_table)
    elements.append(Spacer(1, 10))

    # Student statistics summary
    stats = report_payload.get("student_stats") or {}
    if stats:
        elements.append(Paragraph("1. Cohort & Assessment Overview", h2_style))
        stat_text = (
            f"Total Assessed Students: <b>{stats.get('total_students', 0)}</b> &nbsp;|&nbsp; "
            f"Average CO Attainment: <b>{stats.get('avg_co_attainment', 'N/A')}</b> &nbsp;|&nbsp; "
            f"Average PO Attainment: <b>{stats.get('avg_po_attainment', 'N/A')}</b>"
        )
        elements.append(Paragraph(stat_text, body_style))
        elements.append(Spacer(1, 6))

    # CO Attainment Table & Chart
    co_rows = report_payload.get("co_rows") or []
    if co_rows:
        elements.append(Paragraph("2. Course Outcome (CO) Attainment Summary", h2_style))
        tbl_data = [["CO Code", "Eligible", "Met Target", "Direct %", "Indirect %", "Final %", "Level", "Status"]]
        chart_labels: List[str] = []
        chart_vals: List[float] = []
        for r in co_rows:
            final_val = r.get("final_pct")
            tbl_data.append([
                r.get("co_code", ""),
                str(r.get("eligible_students", 0)),
                str(r.get("students_meeting_target", 0)),
                f"{r['direct_pct']}%" if r.get("direct_pct") is not None else "N/A",
                f"{r['indirect_pct']}%" if r.get("indirect_pct") is not None else "N/A",
                f"{final_val}%" if final_val is not None else "N/A",
                f"Level {r['attainment_level']}" if r.get("attainment_level") is not None else "N/A",
                "Target Met" if r.get("target_met") else ("Pending" if final_val is None else "Below Target"),
            ])
            if final_val is not None:
                chart_labels.append(r.get("co_code", ""))
                chart_vals.append(float(final_val))

        co_table = Table(tbl_data, colWidths=[0.7 * inch, 0.7 * inch, 0.85 * inch, 0.85 * inch, 0.85 * inch, 0.85 * inch, 0.8 * inch, 1.4 * inch])
        co_table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), INDIGO),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("ALIGN", (1, 0), (-1, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SURFACE_LIGHT]),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ])
        )
        elements.append(co_table)
        elements.append(Spacer(1, 8))
        if chart_labels:
            elements.append(build_attainment_bar_chart(chart_labels, chart_vals, "Course Outcome Attainment (%)"))
            elements.append(Spacer(1, 6))

    # PO & PSO Attainment Table
    po_rows = report_payload.get("po_rows") or []
    if po_rows:
        elements.append(Paragraph("3. Program Outcome (PO) & PSO Attainment", h2_style))
        po_tbl = [["Outcome", "Title", "Attainment %", "Level", "Target %", "Gap"]]
        po_labels: List[str] = []
        po_vals: List[float] = []
        for r in po_rows:
            val = r.get("attainment_pct")
            po_tbl.append([
                r.get("code", ""),
                (r.get("title", "")[:42] + "...") if len(r.get("title", "")) > 45 else r.get("title", ""),
                f"{val}%" if val is not None else "N/A",
                f"Level {r['attainment_level']}" if r.get("attainment_level") is not None else "N/A",
                f"{r.get('target_pct', 60)}%",
                f"{r['attainment_gap']}%" if r.get("attainment_gap") is not None else "N/A",
            ])
            if val is not None:
                po_labels.append(r.get("code", ""))
                po_vals.append(float(val))
        t_po = Table(po_tbl, colWidths=[0.8 * inch, 2.7 * inch, 0.95 * inch, 0.85 * inch, 0.85 * inch, 0.85 * inch])
        t_po.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), VIOLET),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ALIGN", (2, 0), (-1, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SURFACE_LIGHT]),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ])
        )
        elements.append(t_po)
        elements.append(Spacer(1, 8))
        if po_labels:
            elements.append(build_attainment_bar_chart(po_labels[:12], po_vals[:12], "PO / PSO Attainment (%)"))

    # Mapping Matrix snippet
    mapping_rows = report_payload.get("mapping_rows") or []
    if mapping_rows:
        elements.append(Paragraph("4. Approved CO-PO Correlation Matrix", h2_style))
        headers = ["CO"] + [f"PO{i}" for i in range(1, 13)]
        m_tbl = [headers]
        for mr in mapping_rows:
            row_cells = [mr.get("co_code", "")] + [str(mr.get(f"PO{i}", 0)) for i in range(1, 13)]
            m_tbl.append(row_cells)
        t_map = Table(m_tbl, colWidths=[0.55 * inch] + [0.53 * inch] * 12)
        t_map.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), SLATE_DARK),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ])
        )
        elements.append(t_map)
        elements.append(Spacer(1, 8))

    # Improvement Recommendations
    recs = report_payload.get("recommendations") or []
    if recs:
        elements.append(Paragraph("5. Academic Insights & Improvement Recommendations", h2_style))
        for idx, rec in enumerate(recs, start=1):
            elements.append(Paragraph(f"{idx}. {rec}", body_style))
            elements.append(Spacer(1, 3))

    doc.build(elements)
    return buffer.getvalue()


def generate_excel_report_bytes(report_payload: Dict[str, Any]) -> bytes:
    wb = openpyxl.Workbook()
    header_fill = PatternFill(start_color="4F46E5", end_color="4F46E5", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)
    bold_font = Font(bold=True)

    # Sheet 1: Summary
    ws_sum = wb.active
    ws_sum.title = "Summary"
    ws_sum.append(["Institution", report_payload.get("institution_name", "AMGOI, Kolhapur")])
    ws_sum.append(["Report ID", report_payload.get("report_number", "")])
    ws_sum.append(["Report Title", report_payload.get("title", "")])
    ws_sum.append(["Report Type", report_payload.get("report_type", "")])
    ws_sum.append(["Department", report_payload.get("department_name", "")])
    ws_sum.append(["Academic Year", report_payload.get("academic_year", "")])
    ws_sum.append(["Course", report_payload.get("course_label", "")])
    ws_sum.append(["Faculty", report_payload.get("faculty_name", "")])
    ws_sum.append(["Policy", report_payload.get("policy_summary", "")])
    ws_sum.append(["Approval Status", report_payload.get("approval_status", "Generated")])
    ws_sum.append(["Generated At", report_payload.get("generated_at", "")])
    for row in ws_sum.iter_rows(min_row=1, max_row=11, min_col=1, max_col=1):
        for cell in row:
            cell.font = bold_font
    ws_sum.column_dimensions["A"].width = 24
    ws_sum.column_dimensions["B"].width = 68

    # Sheet 2: CO Attainment
    ws_co = wb.create_sheet("CO Attainment")
    co_headers = ["CO Code", "Eligible Students", "Met Target", "Internal %", "External %", "Direct %", "Indirect %", "Final %", "Level", "Target %", "Status"]
    ws_co.append(co_headers)
    for cell in ws_co[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    for r in report_payload.get("co_rows") or []:
        ws_co.append([
            r.get("co_code"),
            r.get("eligible_students"),
            r.get("students_meeting_target"),
            r.get("internal_pct"),
            r.get("external_pct"),
            r.get("direct_pct"),
            r.get("indirect_pct"),
            r.get("final_pct"),
            r.get("attainment_level"),
            r.get("target_pct"),
            r.get("data_status"),
        ])

    # Sheet 3: PO & PSO Attainment
    ws_po = wb.create_sheet("PO & PSO Attainment")
    po_headers = ["Code", "Title", "Attainment %", "Level", "Target %", "Gap %", "Data Status"]
    ws_po.append(po_headers)
    for cell in ws_po[1]:
        cell.fill = header_fill
        cell.font = header_font

    for r in report_payload.get("po_rows") or []:
        ws_po.append([
            r.get("code"),
            r.get("title"),
            r.get("attainment_pct"),
            r.get("attainment_level"),
            r.get("target_pct"),
            r.get("attainment_gap"),
            r.get("data_status"),
        ])

    # Sheet 4: Mapping Matrix
    ws_map = wb.create_sheet("CO-PO Matrix")
    map_headers = ["CO"] + [f"PO{i}" for i in range(1, 13)] + ["PSO1", "PSO2", "PSO3"]
    ws_map.append(map_headers)
    for cell in ws_map[1]:
        cell.fill = header_fill
        cell.font = header_font

    for mr in report_payload.get("mapping_rows") or []:
        ws_map.append(
            [mr.get("co_code", "")]
            + [mr.get(f"PO{i}", 0) for i in range(1, 13)]
            + [mr.get(f"PSO{j}", 0) for j in range(1, 4)]
        )

    # Sheet 5: Recommendations
    ws_rec = wb.create_sheet("Recommendations")
    ws_rec.append(["#", "Data-Driven Insight / Improvement Action"])
    for cell in ws_rec[1]:
        cell.fill = header_fill
        cell.font = header_font
    for idx, rec in enumerate(report_payload.get("recommendations") or [], start=1):
        ws_rec.append([idx, rec])
    ws_rec.column_dimensions["B"].width = 80

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()
