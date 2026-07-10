from __future__ import annotations

import json
import logging
import os
import re

from pydantic import ValidationError

from .config import (
    BLOCKER_KEYWORDS,
    DEPENDENCY_KEYWORDS,
    NEGATIVE_SENTIMENT_KEYWORDS,
    POSITIVE_SENTIMENT_KEYWORDS,
    RISK_THEME_KEYWORDS,
    URGENCY_HIGH_KEYWORDS,
    URGENCY_MEDIUM_KEYWORDS,
)
from .models import AIExtractedSignals

logger = logging.getLogger("project_health_agent.comment_intelligence")

MAX_COMMENTS_SENT_TO_LLM = 60
MAX_CHARS_PER_COMMENT = 400


def _collect_comments(tasks, extra_comments: list[str]) -> list[str]:
    collected: list[str] = []
    for t in tasks:
        if t.comments:
            collected.append(t.comments)
        if t.status_comment:
            collected.append(t.status_comment)
    collected.extend(extra_comments)
    seen = set()
    unique = []
    for c in collected:
        c = c.strip()
        if c and c not in seen:
            seen.add(c)
            unique.append(c)
    return unique


def _deterministic_fallback(comments: list[str]) -> AIExtractedSignals:
    blockers = []
    dependency_risks = []
    risk_themes_found: set[str] = set()
    negative_hits = 0
    positive_hits = 0
    urgency_high_hits = 0
    urgency_medium_hits = 0

    for c in comments:
        lc = c.lower()
        if any(kw in lc for kw in BLOCKER_KEYWORDS):
            blockers.append(c)
        if any(kw in lc for kw in DEPENDENCY_KEYWORDS):
            dependency_risks.append(c)
        if any(kw in lc for kw in NEGATIVE_SENTIMENT_KEYWORDS):
            negative_hits += 1
        if any(kw in lc for kw in POSITIVE_SENTIMENT_KEYWORDS):
            positive_hits += 1
        if any(kw in lc for kw in URGENCY_HIGH_KEYWORDS):
            urgency_high_hits += 1
        elif any(kw in lc for kw in URGENCY_MEDIUM_KEYWORDS):
            urgency_medium_hits += 1
        for theme, kws in RISK_THEME_KEYWORDS.items():
            if any(kw in lc for kw in kws):
                risk_themes_found.add(theme)

    total = max(len(comments), 1)
    negative_ratio = negative_hits / total
    positive_ratio = positive_hits / total

    if not comments:
        sentiment = "UNKNOWN"
        sentiment_score = 50
    elif negative_ratio > 0.4 and negative_ratio > positive_ratio:
        sentiment = "CONCERNED"
        sentiment_score = min(95, 55 + int(negative_ratio * 100))
    elif positive_ratio >= negative_ratio and positive_ratio > 0:
        sentiment = "POSITIVE"
        sentiment_score = max(5, 40 - int(positive_ratio * 40))
    else:
        sentiment = "NEUTRAL"
        sentiment_score = 40

    if urgency_high_hits > 0:
        urgency = "HIGH"
    elif urgency_medium_hits > 0 or dependency_risks:
        urgency = "MEDIUM"
    else:
        urgency = "LOW"

    return AIExtractedSignals(
        blockers=blockers[:10],
        dependency_risks=dependency_risks[:10],
        stakeholder_sentiment=sentiment,
        sentiment_score=sentiment_score,
        urgency=urgency,
        risk_themes=sorted(risk_themes_found),
        source_comment_count=len(comments),
        method="fallback",
    )


LLM_SYSTEM_PROMPT = """You are a project-comment analyzer. You will receive a list of raw \
project status comments. Extract ONLY what is explicitly supported by the comments. \
Never invent blockers, dependencies, dates, or figures that are not present in the text. \
Respond with STRICT JSON ONLY (no markdown, no prose) matching exactly this schema:

{
  "blockers": [string],
  "dependency_risks": [string],
  "stakeholder_sentiment": "POSITIVE" | "NEUTRAL" | "CONCERNED",
  "sentiment_score": integer 0-100 (higher = more concerning),
  "urgency": "LOW" | "MEDIUM" | "HIGH",
  "risk_themes": [string]
}

Every blocker/dependency you list must quote or closely paraphrase a real comment. \
If there is not enough evidence for a field, return an empty list or "NEUTRAL"/"LOW" as appropriate."""


def _call_llm(comments: list[str]) -> AIExtractedSignals | None:
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        logger.info("No GROQ_API_KEY set - using deterministic fallback for comment intelligence.")
        return None

    try:
        from groq import Groq
    except ImportError:
        logger.warning("groq package not installed - using deterministic fallback.")
        return None

    trimmed = [c[:MAX_CHARS_PER_COMMENT] for c in comments[:MAX_COMMENTS_SENT_TO_LLM]]
    user_payload = json.dumps({"comments": trimmed})

    try:
        client = Groq(api_key=api_key)
        response = client.chat.completions.create(
            model=os.environ.get("GROQ_MODEL", "llama-3.1-8b-instant"),
            messages=[
                {"role": "system", "content": LLM_SYSTEM_PROMPT},
                {"role": "user", "content": user_payload},
            ],
            temperature=0,
            max_tokens=800,
        )
        raw_text = response.choices[0].message.content or ""
        raw_text = re.sub(r"^```json|```$", "", raw_text.strip(), flags=re.MULTILINE).strip()
        data = json.loads(raw_text)
        data["source_comment_count"] = len(comments)
        data["method"] = "llm"
        return AIExtractedSignals(**data)
    except (json.JSONDecodeError, ValidationError) as exc:
        logger.warning("LLM output failed validation (%s) - falling back to deterministic analysis.", exc)
        return None
    except Exception as exc:
        logger.warning("LLM call failed (%s) - falling back to deterministic analysis.", exc)
        return None


def analyze_comments(tasks, extra_comments: list[str]) -> AIExtractedSignals:
    comments = _collect_comments(tasks, extra_comments)

    if not comments:
        logger.info("No comments/status text available - skipping LLM comment intelligence.")
        return AIExtractedSignals(
            blockers=[],
            dependency_risks=[],
            stakeholder_sentiment="UNKNOWN",
            sentiment_score=50,
            urgency="LOW",
            risk_themes=[],
            source_comment_count=0,
            method="fallback",
        )

    result = _call_llm(comments)
    if result is not None:
        return result

    return _deterministic_fallback(comments)
