# Security and reliability decisions

## 1. Protect interview data
All answer routes join the question to the signed-in owner before any provider call. Unknown and foreign IDs return 404. One question accepts one answer. Retries return 409. Send the actual question text for evaluation. Save the next question and answer together, and create the session only after successful generation. Use lowercase difficulties and default to medium.

## 2. Limit resource use
Require authentication for standalone transcription. Count incoming bytes including chunked requests before multipart parsing completes. Allow 1 MiB of multipart overhead, 5 MiB of PDF, 10 MiB of audio or 50 MiB of video. Bound PDFs to 20 pages and 50,000 extracted characters. Decode one audio stream locally in a private temporary directory, ignoring filenames. Restrict FFmpeg input formats, protocols, runtime (60 seconds) and decoded length (reject over 180 seconds of audio). Send only normalized audio to Groq. Temporary files are removed on exceptions too.

## 3. Control access and cost
Only explicit FRONTEND_URL origins are allowed. Set a comma-separated HTTPS list in production. Localhost is a development fallback. Use identical login errors and a dummy bcrypt check. Limit new passwords to at least eight characters and at most 72 UTF-8 bytes. Per minute, allow five login attempts per IP and per account, five registrations per IP and 60 other POSTs per IP. Limit each user to 20 costly requests per minute and 100 per hour including reports. These counters are bounded, process-local and reset on restart. Configure trusted proxy addresses, shared quotas and provider spending alerts before scaling.

## 4. Treat AI output as untrusted
Separate system instructions from candidate data. Validate persisted fields and reports with Pydantic. Reject invalid scores and malformed provider responses with a generic 502. Limit completion tokens, retries and timeouts. Prompt controls cannot guarantee unbiased grades. Use these results for practice only.

## 5. Browser sessions and consent
Keep the existing cross-origin Bearer API and hold tokens only in JavaScript memory. Clear the previous localStorage key, stop logging credentials and handle expired sessions centrally. Reloading or closing the tab loses the session. Sign-out clears the browser token, but a copied JWT remains valid until its 30-minute expiry. Same-site HttpOnly cookies would require a deployment decision and CSRF controls. Active script injection remains a risk. Ask before uploads and recording. Allow permanent removal of an owned interview, its questions and answers from the app database. This does not erase provider logs, backups or the separate resume.

## 6. Rollout
Use Alembic for changes to existing databases. Keep create_all for initial empty installs. Back up the target database, stop writers, install requirements, confirm DATABASE_URL points to the intended instance and run `python -m alembic upgrade head`. For a new install, initialize the application schema first. Existing duplicates stop the upgrade for manual review. Do not discard answers automatically. Downgrade only removes the index created by this migration. Existing installs need the migration for concurrent duplicate protection.

## 7. Account verification and recovery
Set EMAIL_VERIFICATION=1 only after checking existing account addresses and configuring SMTP_HOST, SMTP_USER, SMTP_PASSWORD, SMTP_FROM and optional SMTP_PORT (465 by default, implicit TLS). Store credentials outside Git. When enabled, all users including existing users must prove email ownership and choose a password before access. Check that existing users can receive mail before rollout. A user requests a code from the sign-in screen. Only the latest code works. It contains 32 random bytes, is stored as a digest, expires after 15 minutes and can be consumed once. Limit requests to three per email per 15 minutes and five per IP per minute. Email is disabled by default. No live mail was sent.

Bind access tokens to a keyed fingerprint of the stored password hash so changing the password invalidates previous tokens. Deployment requires a fresh login. Validation errors omit raw input. Registration still reports collisions on username or email, so registration can disclose account existence even though login and recovery use generic responses.

## 8. Interview and recording behavior
Adaptive text interviews request one follow-up at a time and finish after ten answers, matching the standard question count. The last submission uses ordinary grading so it creates no unused follow-up. Navigation state selects the adaptive UI. Recorders stop just before three minutes and release media tracks on navigation. Browser timers may be delayed, so the server checks the decoded audio independently.

## 9. Verification and remaining operations
Run `python -m unittest discover -s tests -v` in a separate process. Tests use temporary SQLite, actual FFmpeg and mocked external AI and email. In frontend run `npm run lint` and `npm run build`. Verify real SMTP, Groq, browser media permissions and database upgrades in staging. Use a reverse proxy with body limits and timeouts, isolated media workers, and monitoring for 429 and 502 rates. Keep logs free of candidate text, credentials and recordings. Define backup retention and third-party deletion policies before collecting real interview data. No automatic history expiry was selected without a retention requirement. Existing tracked media deletions and unrelated workspace changes were left alone. Removing files from a checkout does not erase prior Git history.

## 10. Interface and navigation

Keep the account headline and description on a dark blue background. Give the flight illustration its own flexible space below the copy so wrapping and browser zoom cannot place text over the plane or clouds. On phones the form takes priority.

Use a light workspace with a navy navigation rail, one blue primary action and locally drawn SVG artwork. Keep the CareerPilot name and existing URLs. Group navigation by workspace, practice and progress. Use a native modal drawer on small screens for focus handling and Escape support. Remove the repeated Dashboard heading and separate profile request. The overview shows the current username and changes the main action based on resume availability. Unavailable metrics display a dash. Count sessions separately from scores and plot up to 12 scored sessions in chronological order on a fixed 0 to 10 scale.

Share account forms and recording setup across modes. Keep password visibility optional, display request errors in context and indicate pending actions. The resume drop zone accepts real drops and checks PDF size before upload. Read resume availability from the API before enabling a text interview. Explain recording limits before starting. Preserve explicit consent and deletion confirmation. Local Edge checks use mock API data at desktop and phone widths, without sending recordings, resumes or login credentials to external services.

## 11. Job description matching

### Step 1. Select the source
Use the latest uploaded resume belonging to the authenticated account. The API accepts no user or resume ID. Match against extracted text even if AI analysis failed. Run locally on the backend without saving the job description or sending it to an AI service. Reuse existing request and account limits. Accept up to 15,000 characters and 20 extra terms of up to 60 characters each.

### Step 2. Measure skill coverage
Count distinct recognized terms present in the posting. Each has equal weight, including preferred skills. Divide the number also mentioned in the resume by the total and round to a percentage. Return no score for zero recognized terms. Match case-insensitive words and curated aliases and escape user terms as literals. Return short excerpts so users can check the evidence. Terms can appear in negative statements or unrelated contexts. This measures mentions only and cannot establish proficiency, experience, hiring likelihood or equivalence between different technologies. Users can include specialized phrases missing from the catalog.

### Step 3. Review results
Expose Job match in the workspace menu and dashboard. Keep input and results in page memory. Editing either field clears stale results. Show missing mentions first, then matches with expandable excerpts from both documents. Link to resume upload or existing interview practice. No posting is passed to interview generation in this version.

### Step 4. Verify
Run the backend test suite, frontend lint and production build. Tests cover owner isolation, latest upload selection, request limits, punctuation, aliases, duplicate terms and empty results. In Edge at 1366 and 390 pixels, a temporary SQLite account matched four of six skills (67 percent), including Postgres for PostgreSQL. Checked evidence expansion and clearing results. The browser test routed requests to FastAPI TestClient without live provider calls.

## 12. Release 1 detailed alignment

Keep the local keyword comparison and introduce a separate editable workflow. Default to local extraction. Obtain explicit consent per posting for optional Groq processing and fall back on errors. Require source-grounded text so generated requirements cannot silently add skills. Users must check category assignments because presence in the posting alone cannot validate importance.

Select local MiniLM over BGE for the initial release based on the wider margin in the small paired fixture. Pin the model revision, bound passage count, reuse one CPU encoder per process and keep vectors in memory only. Use partial similarity credit for responsibilities. Keep named technologies explicit so a similar tool cannot erase a required gap. Weights and thresholds are provisional and versioned. The calculation and limitations are in JOB_MATCHING.md.

Do not store reports or change the database schema for this release. Provide evidence and a scoring explanation before any follow-up action. Saved jobs, targeted interview generation and learning plans are outside Release 1.

Browser verification exposed duplicate weighting when a responsibility also introduced a technology. The local parser now keeps a duty in the responsibilities category alone unless it explicitly signals a skill requirement or preference. A separate skills list still counts. Recognize RESTful web services as an alias of REST APIs.

## Allow the CareerPilot production frontend

The Render API rejected login preflights from the production Vercel alias. Allow https://careerpilot-ai-ashen-six.vercel.app explicitly alongside comma-separated FRONTEND_URL entries. Keep localhost as the development default and reject unrelated Vercel deployments. Update the alias if the production domain changes.

## Alignment v2 on memory-constrained workers

A Render restart coincided with a failed comparison. Memory exhaustion remains unconfirmed. Replace PyTorch and Sentence Transformers at runtime with checksum-verified INT8 MiniLM, ONNX Runtime and the matching tokenizer. Use one CPU inference thread and skip explicit responsibilities. On Render, allow first-use provisioning unless MINILM_DOWNLOAD=0. Prefer provisioning at build time.

Dynamic quantization changed one pair from 0.423 in a batch to 0.414 alone. Encode unpadded passages individually for reproducible caching and use a provisional 0.41 threshold instead of 0.42. All eight calibration examples retained their labels. Test independent data before claiming equivalent quality.

Cache up to 512 hashed text keys and vectors in process memory across requests. A busy encoder, failure or 12-second wait returns flagged lexical results. Timed-out native work retains the slot until completion. The frontend waits up to 30 seconds for the comparison. Log timing and RSS without candidate text.

Local Windows matching-only measurements on eight pairs showed peak working set decreasing from 464 to 95 MiB. A separate 30 by 160 synthetic comparison took 5.97 seconds. Render performance and total API memory require deployment measurements.

## Python 3.14 deployment compatibility

Render rejected the ONNX Runtime 1.23.2 pin. Use ONNX Runtime 1.24.4 and NumPy 2.4.3 on Python 3.14, keeping existing versions on older interpreters. Linux x86-64 wheel resolution passed on Python 3.10, 3.12, 3.13 and 3.14. The isolated Windows Python 3.14 MiniLM benchmark retained all eight classifications.
