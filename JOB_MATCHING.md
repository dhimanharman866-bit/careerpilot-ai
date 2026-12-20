# Job matching guide

Open **Job match** and select **Detailed match**. Paste the posting, optionally authorize Groq extraction, and select **Extract requirements**. Check the suggested sections and use one exact phrase per line. Select **Compare resume**. Expand rows to inspect the resume evidence. **Keyword check** still calls the original endpoint.

## Install and verify

Use the project Python environment with the existing backend configuration. Install dependencies, then provision MiniLM once under the account running the backend. The setup command requires network access on a new machine. Runtime inference uses local files only.

~~~sh
python -m pip install -r requirements.txt
python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2', revision='1110a243fdf4706b3f48f1d95db1a4f5529b4d41', device='cpu')"
python -m unittest discover -s tests -v
python -m uvicorn app.main:app
~~~

Run `npm run dev` in frontend. Missing weights or an unavailable encoder leave direct evidence checks enabled and show an explicit warning when similarity was needed. No model download occurs in a request. Each worker loads the model on its first eligible comparison.

## API example

Both endpoints require the existing Bearer token. Send this to `POST /jobs/parse`.

~~~json
{"description":"Backend Developer\nRequired: Python\nPreferred: Docker\nResponsibilities: Build REST APIs","consent_to_groq":false}
~~~

Use the returned requirements, corrected if needed, in `POST /jobs/match`.

~~~json
{"description":"Backend Developer\nRequired: Python\nPreferred: Docker\nResponsibilities: Build REST APIs","requirements":{"title":"Backend Developer","required":["Python"],"preferred":["Docker"],"responsibilities":["Build REST APIs"]}}
~~~

For a resume with Python, no Docker and a semantic match for the responsibility, the score is (40 + 0 + 15) / 70 × 100 = 78.6%. Missing resume returns 404. Invalid fields or unsupported source text return 422. The maximum posting size is 15,000 characters. The review accepts 100 required skills, 100 preferred skills, 30 responsibilities, 10 experience clauses and 10 education clauses, each up to 300 characters.

## Scoring version alignment-1

Required skills carry 40 points, preferred skills 10, experience 20, responsibilities 20 and education 10. Average the credits in each populated category and normalize the weighted total by the included weights. No requirements means no score. Title and seniority are context only. Duplicate technology aliases count once, with required taking precedence.

- Direct mentions earn 100%. A curated neighboring technology earns 25% and remains a visible gap.
- Explicit years in the same passage as named technologies earn proportional credit up to the minimum requested. Dates are not added together. The same degree level without full wording earns 50%.
- Responsibilities use the best cosine similarity across up to 160 passages of up to 350 characters, prioritizing projects and experience. Similarity at least 0.42 earns 75%. Unverified or missing evidence earns zero.
- Headings, abbreviations, mixed required and preferred clauses, negation, synonyms and PDF line wrapping can cause errors. Review the extracted text. The score is a preparation aid, not a hiring prediction.

## Initial calibration

Run `python benchmarks/matching.py` with MiniLM and BAAI/bge-small-en-v1.5 cached. On eight hand-labeled English pairs, MiniLM produced 0.449–0.749 for related examples and 0.029–0.321 for unrelated examples. BGE produced 0.724–0.804 and 0.542–0.667 respectively. The thresholds were chosen using the same small sample. These results are a smoke test, not evidence of general accuracy. Validate against independent, diverse resume and posting pairs before making accuracy claims.
