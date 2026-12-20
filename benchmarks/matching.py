from sentence_transformers import SentenceTransformer
import torch
torch.set_num_threads(2)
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
for name in ["sentence-transformers/all-MiniLM-L6-v2","BAAI/bge-small-en-v1.5"]:
    model = SentenceTransformer(name, local_files_only=True, device="cpu")
    vectors = model.encode([t for pair in pairs for t in pair[:2]], normalize_embeddings=True)
    sims = (vectors[::2] * vectors[1::2]).sum(axis=1)
    threshold = 0.42 if "MiniLM" in name else 0.70
    print(name, sims.round(3), flush=True)
    errors = [pair for pair, score in zip(pairs, sims) if (score >= threshold) != pair[2]]
    print(f"Threshold {threshold} | errors {len(errors)} of {len(pairs)}", errors)

