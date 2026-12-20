# CareerPilot

Compare your resume with a job description, practice a role-specific interview, and review feedback on each answer. CareerPilot supports **text, audio, and video mock interviews**.

[Run locally](#run-locally) · [Job matching guide](JOB_MATCHING.md) · [Architecture](ARCHITECTURE.md) · [Engineering decisions](DECISIONS.md)

![CareerPilot dashboard showing resume score, readiness, recent sessions and three interview modes](docs/ui/dash.png)

## From resume to interview

The screenshots follow Maya, a fictional candidate applying for a backend developer role. Select any frame to view it at full size.

### 1. Check the evidence

Upload a PDF to review extracted skills, projects, and suggestions. Paste a job posting and edit the extracted requirements before comparing them with the resume.

| Resume analysis | Job match |
| --- | --- |
| [![Resume analysis with project examples and suggested improvements](docs/ui/analysis.png)](docs/ui/analysis.png) | [![Backend developer match showing Python and PostgreSQL evidence and a Kubernetes gap](docs/ui/proof.png)](docs/ui/proof.png) |

Maya’s **79.6% match** measures how much of the posting her resume supports. Python and PostgreSQL appear directly. Kubernetes has no supporting evidence. Expanding a requirement reveals the relevant resume text when available.

### 2. Practice and review

Answer by typing, recording audio, or recording video. CareerPilot transcribes spoken answers and evaluates the transcript. The next question adapts to previous answers.

| Mock interview | Interview report |
| --- | --- |
| [![Interview question about authentication in a FastAPI payment service](docs/ui/question.png)](docs/ui/question.png) | [![Interview report with technical feedback, suggested topics and answer review](docs/ui/summary.png)](docs/ui/summary.png) |

In this session, Maya’s report recommends practicing OAuth2 and FastAPI security dependencies. Saved sessions are available in Interview History.

## How it works

- **Interface** — React, Vite, React Router, and Axios.
- **API and storage** — FastAPI and SQLAlchemy with SQLite for local development or PostgreSQL via `DATABASE_URL`.
- **Matching** — PyMuPDF extracts resume text. Detailed matching combines explicit evidence with local INT8 MiniLM embeddings via ONNX Runtime from `all-MiniLM-L6-v2`. No separate vector database is required.
- **AI services** — Groq handles interview generation, evaluation, and Whisper transcription. Job description parsing runs locally by default, with optional Groq extraction.

## Run locally

### Prerequisites
- Python 3.10+
- Node.js & npm
- A Groq API Key (Set up on [Groq Console](https://console.groq.com/))

### 1. Backend Setup
1. Navigate to the root directory.
2. Create and activate a Python virtual environment:
   ```bash
   python -m venv venv
   # On Windows:
   .\venv\Scripts\activate
   # On macOS/Linux:
   source venv/bin/activate
   ```
3. Install required libraries:
   ```bash
   pip install -r requirements.txt
   ```
4. Create a `.env` file in the root directory:
   ```env
   GROQ_API_KEY=your_groq_api_key_here
   SECRET_KEY=replace_with_a_random_secret
   ALGORITHM=HS256
   ACCESS_TOKEN_EXPIRE_MINUTES=60
   ```
   Generate a unique secret with `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Keep the root `.env` private.

5. Follow the [one-time MiniLM setup](JOB_MATCHING.md#install-and-verify) before running detailed matches. The initial download requires internet access.
6. Start the FastAPI development server:
   ```bash
   uvicorn app.main:app --reload
   ```
   The backend will be running at `http://127.0.0.1:8000`.

### 2. Frontend Setup
1. Navigate to the `frontend` directory:
   ```bash
   cd frontend
   ```
2. Install npm dependencies:
   ```bash
   npm ci
   ```
3. Start the Vite React development server:
   ```bash
   npm run dev
   ```
   The frontend application will be running at `http://localhost:5173`.

## Development

With the API running, open the [interactive API reference](http://localhost:8000/docs) to explore endpoints and request formats.

Run these checks from the repository root.

```bash
python -m unittest discover -s tests -v
npm --prefix frontend run lint
npm --prefix frontend run build
```
