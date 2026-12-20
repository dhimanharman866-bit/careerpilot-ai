# CareerPilot architecture

The React client calls FastAPI through the shared Axios client. The backend checks the bearer token and applies existing per-account and IP limits. SQLAlchemy reads the current account's latest resume. SQLite and PostgreSQL use the same matching code.

## Release 1 request flow

1. The Job match workspace sends a posting to `POST /jobs/parse`. The local parser recognizes headings, technology aliases, seniority and experience phrases. Checking the AI option sends only the posting to Groq. Provider errors, malformed data and ungrounded results trigger local parsing.
2. React holds the draft in memory for review. The user can edit, remove or add requirements using the source wording. Editing the source clears the draft and results.
3. `POST /jobs/match` validates every field against the posting and retrieves the newest owned resume. The database session closes before CPU inference. No client resume ID, user ID, score or vector is accepted.
4. The scoring service groups resume passages and evaluates each requirement. Unresolved responsibilities use INT8 MiniLM in one dedicated ONNX Runtime thread per process. A 512-entry in-memory cache stores text hashes and vectors. Busy, failed or timed-out inference yields a flagged lexical report. A bounded NumPy matrix is discarded after each request.
5. The report contains component weights, credits, evidence, section counts, score version and model metadata. No new database tables, comparison history or background queues are required. The original keyword API remains independent.

The browser and server do not persist these job reports. Third-party processing policies apply when Groq is selected. Production deployments should keep request bodies out of logs, size workers for model memory, and configure shared limits across replicas. Existing interview and roadmap workflows do not consume match results in Release 1.
