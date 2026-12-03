"""Analysis-report PDF export (BACKEND).

Renders a candidate's full assessment analysis report to a downloadable PDF
using ReportLab (pure Python, installs cleanly on Render). Mirrors what the
report web page shows: headline score, skill breakdown, written and interview
evidence with AI evaluation, development recommendations, and evaluator
oversight notes.
"""
import io

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table,
                                TableStyle, HRFlowable)

PRIMARY = colors.HexColor("#4b47b8")
INK = colors.HexColor("#1f2430")
MUTED = colors.HexColor("#6b7280")
GOOD = colors.HexColor("#15803d")
BAD = colors.HexColor("#b91c1c")


def _styles():
    ss = getSampleStyleSheet()
    styles = {
        "h1": ParagraphStyle("h1", parent=ss["Heading1"], textColor=PRIMARY,
                             fontSize=20, spaceAfter=2),
        "h2": ParagraphStyle("h2", parent=ss["Heading2"], textColor=INK,
                             fontSize=13, spaceBefore=12, spaceAfter=4),
        "body": ParagraphStyle("body", parent=ss["BodyText"], textColor=INK,
                               fontSize=9.5, leading=14, alignment=TA_LEFT),
        "muted": ParagraphStyle("muted", parent=ss["BodyText"], textColor=MUTED,
                                fontSize=8.5, leading=12),
        "small": ParagraphStyle("small", parent=ss["BodyText"], textColor=INK,
                                fontSize=8.5, leading=12),
    }
    return styles


def _esc(text):
    return (str(text or "").replace("&", "&amp;")
            .replace("<", "&lt;").replace(">", "&gt;"))


def build_report_pdf(session, report, meta, comp_detail, written_evidence,
                     interview_items, reviews):
    """Return the report as PDF bytes."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, topMargin=18 * mm, bottomMargin=16 * mm,
                            leftMargin=16 * mm, rightMargin=16 * mm,
                            title=f"MERTI Analysis — {session.user.full_name}")
    st = _styles()
    flow = []

    flow.append(Paragraph("MERTI — Assessment Analysis", st["h1"]))
    flow.append(Paragraph(
        f"{_esc(meta['name'])} &nbsp;·&nbsp; attempt {session.attempt} &nbsp;·&nbsp; "
        f"{report.created_at.strftime('%d %b %Y, %H:%M')}", st["muted"]))
    flow.append(Paragraph(f"Candidate: <b>{_esc(session.user.full_name)}</b>", st["muted"]))
    flow.append(Spacer(1, 6))
    flow.append(HRFlowable(width="100%", color=colors.HexColor("#e5e7eb")))

    # Headline
    iv = (f"{int(report.interview_score)}/100" if report.interview_score is not None
          else "skipped")
    head = Table([[
        Paragraph(f"<font size=26 color='#4b47b8'><b>{int(report.overall_score)}</b></font>"
                  f"<font size=11 color='#6b7280'>/100</font><br/>"
                  f"<font size=10><b>{_esc(report.level)}</b></font>", st["body"]),
        Paragraph(f"Written <b>{int(report.mcq_score)}</b>/100 &nbsp;·&nbsp; "
                  f"AI interview <b>{iv}</b><br/><br/>{_esc(report.summary)}", st["body"]),
    ]], colWidths=[40 * mm, 123 * mm])
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                              ("LEFTPADDING", (0, 0), (-1, -1), 0),
                              ("TOPPADDING", (0, 0), (-1, -1), 8)]))
    flow.append(head)

    # Strengths / weaknesses
    flow.append(Paragraph("Strengths &amp; development areas", st["h2"]))
    s_txt = ", ".join(report.strengths) or "No area reached the 70+ strength threshold."
    w_txt = ", ".join(report.weaknesses) or "No clear weak areas."
    flow.append(Paragraph(f"<font color='#15803d'><b>Strong:</b></font> {_esc(s_txt)}", st["body"]))
    flow.append(Paragraph(f"<font color='#b91c1c'><b>Improve:</b></font> {_esc(w_txt)}", st["body"]))

    # Skill breakdown table
    flow.append(Paragraph("Skill breakdown", st["h2"]))
    rows = [["Competency", "Score", "Questions"]]
    for c in comp_detail:
        rows.append([c["name"], f"{c['score']}/100", str(c["count"])])
    tbl = Table(rows, colWidths=[95 * mm, 34 * mm, 34 * mm])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f4f6")]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#e5e7eb")),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    flow.append(tbl)

    # Written evidence
    if written_evidence:
        flow.append(Paragraph("Written answers — evidence &amp; evaluation", st["h2"]))
        for i, it in enumerate(written_evidence, 1):
            d = it.ai_detail or {}
            flow.append(Paragraph(
                f"<b>Q{i} · {_esc(it.competency.replace('_',' ').title())}</b> "
                f"· difficulty {it.difficulty}/5"
                + (" · follow-up" if it.is_followup else ""), st["muted"]))
            flow.append(Paragraph(_esc(it.prompt), st["small"]))
            flow.append(Paragraph(f"<i>Answer:</i> {_esc(it.answer_text)}", st["body"]))
            flow.append(Paragraph(f"<b>AI evaluation: {int(it.ai_score)}/100</b>", st["small"]))
            if d.get("breakdown"):
                for b in d["breakdown"]:
                    flow.append(Paragraph(
                        f"&nbsp;&nbsp;• {_esc(b['label'])}: {b['score']}/{b['max']} "
                        f"— {_esc(b['note'])}", st["muted"]))
            if d.get("covered"):
                flow.append(Paragraph("&nbsp;&nbsp;Covered: " + _esc(", ".join(d["covered"])), st["muted"]))
            if d.get("missing"):
                flow.append(Paragraph("&nbsp;&nbsp;Missed: " + _esc(", ".join(d["missing"])), st["muted"]))
            if it.ai_feedback:
                flow.append(Paragraph(_esc(it.ai_feedback), st["muted"]))
            if d.get("improve"):
                flow.append(Paragraph("<b>Areas to improve:</b>", st["small"]))
                for a in d["improve"]:
                    flow.append(Paragraph(f"&nbsp;&nbsp;• {_esc(a)}", st["muted"]))
            flow.append(Spacer(1, 4))

    # Interview evidence
    if interview_items:
        flow.append(Paragraph("AI interview — evidence &amp; evaluation", st["h2"]))
        for i, it in enumerate(interview_items, 1):
            dd = it.ai_detail or {}
            flow.append(Paragraph(f"<b>Q{i}.</b> {_esc(it.prompt)}", st["small"]))
            flow.append(Paragraph(f"<i>Answer:</i> {_esc(it.answer_text)}", st["body"]))
            flow.append(Paragraph(f"<b>AI evaluation: {int(it.ai_score)}/100</b> — "
                                  f"{_esc(it.ai_feedback)}", st["muted"]))
            if dd.get("improve"):
                flow.append(Paragraph("<b>Areas to improve:</b>", st["small"]))
                for a in dd["improve"]:
                    flow.append(Paragraph(f"&nbsp;&nbsp;• {_esc(a)}", st["muted"]))
            flow.append(Spacer(1, 4))

    # Recommendations
    if report.recommendations:
        flow.append(Paragraph("Development recommendations", st["h2"]))
        for rec in report.recommendations:
            flow.append(Paragraph(f"<b>{_esc(rec['area'])}</b> — current {rec['score']}/100",
                                  st["small"]))
            for a in rec.get("advice", []):
                flow.append(Paragraph(f"&nbsp;&nbsp;• {_esc(a)}", st["muted"]))

    # Oversight
    if reviews:
        flow.append(Paragraph("Evaluator oversight", st["h2"]))
        for r in reviews:
            label = r.decision_label or r.reviewer.role_label
            flow.append(Paragraph(f"<b>{_esc(r.reviewer.full_name)}</b> "
                                  f"({_esc(label)}) · {r.created_at.strftime('%d %b %Y')}",
                                  st["muted"]))
            flow.append(Paragraph(_esc(r.comment), st["body"]))
            flow.append(Spacer(1, 3))

    flow.append(Spacer(1, 10))
    flow.append(HRFlowable(width="100%", color=colors.HexColor("#e5e7eb")))
    flow.append(Paragraph(
        "Questions, scores and areas to improve are produced by MERTI's AI assessor (with a "
        "transparent rule-based fallback); assessor calibration above reflects human "
        "professional judgement.",
        st["muted"]))

    doc.build(flow)
    buf.seek(0)
    return buf.read()
