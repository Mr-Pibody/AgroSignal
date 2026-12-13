"""Génération des exports : CSV (journal + alertes) et PDF (rapport lisible)."""

from __future__ import annotations

import csv
import io
from datetime import UTC, date, datetime
from typing import Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from agrosignal.domain.indicators import Indicator
from agrosignal.models import Alert, CropCycle, FieldObservation, Plot

CSV_FORMATS = ("csv", "pdf")

OBSERVATION_LABELS = {
    "crop_condition": "État de culture",
    "soil_moisture": "Humidité du sol",
    "rainfall": "Pluviométrie observée",
    "pest_symptom": "Ravageur / symptôme",
    "irrigation": "Irrigation",
    "field_work": "Travaux",
    "other": "Autre",
}

ALERT_STATUS_LABELS = {"open": "Ouverte", "acknowledged": "Acquittée", "closed": "Clôturée"}
SEVERITY_LABELS = {"low": "Faible", "medium": "Moyenne", "high": "Élevée"}


def _fmt_dt(value: datetime | None) -> str:
    if value is None:
        return ""
    return value.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")


def _fmt_value(value: dict[str, Any] | None) -> str:
    if not value:
        return ""
    parts: list[str] = []
    if "numeric" in value and value["numeric"] is not None:
        unit = value.get("unit") or ""
        parts.append(f"{value['numeric']} {unit}".strip())
    if value.get("condition"):
        parts.append(str(value["condition"]))
    if value.get("severity") is not None:
        parts.append(f"sévérité {value['severity']}")
    if value.get("text"):
        parts.append(str(value["text"]))
    return " ; ".join(parts)


# --------------------------------------------------------------------------- #
# CSV
# --------------------------------------------------------------------------- #
def observations_csv(
    plot: Plot,
    rows: list[FieldObservation],
    alerts: list[Alert],
    *,
    delimiter: str = ";",
    timezone_label: str = "UTC",
) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=delimiter, quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n")
    writer.writerow(["# AgroSignal — journal de terrain"])
    writer.writerow(["# Parcelle", plot.name, "Superficie (ha)", f"{float(plot.area_ha):.4f}"])
    writer.writerow(["# Coordonnées", f"{float(plot.latitude):.6f}", f"{float(plot.longitude):.6f}"])
    writer.writerow(["# Fuseau horaire", timezone_label, "Généré le", _fmt_dt(datetime.now(UTC))])
    writer.writerow(["# Données de démonstration", "oui" if plot.is_demo else "non"])
    writer.writerow([])
    writer.writerow(
        [
            "observation_id",
            "date_observation_utc",
            "type",
            "type_libelle",
            "valeur",
            "unite",
            "severite",
            "condition",
            "commentaire",
            "auteur",
            "synthetique",
        ]
    )
    for o in rows:
        value = o.value_json or {}
        writer.writerow(
            [
                str(o.id),
                _fmt_dt(o.observed_at),
                o.observation_type.value,
                OBSERVATION_LABELS.get(o.observation_type.value, o.observation_type.value),
                value.get("numeric", ""),
                value.get("unit", ""),
                value.get("severity", ""),
                value.get("condition", ""),
                (o.notes or "").replace("\n", " "),
                o.author.email if o.author else "",
                "oui" if o.is_demo else "non",
            ]
        )
    writer.writerow([])
    writer.writerow(["# Alertes"])
    writer.writerow(
        [
            "alerte_id",
            "code_regle",
            "version_regle",
            "gravite",
            "statut",
            "titre",
            "fenetre_debut",
            "fenetre_fin",
            "creee_le_utc",
            "acquittee_le_utc",
            "note_resolution",
        ]
    )
    for a in alerts:
        writer.writerow(
            [
                str(a.id),
                a.rule_code,
                a.rule_version,
                a.severity,
                a.status.value,
                a.title,
                a.window_start.isoformat(),
                a.window_end.isoformat(),
                _fmt_dt(a.created_at),
                _fmt_dt(a.acknowledged_at),
                (a.resolution_note or "").replace("\n", " "),
            ]
        )
    writer.writerow([])
    writer.writerow(
        [
            "# Avertissement",
            "Alertes et seuils indicatifs — à valider localement par un professionnel. "
            "AgroSignal ne pose pas de diagnostic et ne prescrit aucun traitement.",
        ]
    )
    # BOM UTF-8 pour une ouverture correcte dans Excel.
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


# --------------------------------------------------------------------------- #
# PDF
# --------------------------------------------------------------------------- #
def build_pdf_report(
    *,
    plot: Plot,
    cycle: CropCycle | None,
    indicators: list[Indicator],
    alerts: list[Alert],
    observations: list[FieldObservation],
    weather_meta: dict[str, Any],
    generated_at: datetime | None = None,
    organisation: str = "AgroSignal",
) -> bytes:
    generated_at = generated_at or datetime.now(UTC)
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"Rapport parcelle {plot.name} — AgroSignal",
        author=organisation,
    )
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="Small",
            parent=styles["Normal"],
            fontSize=7.6,
            leading=9.6,
            textColor=colors.HexColor("#3f4a52"),
        )
    )
    styles.add(
        ParagraphStyle(
            name="H2",
            parent=styles["Heading2"],
            fontSize=13,
            spaceBefore=10,
            spaceAfter=4,
            textColor=colors.HexColor("#1c3f2c"),
        )
    )
    styles.add(
        ParagraphStyle(
            name="Warn",
            parent=styles["Normal"],
            fontSize=8,
            leading=10,
            alignment=TA_LEFT,
            textColor=colors.HexColor("#7a4a00"),
            backColor=colors.HexColor("#fff4dd"),
            borderPadding=4,
            spaceBefore=6,
            spaceAfter=6,
        )
    )

    story: list[Any] = []
    story.append(Paragraph("AgroSignal — Rapport de parcelle", styles["Title"]))
    story.append(
        Paragraph(
            f"{plot.name} · {plot.farm.name} · {plot.farm.region} ({plot.farm.country_code})",
            styles["Normal"],
        )
    )
    story.append(
        Paragraph(
            f"Généré le {generated_at.strftime('%Y-%m-%d %H:%M UTC')} — version 1.0.0",
            styles["Small"],
        )
    )

    if plot.is_demo:
        story.append(
            Paragraph(
                "<b>Données de démonstration.</b> Cette parcelle et ses observations sont "
                "synthétiques ; elles ne représentent aucune exploitation réelle.",
                styles["Warn"],
            )
        )
    if weather_meta.get("is_synthetic"):
        story.append(
            Paragraph(
                "<b>Météo synthétique.</b> " + str(weather_meta.get("synthetic_warning") or ""),
                styles["Warn"],
            )
        )

    # --- Identité de la parcelle ---
    story.append(Paragraph("Identification", styles["H2"]))
    identity = [
        ["Champ", "Valeur"],
        ["Parcelle", plot.name],
        ["Exploitation", plot.farm.name],
        ["Région", f"{plot.farm.region} ({plot.farm.country_code})"],
        ["Superficie", f"{float(plot.area_ha):.4f} ha"],
        ["Coordonnées", f"{float(plot.latitude):.6f}, {float(plot.longitude):.6f} (WGS84)"],
        ["Type de sol", plot.soil_type or "non renseigné"],
        ["Irrigation", plot.irrigation_type.value if plot.irrigation_type else "non renseignée"],
    ]
    if cycle is not None:
        identity += [
            ["Culture", f"{cycle.crop_code}" + (f" ({cycle.variety})" if cycle.variety else "")],
            ["Date de plantation", cycle.planting_date.isoformat()],
            [
                "Récolte prévisionnelle",
                cycle.expected_harvest_date.isoformat() if cycle.expected_harvest_date else "non renseignée",
            ],
            ["Stade cultural", cycle.growth_stage or "non renseigné"],
        ]
    story.append(_table(identity, [42 * mm, 120 * mm], styles))

    # --- Indicateurs ---
    story.append(Paragraph("Indicateurs agro-météorologiques", styles["H2"]))
    story.append(
        Paragraph(
            f"Source météo : {weather_meta.get('source')} · récupérée le "
            f"{weather_meta.get('fetched_at', '')[:19].replace('T', ' ')} UTC · "
            f"cache : {'oui' if weather_meta.get('cached') else 'non'} · "
            f"mode dégradé : {'oui' if weather_meta.get('degraded') else 'non'}",
            styles["Small"],
        )
    )
    rows: list[list[str]] = [["Indicateur", "Valeur", "Période", "Formule", "Manquant"]]
    for ind in indicators:
        unit = ind.unit
        value = "n.d." if ind.value is None else f"{ind.value} {unit}".strip()
        rows.append(
            [
                Paragraph(ind.label, styles["Small"]),
                Paragraph(value, styles["Small"]),
                Paragraph(f"{ind.window.start} → {ind.window.end}", styles["Small"]),
                Paragraph(ind.formula, styles["Small"]),
                Paragraph(str(ind.missing_days), styles["Small"]),
            ]
        )
    story.append(_table(rows, [42 * mm, 22 * mm, 30 * mm, 55 * mm, 15 * mm], styles, header=True))
    story.append(Spacer(1, 4))
    story.append(
        Paragraph(
            "Les jours sans donnée ne sont pas remplacés par zéro : le nombre de jours manquants "
            "est affiché et interrompt les séries consécutives.",
            styles["Small"],
        )
    )

    # --- Alertes ---
    story.append(Paragraph("Alertes", styles["H2"]))
    if not alerts:
        story.append(Paragraph("Aucune alerte enregistrée pour cette parcelle.", styles["Normal"]))
    else:
        arows: list[list[str]] = [["Date", "Règle", "Gravité", "Statut", "Titre"]]
        for a in alerts:
            arows.append(
                [
                    Paragraph(a.created_at.strftime("%Y-%m-%d"), styles["Small"]),
                    Paragraph(f"{a.rule_code} v{a.rule_version}", styles["Small"]),
                    Paragraph(SEVERITY_LABELS.get(a.severity, a.severity), styles["Small"]),
                    Paragraph(ALERT_STATUS_LABELS.get(a.status.value, a.status.value), styles["Small"]),
                    Paragraph(a.title, styles["Small"]),
                ]
            )
        story.append(_table(arows, [20 * mm, 38 * mm, 18 * mm, 22 * mm, 66 * mm], styles, header=True))
        story.append(Spacer(1, 4))
        story.append(
            Paragraph(
                "Alertes de suivi fondées sur des seuils indicatifs — à valider localement. "
                "Aucune prescription de produit ni diagnostic automatique.",
                styles["Small"],
            )
        )

    # --- Journal de terrain ---
    story.append(PageBreak())
    story.append(Paragraph("Journal de terrain (30 plus récentes)", styles["H2"]))
    if not observations:
        story.append(Paragraph("Aucune observation enregistrée.", styles["Normal"]))
    else:
        orows: list[list[str]] = [["Date (UTC)", "Type", "Valeur", "Commentaire"]]
        for o in observations[:30]:
            orows.append(
                [
                    Paragraph(_fmt_dt(o.observed_at), styles["Small"]),
                    Paragraph(
                        OBSERVATION_LABELS.get(o.observation_type.value, o.observation_type.value),
                        styles["Small"],
                    ),
                    Paragraph(_fmt_value(o.value_json), styles["Small"]),
                    Paragraph((o.notes or "").replace("\n", " ")[:220], styles["Small"]),
                ]
            )
        story.append(_table(orows, [30 * mm, 34 * mm, 34 * mm, 66 * mm], styles, header=True))

    story.append(Spacer(1, 10))
    story.append(
        Paragraph(
            "Document généré par AgroSignal 1.0.0. Outil de suivi et d'alerte : il ne garantit "
            "aucun rendement et ne remplace pas un conseil agronomique local.",
            styles["Small"],
        )
    )

    doc.build(story)
    return buf.getvalue()


def _table(rows: list[list[Any]], widths: list[float], styles, header: bool = True) -> Table:
    t = Table(rows, colWidths=widths, repeatRows=1 if header else 0)
    style = [
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5cf")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    if header:
        style += [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1c3f2c")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 8.4),
        ]
    t.setStyle(TableStyle(style))
    return t


def pdf_filename(plot: Plot, today: date | None = None) -> str:
    today = today or date.today()
    safe = "".join(c if c.isalnum() or c in "-_" else "-" for c in plot.name.lower())
    return f"agrosignal-rapport-{safe}-{today.isoformat()}.pdf"


def csv_filename(plot: Plot, today: date | None = None) -> str:
    today = today or date.today()
    safe = "".join(c if c.isalnum() or c in "-_" else "-" for c in plot.name.lower())
    return f"agrosignal-journal-{safe}-{today.isoformat()}.csv"
