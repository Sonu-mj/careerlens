"""In-memory PDF analysis report generator using ReportLab (zero filesystem writes)."""

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.schemas.career import RoadmapTaskOut
from app.schemas.extraction import SavedAnalysisDetailOut
from app.schemas.matching import JobMatchResultOut
from app.schemas.scoring import ATSCompatibilityReportOut, ResumeScoreReportOut


def _safe(text: str | None) -> str:
    return escape(text or "")


def generate_analysis_pdf_bytes(
    *,
    detail: SavedAnalysisDetailOut,
    score_report: ResumeScoreReportOut | None,
    ats_report: ATSCompatibilityReportOut | None,
    matches: list[JobMatchResultOut],
    roadmap_tasks: list[RoadmapTaskOut],
) -> bytes:
    """Render a structured CareerLens AI analysis report into in-memory PDF bytes."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=48,
        rightMargin=48,
        topMargin=48,
        bottomMargin=48,
        title="CareerLens AI Analysis Report",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "CLTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#1e293b"),
        spaceAfter=6,
    )
    h2_style = ParagraphStyle(
        "CLH2",
        parent=styles["Heading2"],
        fontSize=13,
        textColor=colors.HexColor("#312e81"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "CLBody",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#334155"),
    )
    muted_style = ParagraphStyle(
        "CLMuted",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#64748b"),
    )

    story: list = []
    profile = detail.extracted_profile

    # Header
    story.append(Paragraph("CareerLens AI — Resume &amp; Career Analysis Report", title_style))
    story.append(
        Paragraph(
            f"Source: {_safe(detail.source_filename)} | Created: {_safe(detail.created_at.strftime('%Y-%m-%d %H:%M UTC'))}",
            muted_style,
        )
    )
    story.append(Spacer(1, 10))

    # 1. Candidate Summary
    story.append(Paragraph("1. Candidate Summary", h2_style))
    story.append(
        Paragraph(
            f"<b>Name:</b> {_safe(profile.candidate_name or 'Not specified')} &nbsp;|&nbsp; "
            f"<b>Graduation Year:</b> {profile.graduation_year or 'N/A'}",
            body_style,
        )
    )
    if profile.professional_summary:
        story.append(Spacer(1, 4))
        story.append(Paragraph(_safe(profile.professional_summary), body_style))

    skills_list = ", ".join(s.canonical_name for s in profile.skills[:20]) or "None listed"
    story.append(Spacer(1, 4))
    story.append(Paragraph(f"<b>Extracted Skills ({len(profile.skills)}):</b> {_safe(skills_list)}", body_style))

    # 2. Resume Quality Score & Breakdown
    story.append(Paragraph("2. Resume Quality Score &amp; Breakdown", h2_style))
    if score_report is None:
        story.append(Paragraph("Resume quality score has not been computed yet.", body_style))
    else:
        story.append(
            Paragraph(
                f"<b>Total Score:</b> {score_report.total_score} / 100 "
                f"(Rubric: {_safe(score_report.rubric_used)}, Spec: {_safe(score_report.scoring_version)})",
                body_style,
            )
        )
        story.append(Spacer(1, 6))
        table_data = [["Category", "Rule ID", "Awarded", "Max"]]
        for cat in score_report.categories:
            table_data.append(
                [cat.label, cat.rule_id, f"{cat.awarded_points}", f"{cat.max_points}"]
            )
        tbl = Table(table_data, colWidths=[220, 120, 75, 75])
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e0e7ff")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#1e1b4b")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ]
            )
        )
        story.append(tbl)

        if score_report.improvement_checklist:
            story.append(Spacer(1, 6))
            story.append(Paragraph("<b>Recommendations:</b>", body_style))
            for rec in score_report.improvement_checklist:
                story.append(Paragraph(f"• {_safe(rec)}", body_style))

    # 3. ATS Findings
    story.append(Paragraph("3. ATS Compatibility Findings", h2_style))
    if ats_report is None:
        story.append(Paragraph("ATS compatibility check has not been computed yet.", body_style))
    else:
        story.append(
            Paragraph(
                f"<b>ATS Score:</b> {ats_report.ats_score} / 100 "
                f"(Status: {_safe(ats_report.overall_status)})",
                body_style,
            )
        )
        story.append(Paragraph(f"<i>{_safe(ats_report.limitation_notice)}</i>", muted_style))
        story.append(Spacer(1, 4))
        for issue in ats_report.issues:
            status_tag = "PASS" if issue.passed else issue.severity.upper()
            story.append(
                Paragraph(f"• [{status_tag}] <b>{_safe(issue.title)}:</b> {_safe(issue.message)}", body_style)
            )

    # 4. Job Match Results & Skill Gaps
    story.append(Paragraph("4. Job Match Results &amp; Skill Gaps", h2_style))
    if not matches:
        story.append(Paragraph("No job matches have been evaluated for this resume yet.", body_style))
    else:
        for m in matches[:5]:
            story.append(
                Paragraph(
                    f"<b>{_safe(m.target_title)}</b> — {m.match_score}% Match "
                    f"({ 'Sample Template' if m.target_source == 'sample_template' else 'Custom JD' })",
                    body_style,
                )
            )
            if m.missing_required_skills:
                story.append(
                    Paragraph(
                        f"Required skills not demonstrated: {_safe(', '.join(m.missing_required_skills))}",
                        body_style,
                    )
                )
            if m.recommended_next_actions:
                story.append(
                    Paragraph(f"Next action: {_safe(m.recommended_next_actions[0])}", muted_style)
                )
            story.append(Spacer(1, 4))

    # 5. Career Roadmap Highlights
    story.append(Paragraph("5. Career Roadmap Highlights", h2_style))
    if not roadmap_tasks:
        story.append(Paragraph("No learning roadmap tasks generated yet.", body_style))
    else:
        for task in roadmap_tasks[:8]:
            done = "[Completed]" if task.is_completed else "[Pending]"
            story.append(
                Paragraph(
                    f"• {done} <b>{_safe(task.phase_label)} — {_safe(task.skill_to_develop)}:</b> "
                    f"{_safe(task.learning_objective)} (~{task.estimated_hours} hrs)",
                    body_style,
                )
            )

    doc.build(story)
    return buffer.getvalue()
