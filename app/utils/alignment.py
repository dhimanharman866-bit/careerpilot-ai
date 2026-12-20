import re

from app.ai.job_parser import YEARS, resume_sections
from app.ai.semantic import MODEL, REVISION, similarities
from app.utils.job_match import CATALOG, pattern

WEIGHTS = {"required": 40, "preferred": 10, "experience": 20,
           "responsibilities": 20, "education": 10}
THRESHOLD = 0.41
NEGATION = re.compile(r"\b(?:no|never|without|not|lack of|unfamiliar with)\b", re.I)
RELATED = [
    ("PostgreSQL", "MySQL", "SQLite", "Oracle"),
    ("React", "Angular", "Vue", "Svelte"),
    ("AWS", "Google Cloud", "Azure"),
    ("Django", "FastAPI", "Flask"),
    ("PyTorch", "TensorFlow"),
]


def canonical(term):
    return next((name for name, rx in CATALOG.items() if rx.fullmatch(term)), term.casefold())


def degree_terms(text):
    families = {
        "bachelor": r"\b(?:bachelor(?:'s|s)?|b\.?tech|b\.?sc)\b",
        "master": r"\b(?:master(?:'s|s)?|m\.?tech|m\.?sc)\b",
        "doctorate": r"\b(?:doctorate|ph\.?d)\b",
    }
    return {name for name, rx in families.items() if re.search(rx, text, re.I)}


def evaluate(job, text):
    groups = resume_sections(text)
    passages = [(kind, line) for kind, lines in groups.items() for line in lines
                if not NEGATION.search(line)]
    work = [(k, line) for k, line in passages if k in ("projects", "experience", "other")]
    # Prefer explicit work evidence when bounding transformer input.
    work = sorted(work, key=lambda pair: pair[0] == "other")
    passages_for_model = work[:160]
    tasks = list(dict.fromkeys(job.responsibilities))
    unresolved = []
    for task in tasks:
        rx = pattern([task])
        if not any(rx.search(line) for _, line in work):
            unresolved.append(task)
    matrix = similarities(unresolved, [line for _, line in passages_for_model]) if unresolved and work else None
    rows = []
    seen = set()
    for category in WEIGHTS:
        for term in (tasks if category == "responsibilities" else getattr(job, category)):
            skill = category in ("required", "preferred")
            key = canonical(term) if skill else (category, term.casefold())
            if key in seen:
                continue
            seen.add(key)
            regex = CATALOG.get(key) or pattern([term])
            sources = work if category == "responsibilities" else passages
            hit = next((pair for pair in sources if regex.search(pair[1])), None)
            status, credit, similarity = "missing", 0, None
            if hit:
                status, credit = "explicit", 1
            elif skill:
                peers = [name for family in RELATED if key in family for name in family if name != key]
                hit = next((pair for pair in sources if any(CATALOG[name].search(pair[1]) for name in peers)), None)
                if hit:
                    status, credit = "related", 0.25
            elif category == "experience" and YEARS.search(term):
                needed = int(YEARS.search(term).group(1))
                candidates = [(int(m.group(1)), pair) for pair in work
                              if (m := YEARS.search(pair[1]))]
                named = [rx for rx in CATALOG.values() if rx.search(term)]
                candidates = [(years, pair) for years, pair in candidates
                              if all(rx.search(pair[1]) for rx in named)]
                if candidates:
                    years, hit = max(candidates)
                    credit = min(1, years / max(1, needed))
                    status = "duration" if credit == 1 else "partial"
                else:
                    status = "unknown"
            elif category == "responsibilities" and matrix is not None:
                scores = matrix[unresolved.index(term)]
                index = int(scores.argmax())
                similarity = round(float(scores[index]), 3)
                if similarity >= THRESHOLD:
                    hit = work[index]
                    status, credit = "semantic", 0.75
            elif category == "education" and degree_terms(term):
                hit = next((pair for pair in passages if degree_terms(term) & degree_terms(pair[1])), None)
                status, credit = ("degree", 0.5) if hit else ("unknown", 0)
            elif category in ("experience", "education"):
                status = "unknown"
            rows.append(dict(category=category, requirement=term, status=status,
                             credit=round(credit, 3), similarity=similarity,
                             section=hit[0] if hit else None, evidence=hit[1] if hit else None))

    components = {}
    for category, weight in WEIGHTS.items():
        values = [r["credit"] for r in rows if r["category"] == category]
        if values:
            components[category] = dict(weight=weight, score=round(100 * sum(values) / len(values), 1))
    total = sum(c["weight"] for c in components.values())
    score = sum(c["weight"] * c["score"] for c in components.values())
    return dict(score=round(score / total, 1) if total else None, components=components,
                evidence=rows, model=MODEL if matrix is not None else None,
                revision=REVISION if matrix is not None else None,
                truncated=len(work) > len(passages_for_model),
                fallback=bool(unresolved and work and matrix is None), version="alignment-2",
                resume_sections={k: len(v) for k, v in groups.items()})
