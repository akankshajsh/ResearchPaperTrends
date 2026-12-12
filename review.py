"""Local, extractive literature analysis. Each tag records a mention only."""
import re
from collections import Counter
import pandas as pd

METHODS = {
    "Reinforcement learning": r"reinforcement learning|rlhf|grpo|policy optimization",
    "Fine-tuning": r"fine[ -]?tun(?:e|ed|ing)|lora|peft",
    "Retrieval-augmented generation": r"retrieval[ -]augmented generation|rag",
    "Knowledge distillation": r"(?:knowledge|model|policy|self)[ -]distillation",
    "Contrastive learning": r"contrastive (?:learning|training|loss)",
    "Diffusion models": r"diffusion (?:models?|polic(?:y|ies)|processes?)",
    "Graph neural networks": r"graph neural networks?|gnns?",
    "Federated learning": r"federated learning",
    "In-context learning": r"in[ -]context learning|few[ -]shot prompting",
    "Self-supervised learning": r"self[ -]supervised (?:learning|training|pretraining)",
}
LENSES = {
    "Robustness": r"robustness|adversarial (?:attacks?|examples?)",
    "Generalization": r"generali[zs]ation|out[ -]of[ -]distribution|domain shift",
    "Efficiency": r"latency|throughput|computational cost|memory usage|energy consumption",
    "Fairness": r"fairness|demographic parity|equalized odds|gender bias",
    "Privacy": r"privacy|membership inference|data leakage",
    "Reproducibility": r"reproducib\w*|replicability|random seeds?",
    "Interpretability": r"interpretability|explainability|feature attribution",
}


def tag(texts, vocabulary):
    rules = [(name, re.compile(r"\b(?:" + pattern + r")\b")) for name, pattern in vocabulary.items()]
    return texts.map(lambda text: tuple(name for name, pattern in rules if pattern.search(text)))


def coverage(rows):
    methods = Counter(m for tags in rows.methods for m in tags)
    lenses = Counter(l for tags in rows.lenses for l in tags)
    pairs = Counter((m, l) for ms, ls in zip(rows.methods, rows.lenses) for m in ms for l in ls)
    matrix, gaps = [], []
    for m, n in methods.most_common():
        matrix.append({"Method": m, "Papers": n, **{l: pairs[m, l] for l in LENSES}})
        for l, count in lenses.items():
            expected = n * count / len(rows)
            observed = pairs[m, l]
            if expected >= 5 and observed <= expected / 2:
                gaps.append({"Method": m, "Dimension": l, "Observed": observed,
                             "Expected": round(expected, 1)})
    return pd.DataFrame(matrix), sorted(gaps, key=lambda g: g["Observed"]-g["Expected"])


def excerpts(abstract):
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z])", " ".join(abstract.split()))
    used = set()
    result = {}
    for name, rule in [
        ("Approach", r"we (?:propose|present|introduce|develop|design|investigate|study)|our (?:method|approach)|this (?:paper|work)"),
        ("Evidence", r"results? (?:show|demonstrate|indicate)|outperform|achieve|experiments? (?:on|show)|we (?:find|observe|show)|\d+\s*%"),
        ("Caveat", r"our (?:method|approach|model) (?:fails|struggles)|limitation of (?:our|this)|we (?:did not|do not|cannot)|future work"),
    ]:
        for sentence in sentences:
            if sentence not in used and re.search(rule, sentence, re.I):
                result[name] = sentence
                used.add(sentence)
                break
    return result or {"Context": sentences[0]}


def suggest(rows, limit):
    # Cycle through methods, taking the most recent unused paper in each.
    groups = {}
    for i, tags in rows.methods.items():
        for m in tags or ("Other",):
            groups.setdefault(m, []).append(i)
    chosen = []
    queues = [iter(ids) for ids in sorted(groups.values(), key=len, reverse=True)]
    while queues and len(chosen) < limit:
        for queue in queues.copy():
            i = next((idx for idx in queue if idx not in chosen), None)
            if i is None:
                queues.remove(queue)
            else:
                chosen.append(i)
            if len(chosen) == limit:
                break
    return chosen


def escape(value):
    return re.sub(r'([\\`*_{}\[\]<>#!|$~])', r'\\\1', ' '.join(str(value).split()))


def report(rows, scope):
    """Use only the included papers for counts, excerpts and references."""
    matrix, gaps = coverage(rows)
    refs = list(enumerate(rows.itertuples(), 1))

    def cite(i):
        url = refs[i-1][1].url
        return f"[[{i}]](<{url}>)" if url and not re.search(r'[<>\\]', url) else f"[{i}]"

    def citations(ids):
        return " ".join(cite(i) for i in ids)

    lines = ["# Literature review", "## Scope and selection", escape(scope),
             f"This extractive draft covers {len(rows)} selected papers. Counts refer to title or abstract mentions. "
             "A mention can describe a baseline or prior work. Quoted passages reflect author claims.",
             "## Cross-study findings"]
    if matrix.empty:
        lines.append("No configured method terms appeared in the selected records.")
    for m, n in matrix.iloc[:, :2].itertuples(index=False, name=None):
        group = [(i, r) for i, r in refs if m in r.methods]
        common = Counter(l for _, r in group for l in r.lenses).most_common(2)
        lines.append(f"**{m}** appears in {n} of {len(rows)} papers {citations(i for i, _ in group)}.")
        for l, count in common:
            lines.append(f"- {count} also mention {l.lower()} {citations(i for i, r in group if l in r.lenses)}.")
    lines.append("## Changes over time")
    start, end = rows.publication_date.min(), rows.publication_date.max()
    days = ((end - start).days + 1) // 2
    early_end = start + pd.Timedelta(days=days)
    late_start = end - pd.Timedelta(days=days)
    early = rows[rows.publication_date < early_end]
    late = rows[rows.publication_date > late_start]
    if min(len(early), len(late)) < 5 or matrix.empty:
        lines.append("A comparison requires a recognized method and at least five papers in each half of the included date range.")
    else:
        lines.append(f"Comparing {start:%d %b %Y} through {(early_end-pd.Timedelta(days=1)):%d %b %Y} "
                     f"with {(late_start+pd.Timedelta(days=1)):%d %b %Y} through {end:%d %b %Y}. "
                     "Changes describe mention rates within this selection.")
        for m in matrix.Method:
            before = sum(m in tags for tags in early.methods)
            after = sum(m in tags for tags in late.methods)
            change = 100 * (after / len(late) - before / len(early))
            if before + after:
                sources = citations(i for i,r in refs if m in r.methods and
                                    (r.publication_date < early_end or r.publication_date > late_start))
                lines.append(f"- **{m}** moved from {before}/{len(early)} to {after}/{len(late)} "
                             f"({change:+.1f} percentage points) {sources}.")
    lines.append("## Potential research gaps")
    if gaps:
        for g in gaps:
            m, l = g['Method'], g['Dimension']
            lines.append(f"- How is {l.lower()} evaluated for {m.lower()}? "
                         f"{g['Observed']} papers mention both versus {g['Expected']} expected under independence. "
                         f"Method papers {citations(i for i,r in refs if m in r.methods)}. "
                         f"Dimension papers {citations(i for i,r in refs if l in r.lenses)}.")
    else:
        lines.append("No pair met the screening threshold in this selection. A small sample can hide differences.")
    lines.append("The screen flags at most half the expected joint count when at least five are expected. "
                 "Check terminology and full texts before inferring a gap. This is a descriptive screen.")
    lines.append("## Study evidence")
    for i, r in refs:
        lines.append(f"### {escape(r.title)} {cite(i)}")
        for label, quote in excerpts(r.abstract).items():
            lines.append(f"**{label}** — “{escape(quote)}” {cite(i)}")
    lines += ["## Limitations", "Selection and vocabulary influence these results. Abstracts alone cannot establish "
              "comparative performance, study quality or the absence of research. Verify excerpts against full papers.",
              "## References"]
    for i, r in refs:
        lines.append(f"{cite(i)} {escape(r.authors)} ({r.publication_date:%Y-%m-%d}). "
                     f"*{escape(r.title)}*. {escape(r.categories)}. {escape(getattr(r, 'license', ''))}")
    return "\n\n".join(lines)
