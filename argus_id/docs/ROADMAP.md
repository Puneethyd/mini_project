# Integration and architecture
Registration → fingerprint → source adapter → candidate queue → verification → case review → dry-run notice.

The original repository was not available for inspection. Keep its original registration and advanced fingerprint modules; replace the register/compare calls only after inspecting their actual interfaces. This starter has a separate SQLite database and does not migrate existing records.

## Implementation status
Working code supplied: local folder discovery, visual pHash baseline, constant-offset matching, SHA-256 evidence, SQLite cases, manual authorization review, text notice draft, FastAPI and Streamlit interfaces. Not yet implemented: live website/search/Telegram/Discord/YouTube/Reddit adapters, scheduler, audio/deep embeddings, watermark attribution, PDF reports, authentication, adaptive crawling, cross-platform analytics, automatic removal tracking.

## Next steps
1. Inspect existing repository and map its fingerprint API and database.
2. Define a source adapter returning source ID, URL, discovery time, authorized media reference and access status. Start with a controlled test site and authorized channels; respect platform permissions and rate limits. Metadata-only candidates remain unverified.
3. Add persistent jobs, deduplication by content hash, retry/backoff and health logs. Never treat a failed scan as absence of copies.
4. Integrate existing audio and deep matching; calibrate thresholds on separate labeled test sets. Add licensed distributor records and review exceptions.
5. Add PDF evidence, audit log, scheduling and status tracking. Keep notices dry-run until rights holder approval and platform process are verified.
6. Before any deployment: authentication, authorization, file validation, isolated media decoding, storage quotas, secret management, retention and audit controls.

## Evaluation
Use exact copies, unrelated videos, licensed copies, clips and modified versions of owned videos. Measure precision, recall, F1, discovery recall, localization error, processing time and fingerprint storage. Do not report unmeasured numbers. Test both short and long clips; current matching truncates to first ten minutes and does not handle speed changes reliably.
