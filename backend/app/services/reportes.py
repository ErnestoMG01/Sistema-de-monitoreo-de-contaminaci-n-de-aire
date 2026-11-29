import csv
from datetime import datetime
from io import BytesIO, StringIO
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def generar_csv_reporte(
    filas: list[dict[str, Any]],
    tipo: str,
    contaminante: str,
    unidad: str,
) -> BytesIO:
    """Genera un archivo CSV codificado en UTF-8 con BOM para compatibilidad con Excel."""
    text_buffer = StringIO()
    writer = csv.writer(text_buffer)

    if tipo == "estacion":
        writer.writerow(
            [
                "Estación ID",
                "Código",
                "Estación",
                "Contaminante",
                "Unidad",
                "Fecha/Hora",
                "Valor",
                "Nivel de Riesgo",
                "Temperatura (°C)",
                "Viento (m/s)",
            ]
        )
        for row in filas:
            writer.writerow(
                [
                    row.get("estacion_id"),
                    row.get("codigo"),
                    row.get("nombre"),
                    contaminante.upper(),
                    unidad,
                    row.get("fecha_hora"),
                    row.get("valor"),
                    row.get("nivel"),
                    row.get("temperatura_c"),
                    row.get("viento_velocidad_ms"),
                ]
            )
    else:
        writer.writerow(
            [
                "Estación ID",
                "Código",
                "Estación",
                "Contaminante",
                "Unidad",
                "Total Mediciones",
                "Promedio",
                "Máximo",
                "Mínimo",
                "Nivel de Riesgo",
            ]
        )
        for row in filas:
            writer.writerow(
                [
                    row.get("estacion_id"),
                    row.get("codigo"),
                    row.get("nombre"),
                    contaminante.upper(),
                    unidad,
                    row.get("total_mediciones"),
                    row.get("promedio"),
                    row.get("max_val"),
                    row.get("min_val"),
                    row.get("nivel"),
                ]
            )

    bom_bytes = text_buffer.getvalue().encode("utf-8-sig")
    return BytesIO(bom_bytes)


def generar_pdf_reporte(
    resumen: dict[str, Any],
    filas: list[dict[str, Any]],
    filtros: dict[str, Any],
) -> BytesIO:
    """Genera un reporte oficial en formato PDF en memoria utilizando ReportLab."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=42,
        bottomMargin=36,
    )
    styles = getSampleStyleSheet()
    elements: list[Any] = []

    title_style = styles["Title"]
    heading_style = styles["Heading2"]
    normal_style = styles["Normal"]

    elements.append(
        Paragraph("Sistema de Monitoreo de Contaminación del Aire", title_style)
    )
    elements.append(
        Paragraph("Reporte Oficial de Calidad del Aire", styles["Heading3"])
    )
    elements.append(Spacer(1, 8))

    generado_en = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    contaminante = str(filtros.get("contaminante", "pm25")).upper()
    unidad = filtros.get("unidad", "µg/m³")
    tipo = filtros.get("tipo", "contaminante")
    estacion_txt = (
        f"ID {filtros['estacion_id']}"
        if filtros.get("estacion_id") is not None
        else "Todas las estaciones"
    )
    inicio_txt = filtros.get("inicio") or "Sin límite inicial"
    fin_txt = filtros.get("fin") or "Sin límite final"

    meta_lines = (
        f"<b>Fecha de generación:</b> {generado_en}<br/>"
        f"<b>Tipo de reporte:</b> {tipo.capitalize()} &nbsp;|&nbsp; "
        f"<b>Contaminante:</b> {contaminante} ({unidad})<br/>"
        f"<b>Estación:</b> {estacion_txt} &nbsp;|&nbsp; "
        f"<b>Periodo:</b> {inicio_txt} a {fin_txt}"
    )
    elements.append(Paragraph(meta_lines, normal_style))
    elements.append(Spacer(1, 14))

    # Tabla resumen
    elements.append(Paragraph("Resumen Estadístico General", heading_style))
    elements.append(Spacer(1, 6))

    resumen_data = [
        ["Total Mediciones", "Promedio", "Máximo", "Mínimo", "Nivel de Riesgo"],
        [
            str(resumen.get("total_mediciones", 0)),
            f"{resumen['promedio']} {unidad}" if resumen.get("promedio") is not None else "N/D",
            f"{resumen['max_val']} {unidad}" if resumen.get("max_val") is not None else "N/D",
            f"{resumen['min_val']} {unidad}" if resumen.get("min_val") is not None else "N/D",
            str(resumen.get("nivel", "Sin datos")),
        ],
    ]
    resumen_table = Table(resumen_data, colWidths=[105, 105, 105, 105, 115])
    resumen_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#F8FAFC")),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(resumen_table)
    elements.append(Spacer(1, 16))

    # Tabla detalle
    elements.append(Paragraph("Detalle por Estación", heading_style))
    elements.append(Spacer(1, 6))

    if not filas:
        elements.append(
            Paragraph("No se encontraron mediciones para los filtros seleccionados.", normal_style)
        )
    elif tipo == "estacion":
        detail_data = [["Código", "Estación", "Fecha/Hora", f"Valor ({unidad})", "Nivel"]]
        for r in filas[:200]:
            detail_data.append(
                [
                    str(r.get("codigo", "")),
                    str(r.get("nombre", ""))[:28],
                    str(r.get("fecha_hora", ""))[:19],
                    str(r.get("valor", "")),
                    str(r.get("nivel", "")),
                ]
            )
        detail_table = Table(detail_data, colWidths=[65, 155, 125, 95, 95])
    else:
        detail_data = [
            ["Código", "Estación", "Mediciones", "Promedio", "Máximo", "Mínimo", "Nivel"]
        ]
        for r in filas:
            detail_data.append(
                [
                    str(r.get("codigo", "")),
                    str(r.get("nombre", ""))[:24],
                    str(r.get("total_mediciones", 0)),
                    str(r.get("promedio", "N/D")),
                    str(r.get("max_val", "N/D")),
                    str(r.get("min_val", "N/D")),
                    str(r.get("nivel", "")),
                ]
            )
        detail_table = Table(detail_data, colWidths=[60, 145, 65, 65, 65, 65, 70])

    if filas:
        detail_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("ALIGN", (1, 1), (1, -1), "LEFT"),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5F9")]),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(detail_table)

    doc.build(elements)
    buffer.seek(0)
    return buffer
