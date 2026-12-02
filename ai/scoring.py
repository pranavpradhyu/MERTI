"""AI-assisted evaluation and drafting.

A self-contained heuristic engine (no external API required) that:
 - evaluates spoken/typed interview answers against consulting criteria, and
 - drafts / polishes emails.

The scoring is transparent and explainable (PR-05): it rewards structured,
specific, outcome-oriented answers that use relevant consulting language.
If an LLM API key is configured the same interface can be swapped in.
"""
import re

STRUCTURE_WORDS = ["situation", "task", "action", "result", "because", "so that",
                   "first", "then", "finally", "approach", "led", "decided",
                   "analysed", "analyzed", "identified", "recommended"]
OUTCOME_WORDS = ["result", "impact", "increased", "reduced", "saved", "grew",
                 "improved", "delivered", "achieved", "outcome", "revenue",
                 "cost", "percent", "%"]

COMPETENCY_TERMS = {
    "problem_solving": ["structure", "hypothesis", "root cause", "framework", "mece", "break down"],
    "business_acumen": ["revenue", "cost", "margin", "market", "strategy", "value", "commercial"],
    "data_analysis": ["data", "analysis", "estimate", "metric", "number", "model", "trend"],
    "communication": ["stakeholder", "audience", "message", "explain", "influence", "clear"],
    "professional_values": ["ethic", "integrity", "transparent", "confidential", "honest", "client"],
    "leadership": ["team", "led", "delegate", "feedback", "mentor", "ownership", "collaborat"],
}


def evaluate_interview_answer(prompt, transcript, competency):
    """Return (score 0-100, feedback str). Transparent heuristic scoring."""
    text = (transcript or "").strip()
    words = re.findall(r"[a-zA-Z%]+", text.lower())
    wc = len(words)

    if wc < 8:
        return 20.0, ("The answer was very brief. Aim for a structured response "
                      "with a concrete example and the outcome you drove.")

    low = text.lower()

    # 1) Depth (word count, capped) — up to 30
    depth = min(30, (wc / 120) * 30)

    # 2) Structure markers — up to 25
    struct_hits = sum(1 for w in STRUCTURE_WORDS if w in low)
    structure = min(25, struct_hits * 6)

    # 3) Specificity / outcomes (numbers, outcome words) — up to 25
    num_hits = len(re.findall(r"\d", text))
    outcome_hits = sum(1 for w in OUTCOME_WORDS if w in low)
    specificity = min(25, outcome_hits * 5 + min(10, num_hits * 2))

    # 4) Competency relevance — up to 20
    terms = COMPETENCY_TERMS.get(competency, [])
    term_hits = sum(1 for t in terms if t in low)
    relevance = min(20, term_hits * 6)

    score = round(depth + structure + specificity + relevance)
    score = max(0, min(100, score))

    # Feedback synthesis
    notes = []
    if struct_hits >= 2:
        notes.append("good use of a structured (situation → action → result) narrative")
    else:
        notes.append("structure the answer with context, your actions, then the result")
    if outcome_hits + (num_hits > 0) >= 2:
        notes.append("strong, outcome-oriented detail")
    else:
        notes.append("quantify the impact where you can")
    if term_hits >= 1:
        notes.append("relevant consulting language")
    else:
        notes.append("tie it more explicitly to the competency being assessed")

    feedback = "Strengths and growth: " + "; ".join(notes) + "."
    return float(score), feedback


# ---------------------------------------------------------------------------
# Written-answer evaluation (adaptive written phase)
# ---------------------------------------------------------------------------
# Short, generic phrases we never want to surface as a "theme" to follow up on.
_STOPWORDS = set("the a an and or but if then so that this these those with without "
                 "for from into to of in on at by as is are was were be been being "
                 "i we you they it he she my our your their would could should how "
                 "what when where which who why about there here not no yes do did done "
                 "have has had will can may might more most less than them".split())


def _points_covered(answer_low, points):
    """Which model points are evidenced in the answer (token overlap)."""
    covered, missing = [], []
    for p in points:
        toks = [t for t in re.findall(r"[a-z]+", p.lower()) if t not in _STOPWORDS]
        hit = any(t in answer_low for t in toks) if toks else False
        (covered if hit else missing).append(p)
    return covered, missing


def evaluate_written_answer(prompt, answer, competency, points=None):
    """Return a dict with score (0-100), feedback, covered/missing points and
    a detected theme for follow-up. Transparent, rule-based, explainable."""
    points = points or []
    text = (answer or "").strip()
    words = re.findall(r"[a-zA-Z%]+", text.lower())
    wc = len(words)
    low = text.lower()
    covered, missing = _points_covered(low, points)

    sentences = len([s for s in re.split(r"[.!?]+", text) if s.strip()])

    if wc < 8:
        return {"score": 15.0, "wc": wc, "sentences": sentences, "covered": [],
                "missing": points, "theme": None,
                "breakdown": [{"label": "Length", "score": wc, "max": 8,
                               "note": "Too short to assess — fewer than 8 words."}],
                "feedback": ("Your answer was very short. Aim for a few sentences: set up the "
                             "situation, say what you would do and why, and name the outcome you'd expect.")}

    has_points = bool(points)
    # Weights shift depending on whether the prompt has model points.
    if has_points:
        w_depth, w_struct, w_spec, w_rel, w_cov = 22, 18, 18, 12, 30
    else:  # follow-up prompts have no model points
        w_depth, w_struct, w_spec, w_rel, w_cov = 30, 25, 25, 20, 0

    depth = min(w_depth, (wc / 110) * w_depth)
    struct_hits = sum(1 for w in STRUCTURE_WORDS if w in low)
    structure = min(w_struct, struct_hits * (w_struct / 4))
    num_hits = len(re.findall(r"\d", text))
    outcome_hits = sum(1 for w in OUTCOME_WORDS if w in low)
    specificity = min(w_spec, outcome_hits * (w_spec / 5) + min(w_spec * 0.4, num_hits * 2))
    terms = COMPETENCY_TERMS.get(competency, [])
    term_hits = sum(1 for t in terms if t in low)
    relevance = min(w_rel, term_hits * (w_rel / 3))
    coverage = (len(covered) / len(points) * w_cov) if has_points else 0

    score = round(depth + structure + specificity + relevance + coverage)
    score = max(0, min(100, score))

    # Detect a theme to build the next question on: prefer a covered model
    # point, else the most salient non-stopword the candidate used.
    theme = _detect_theme(low, covered, terms)

    notes = []
    notes.append("clear structure" if struct_hits >= 2
                 else "structure it as context → your actions → the result")
    notes.append("good concrete, outcome-oriented detail" if (outcome_hits + (num_hits > 0)) >= 2
                 else "add a specific example and quantify the impact")
    if has_points:
        if covered:
            notes.append("covered key points: " + ", ".join(covered[:3]))
        if missing:
            notes.append("didn't address: " + ", ".join(missing[:3]))
    else:
        notes.append("relevant consulting language" if term_hits >= 1
                     else "tie it more explicitly to the competency")
    feedback = "Strengths and growth: " + "; ".join(notes) + "."

    # Per-dimension analysis of THIS answer, so the evaluation is visibly
    # grounded in what the candidate actually wrote.
    breakdown = [
        {"label": "Depth & development", "score": round(depth), "max": round(w_depth),
         "note": "%d words across %d sentence(s)." % (wc, sentences)},
        {"label": "Structure & reasoning", "score": round(structure), "max": round(w_struct),
         "note": ("Uses %d structuring cue(s) (e.g. situation → action → result)." % struct_hits)},
        {"label": "Specificity & outcomes", "score": round(specificity), "max": round(w_spec),
         "note": ("%d outcome word(s), %d figure(s)." % (outcome_hits, num_hits))},
        {"label": "Competency relevance", "score": round(relevance), "max": round(w_rel),
         "note": ("%d relevant term(s) for %s." % (term_hits, competency.replace('_', ' ')))},
    ]
    if has_points:
        breakdown.append({"label": "Key-point coverage", "score": round(coverage),
                          "max": round(w_cov),
                          "note": "%d of %d key points addressed." % (len(covered), len(points))})
    return {"score": float(score), "wc": wc, "sentences": sentences, "covered": covered,
            "missing": missing, "theme": theme, "breakdown": breakdown, "feedback": feedback}


def _detect_theme(answer_low, covered, terms):
    """Pick a short phrase from the answer to anchor the next question."""
    for p in covered:                       # a model point they actually raised
        return p
    for t in terms:                         # a competency term they used
        if t in answer_low:
            return t
    # Fall back to the most frequent meaningful word in their answer.
    freq = {}
    for w in re.findall(r"[a-z]{4,}", answer_low):
        if w not in _STOPWORDS:
            freq[w] = freq.get(w, 0) + 1
    if freq:
        return max(freq, key=freq.get)
    return None
