from time import perf_counter
import psutil
from app.ai.semantic import similarities

pairs = [
    ("Build REST APIs", "Developed RESTful web services for payments", True),
    ("Deploy applications on cloud infrastructure", "Deployed services to AWS using Terraform", True),
    ("Analyze customer data", "Studied customer behavior using sales records", True),
    ("Design relational databases", "Created SQL schemas for an order management system", True),
    ("Build REST APIs", "Managed store inventory", False),
    ("Write automated tests", "Wrote quarterly financial reports", False),
    ("Develop web applications", "Developed a sales plan", False),
    ("Manage engineering teams", "Studied mechanical engineering", False),
]

queries, passages, labels = zip(*pairs)
for run in ("cold", "cached"):
    start = perf_counter()
    scores = similarities(queries, passages)
    if scores is None:
        raise SystemExit("No semantic result. Run python -m app.ai.semantic first.")
    proc = psutil.Process().memory_info()
    print(run, round(perf_counter()-start, 4), "seconds", proc.rss/1048576, "MiB RSS",
          getattr(proc, "peak_wset", 0)/1048576 or "unknown", "MiB peak")
    print(scores.diagonal().round(3))
    assert list(scores.diagonal().round(3) >= 0.41) == list(labels)
