from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt, Emu


NAVY = RGBColor(0x0F, 0x1B, 0x2D)
SLATE = RGBColor(0x2A, 0x3B, 0x52)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT_GREY = RGBColor(0xE8, 0xEA, 0xED)
MUTED_GREY = RGBColor(0x8A, 0x93, 0xA1)
GREEN = RGBColor(0x2E, 0xA0, 0x5A)
AMBER = RGBColor(0xE0, 0x9F, 0x1F)
RED = RGBColor(0xC0, 0x39, 0x2B)

RAG_COLORS = {"GREEN": GREEN, "AMBER": AMBER, "RED": RED}

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)


def _blank_slide(prs: Presentation, bg_color: RGBColor = WHITE):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg = slide.shapes.add_shape(1, 0, 0, SLIDE_W, SLIDE_H)
    bg.fill.solid()
    bg.fill.fore_color.rgb = bg_color
    bg.line.fill.background()
    bg.shadow.inherit = False
    spTree = slide.shapes._spTree
    spTree.remove(bg._element)
    spTree.insert(2, bg._element)
    return slide


def _textbox(slide, left, top, width, height, text, size=18, color=NAVY, bold=False,
             align=PP_ALIGN.LEFT, font="Calibri", anchor=None, line_spacing=None):
    tb = slide.shapes.add_textbox(left, top, width, height)
    tf = tb.text_frame
    tf.word_wrap = True
    if anchor:
        tf.vertical_anchor = anchor
    lines = text.split("\n")
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = line
        p.alignment = align
        if line_spacing:
            p.line_spacing = line_spacing
        for run in p.runs:
            run.font.size = Pt(size)
            run.font.color.rgb = color
            run.font.bold = bold
            run.font.name = font
    return tb


def _bullets(slide, left, top, width, height, items, size=14, color=NAVY, font="Calibri", space_after=10):
    tb = slide.shapes.add_textbox(left, top, width, height)
    tf = tb.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = f"•  {item}"
        p.space_after = Pt(space_after)
        for run in p.runs:
            run.font.size = Pt(size)
            run.font.color.rgb = color
            run.font.name = font
    return tb


def _card(slide, left, top, width, height, fill=LIGHT_GREY):
    shape = slide.shapes.add_shape(1, left, top, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    shape.line.fill.background()
    shape.shadow.inherit = False
    return shape


def _title_bar(slide, title, subtitle=None, dark=True):
    _textbox(slide, Inches(0.6), Inches(0.35), Inches(12.0), Inches(0.7),
             title, size=30, color=WHITE if dark else NAVY, bold=True)
    if subtitle:
        _textbox(slide, Inches(0.6), Inches(0.95), Inches(12.0), Inches(0.4),
                  subtitle, size=14, color=MUTED_GREY if dark else SLATE)


def build_presentation(weekly_reports: list[dict], portfolio_synthesis: dict, output_path: str | Path) -> str:
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H

    _slide_1_title(prs, weekly_reports, portfolio_synthesis)
    _slide_2_rag_distribution(prs, weekly_reports, portfolio_synthesis)
    _slide_3_risk_trends(prs, portfolio_synthesis)
    _slide_4_emerging_risks(prs, portfolio_synthesis)
    _slide_5_attention_required(prs, weekly_reports, portfolio_synthesis)
    _slide_6_recommendations(prs, portfolio_synthesis)

    output_path = str(output_path)
    prs.save(output_path)
    return output_path


def _slide_1_title(prs, reports, synth):
    slide = _blank_slide(prs, NAVY)
    _textbox(slide, Inches(0.8), Inches(2.3), Inches(11.5), Inches(1.2),
              "Executive Portfolio Health Report", size=40, color=WHITE, bold=True)
    _textbox(slide, Inches(0.8), Inches(3.35), Inches(11.5), Inches(0.6),
              "Project Health Reporting Agent  |  Monthly Synthesis", size=18, color=MUTED_GREY)

    n = synth.get("project_count", len(reports))
    dist = synth.get("rag_distribution", {})
    summary_line = f"{n} project(s) analyzed  •  {dist.get('RED',0)} Red  •  {dist.get('AMBER',0)} Amber  •  {dist.get('GREEN',0)} Green"
    _textbox(slide, Inches(0.8), Inches(4.15), Inches(11.5), Inches(0.5),
              summary_line, size=16, color=WHITE, bold=True)

    y = Inches(4.9)
    x = Inches(0.8)
    for label, color in [("Red = immediate attention", RED), ("Amber = monitor closely", AMBER), ("Green = on track", GREEN)]:
        dot = slide.shapes.add_shape(9, x, y, Inches(0.22), Inches(0.22))
        dot.fill.solid()
        dot.fill.fore_color.rgb = color
        dot.line.fill.background()
        dot.shadow.inherit = False
        _textbox(slide, x + Inches(0.35), y - Inches(0.06), Inches(3.6), Inches(0.4), label, size=12, color=LIGHT_GREY)
        x += Inches(4.1)


def _slide_2_rag_distribution(prs, reports, synth):
    slide = _blank_slide(prs, WHITE)
    _title_bar(slide, "Portfolio RAG Distribution", "Deterministic weighted-risk classification per project", dark=False)

    dist = synth.get("rag_distribution", {"GREEN": 0, "AMBER": 0, "RED": 0})
    n = max(synth.get("project_count", 1), 1)

    bar_left = Inches(0.8)
    bar_top = Inches(1.9)
    bar_width = Inches(11.7)
    bar_height = Inches(0.9)
    x = bar_left
    for status in ["RED", "AMBER", "GREEN"]:
        count = dist.get(status, 0)
        if count == 0:
            continue
        seg_w = Emu(int(bar_width * (count / n)))
        seg = slide.shapes.add_shape(1, x, bar_top, seg_w, bar_height)
        seg.fill.solid()
        seg.fill.fore_color.rgb = RAG_COLORS[status]
        seg.line.color.rgb = WHITE
        seg.line.width = Pt(2)
        seg.shadow.inherit = False
        tf = seg.text_frame
        tf.word_wrap = False
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]
        p.text = f"{status}: {count}"
        p.alignment = PP_ALIGN.CENTER
        for run in p.runs:
            run.font.size = Pt(16)
            run.font.bold = True
            run.font.color.rgb = WHITE
        x += seg_w

    card_top = Inches(3.2)
    card_w = Inches(3.7)
    card_h = Inches(3.4)
    gap = Inches(0.25)
    x = Inches(0.8)
    for r in reports[:3]:
        rag = r.get("rag_status", "AMBER")
        _card(slide, x, card_top, card_w, card_h, fill=LIGHT_GREY)
        dot = slide.shapes.add_shape(9, x + Inches(0.25), card_top + Inches(0.25), Inches(0.28), Inches(0.28))
        dot.fill.solid()
        dot.fill.fore_color.rgb = RAG_COLORS.get(rag, SLATE)
        dot.line.fill.background()
        dot.shadow.inherit = False
        _textbox(slide, x + Inches(0.65), card_top + Inches(0.18), card_w - Inches(0.9), Inches(0.5),
                  r.get("project_name", "Project")[:34], size=15, color=NAVY, bold=True)
        completion = r.get("project_completion")
        completion_txt = f"{completion*100:.0f}% complete" if completion is not None else "completion n/a"
        _textbox(slide, x + Inches(0.25), card_top + Inches(0.75), card_w - Inches(0.5), Inches(0.4),
                  f"{rag}  •  Risk {r.get('risk_score', 0):.0f}/100  •  {completion_txt}", size=12, color=SLATE)
        _textbox(slide, x + Inches(0.25), card_top + Inches(1.25), card_w - Inches(0.5), Inches(0.4),
                  f"Confidence: {r.get('confidence_score', 0):.0f}/100", size=12, color=MUTED_GREY)
        drivers = r.get("primary_risk_drivers", [])
        driver_txt = drivers[0].split(":")[0] if drivers else "No material risk drivers"
        _bullets(slide, x + Inches(0.25), card_top + Inches(1.75), card_w - Inches(0.5), Inches(1.5),
                 [driver_txt], size=11, color=NAVY)
        x += card_w + gap


def _slide_3_risk_trends(prs, synth):
    slide = _blank_slide(prs, WHITE)
    _title_bar(slide, "Cross-Project Risk Trends", "Evidence-supported patterns across the analyzed portfolio", dark=False)
    trends = synth.get("trends", [])
    if not trends:
        trends = ["No material cross-project risk trends identified this cycle."]
    _card(slide, Inches(0.8), Inches(1.9), Inches(11.7), Inches(4.7), fill=LIGHT_GREY)
    _bullets(slide, Inches(1.15), Inches(2.2), Inches(11.0), Inches(4.2), trends, size=16, color=NAVY, space_after=16)


def _slide_4_emerging_risks(prs, synth):
    slide = _blank_slide(prs, WHITE)
    _title_bar(slide, "Emerging Risks", "High-urgency signals surfaced from AI comment analysis", dark=False)
    risks = synth.get("emerging_risks", [])
    if not risks:
        risks = ["No high-urgency emerging risks flagged this cycle."]
    _card(slide, Inches(0.8), Inches(1.9), Inches(11.7), Inches(4.7), fill=RGBColor(0xFC, 0xEF, 0xE6))
    _bullets(slide, Inches(1.15), Inches(2.2), Inches(11.0), Inches(4.2), risks, size=16, color=NAVY, space_after=16)


def _slide_5_attention_required(prs, reports, synth):
    slide = _blank_slide(prs, WHITE)
    _title_bar(slide, "Executive Attention Required", "Projects needing leadership visibility or intervention", dark=False)
    attention = synth.get("attention_required", [])
    if not attention:
        attention = ["No projects currently require immediate executive escalation."]
    _card(slide, Inches(0.8), Inches(1.9), Inches(11.7), Inches(4.7), fill=RGBColor(0xFB, 0xE4, 0xE1))
    _bullets(slide, Inches(1.15), Inches(2.2), Inches(11.0), Inches(4.2), attention, size=16, color=NAVY, space_after=16)


def _slide_6_recommendations(prs, synth):
    slide = _blank_slide(prs, NAVY)
    _title_bar(slide, "Executive Recommendations & 30-Day Priorities", dark=True)
    recs = synth.get("recommendations", [])
    if not recs:
        recs = ["Maintain current governance cadence."]
    tb = slide.shapes.add_textbox(Inches(0.8), Inches(2.0), Inches(11.5), Inches(4.8))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, item in enumerate(recs):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = f"{i+1}.  {item}"
        p.space_after = Pt(18)
        for run in p.runs:
            run.font.size = Pt(18)
            run.font.color.rgb = WHITE
            run.font.name = "Calibri"
