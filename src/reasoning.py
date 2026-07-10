from __future__ import annotations

import logging
import os

from .models import AIExtractedSignals, ProjectMetrics, SignalScore

logger = logging.getLogger("project_health_agent.reasoning")


def _template_summary(
    project_name: str,
    rag_status: str,
    risk_score: float,
    confidence: float,
    metrics: ProjectMetrics,
    top_drivers: list[str],
    ai_signals: AIExtractedSignals,
) -> str:
    completion_txt = f"{metrics.pct_complete*100:.0f}% complete" if metrics.pct_complete is not None else "completion unavailable"
    parts = [
        f"{project_name} is currently {rag_status} with a risk score of {risk_score:.0f}/100 "
        f"(confidence {confidence:.0f}/100), {completion_txt}."
    ]
    if top_drivers:
        parts.append("Primary drivers: " + "; ".join(d.split(":")[0] for d in top_drivers) + ".")
    if ai_signals.blockers:
        parts.append(f"{len(ai_signals.blockers)} open blocker(s) reported in status comments.")
    if ai_signals.urgency == "HIGH":
        parts.append("Stakeholder comments indicate high urgency requiring near-term attention.")
    return " ".join(parts)


def _template_recommendations(
    rag_status: str,
    signal_scores: dict[str, SignalScore],
    ai_signals: AIExtractedSignals,
) -> list[str]:
    recs: list[str] = []
    ranked = sorted(
        [(k, v) for k, v in signal_scores.items() if v.available],
        key=lambda kv: kv[1].score * kv[1].weight,
        reverse=True,
    )
    for name, sig in ranked[:3]:
        if sig.score < 15:
            continue
        label = name.replace("_", " ")
        recs.append(f"Address {label} - {sig.evidence}")

    if ai_signals.blockers:
        recs.append(
            "Escalate and unblock the following reported item(s): "
            + "; ".join(b[:120] for b in ai_signals.blockers[:3])
        )
    if ai_signals.dependency_risks:
        recs.append(
            "Review cross-team dependencies flagged in comments: "
            + "; ".join(d[:120] for d in ai_signals.dependency_risks[:2])
        )
    if rag_status == "RED" and not recs:
        recs.append("Conduct an immediate schedule and scope review with the project sponsor.")
    if not recs:
        recs.append("Continue current cadence of monitoring; no material risk drivers identified this period.")
    return recs[:5]


def _call_llm_for_reasoning(prompt: str) -> str | None:
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        return None
    try:
        from groq import Groq
        client = Groq(api_key=api_key)
        response = client.chat.completions.create(
            model=os.environ.get("GROQ_MODEL", "llama-3.1-8b-instant"),
            messages=[
                {"role": "system", "content": (
                    "You are an executive project-portfolio analyst. You will be given an "
                    "already-calculated RAG status, risk score, and supporting evidence. "
                    "Write only in plain, concise executive English. NEVER change or contradict "
                    "the given RAG status or risk score - only explain and recommend based on the evidence provided. "
                    "Do not invent facts not present in the evidence."
                )},
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=400,
        )
        return (response.choices[0].message.content or "").strip()
    except Exception as exc:
        logger.warning("LLM reasoning call failed (%s); falling back to templates.", exc)
        return None


def generate_executive_summary(
    project_name: str,
    rag_status: str,
    risk_score: float,
    confidence: float,
    metrics: ProjectMetrics,
    top_drivers: list[str],
    ai_signals: AIExtractedSignals,
) -> str:
    template = _template_summary(project_name, rag_status, risk_score, confidence, metrics, top_drivers, ai_signals)

    prompt = (
        f"Project: {project_name}\nRAG status (fixed, do not change): {rag_status}\n"
        f"Risk score (fixed): {risk_score}/100\nConfidence: {confidence}/100\n"
        f"Completion: {metrics.pct_complete}\nTop risk drivers: {top_drivers}\n"
        f"Blockers from comments: {ai_signals.blockers}\nDependency risks: {ai_signals.dependency_risks}\n"
        f"Sentiment: {ai_signals.stakeholder_sentiment}, Urgency: {ai_signals.urgency}\n\n"
        "Write a 2-3 sentence executive summary of project health using only this evidence."
    )
    llm_result = _call_llm_for_reasoning(prompt)
    return llm_result if llm_result else template


def generate_recommendations(
    rag_status: str,
    signal_scores: dict[str, SignalScore],
    ai_signals: AIExtractedSignals,
) -> list[str]:
    return _template_recommendations(rag_status, signal_scores, ai_signals)
