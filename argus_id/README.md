
# ARGUS-ID
### Intelligent Video Piracy Detection and Monitoring System

ARGUS-ID is a video content identification and monitoring prototype designed to discover potential unauthorized video copies using intelligent search, adaptive visual analysis and temporal video fingerprinting.

The system combines automated website monitoring, hybrid search discovery, content verification, detection case management and notifications within a centralized dashboard.

## Key Features

- Original video registration with descriptive metadata.
- SHA-256-based exact video identification.
- Temporal perceptual hashing for modified and trimmed videos.
- Intelligent metadata-based search query generation.
- Web and video search integration using Serper API.
- Adaptive thumbnail matching across different aspect ratios.
- Hybrid textual and visual relevance scoring.
- Authorized website crawling and video discovery.
- Original-specific candidate fingerprint verification.
- Automated monitoring using APScheduler.
- Persistent execution history and performance analytics.
- Duplicate detection case prevention.
- Detection notifications with read/unread management.
- Human-reviewed detection cases and evidence.
- CSV report export.
- Dry-run copyright notice generation.

## System Architecture

```mermaid
flowchart TD
    A[Original Video Registration] --> B[Fingerprint Extraction]
    B --> C[(Original Video Database)]

    A --> D[Metadata and Query Generation]
    D --> E[Web and Video Search API]
    E --> F[Candidate Discovery]
    F --> G[Adaptive Visual Analysis]
    G --> H[Hybrid Relevance Scoring]
    H --> I[Candidate Classification]

    J[Automatic Scheduler] --> D
    J --> K[Authorized Website Crawler]

    I --> L[Authorization Check]
    K --> L

    L --> M[Targeted Fingerprint Verification]
    C --> M

    M --> N{Fingerprint Match?}
    N -->|Yes| O[Detection Case]
    N -->|No| P[Non-Match Record]

    O --> Q[Notification System]
    O --> R[Human Review]

    M --> S[(Monitoring History)]
    S --> T[Streamlit Dashboard]
    Q --> T
    R --> T
    P --> T
```

## Technology Stack

| Component | Technology |
|---|---|
| Programming language | Python 3.11 |
| Frontend | Streamlit |
| Backend | FastAPI |
| API server | Uvicorn |
| Database | SQLite |
| Video processing | OpenCV |
| Numerical computation | NumPy |
| Image similarity | Scikit-image |
| Data analytics | Pandas |
| Website crawling | BeautifulSoup4 |
| Search integration | Serper API |
| Automatic scheduling | APScheduler |
| Process locking | Filelock |
| Environment configuration | Python-dotenv |

## Detection Methodology

### 1. Exact Video Identification

SHA-256 hashing is used to identify byte-identical video files.

Identical hashes indicate an exact file match.

### 2. Temporal Perceptual Fingerprinting

The fingerprinting engine:

1. Samples approximately four frames per second.
2. Converts sampled frames into grayscale.
3. Resizes frames to 32 x 32 pixels.
4. Applies Discrete Cosine Transform (DCT).
5. Extracts low-frequency 8 x 8 coefficients.
6. Generates binary perceptual fingerprints.
7. Compares fingerprints using Hamming distance.
8. Evaluates temporal offsets to identify matching video segments.

Current fingerprint configuration:

| Parameter | Value |
|---|---|
| Fingerprint version | 3 |
| Sampling frequency | 4 FPS |
| Hamming distance threshold | 18 |
| Minimum matching samples | 12 |
| Minimum similarity threshold | 80% |

The engine calculates similarity, original coverage, candidate coverage, approximate temporal offset and matched duration.

### 3. Adaptive Visual Search

Candidate thumbnails are compared against representative original video frames.

The visual engine combines:

- Perceptual hash similarity: 40%
- Color histogram similarity: 30%
- Structural Similarity Index (SSIM): 30%

Adaptive transformations include:

- Full-frame comparison
- Square cropping
- Portrait cropping
- Landscape cropping
- Multiple zoom levels

These transformations improve comparison across different thumbnail compositions and aspect ratios.

### 4. Hybrid Search Scoring

The system combines metadata relevance and visual similarity.

Hybrid Score = 0.30 x Text Score + 0.70 x Visual Score

When thumbnail analysis is unavailable, the system retains the textual relevance score.

Search scores are used for candidate prioritization, not as proof of infringement.

### 5. Targeted Candidate Verification

Discovered candidates are classified according to their source, priority and authorization status.

Eligible videos are compared against their associated registered original.

Repeated discoveries of the same video URL are consolidated to prevent duplicate comparison records.

### 6. Automated Monitoring

APScheduler manages periodic website crawling and search discovery.

The monitoring system records:

- Job execution status
- Start and completion timestamps
- Execution duration
- Successful and failed runs
- Partial failures
- Verification outcomes

Process locking prevents multiple scheduler instances from running simultaneously.

### 7. Detection and Notification Management

Matching videos generate detection cases containing comparison evidence.

New detection cases automatically generate persistent notifications.

Existing cases are updated instead of creating duplicate alerts.

Human review is required before generating any dry-run copyright notice.

## Project Structure

```text
argus_id/
|
|-- api.py
|-- dashboard.py
|-- core.py
|-- search_api.py
|-- search_config.py
|-- query_engine.py
|-- visual_search.py
|-- adaptive_visual.py
|-- thumbnail_search.py
|-- source_identity.py
|-- candidate_verifier.py
|-- web_verification.py
|-- verification_history.py
|-- web_crawler.py
|-- scheduler.py
|-- monitoring_state.py
|-- alerts.py
|
|-- sources.json
|-- requirements.txt
|-- .env.example
|-- .gitignore
|-- README.md
|
|-- media/
|-- originals/
|-- test_website/
|-- tests/
|-- docs/
|
|-- test_alerts.py
|-- test_targeted_scan.py
|-- test_web_verification.py
|-- test_verification_history.py
|-- test_source_identity.py
```

Runtime databases, downloaded videos, original videos, credentials and search results are excluded from version control.

## Installation

Python 3.11 is recommended.

Open the argus_id directory in VS Code.

### Windows Git Bash

Create a virtual environment:

```bash
python -m venv .venv
```

Install dependencies:

```bash
./.venv/Scripts/python.exe -m pip install -r requirements.txt
```

Verify dependencies:

```bash
./.venv/Scripts/python.exe -m pip check
```

## Search API Configuration

Copy the environment template:

```bash
cp .env.example .env
```

Configure your own Serper API key inside .env:

```text
SERPER_API_KEY=your_api_key_here
```

Never commit the actual .env file.

An API key is required for online search discovery but not for local fingerprint comparisons.

## Running the Application

### Terminal 1: Backend

```bash
./.venv/Scripts/python.exe -m uvicorn api:app --host 127.0.0.1 --port 8000
```

API documentation:

http://127.0.0.1:8000/docs

### Terminal 2: Dashboard

```bash
./.venv/Scripts/python.exe -m streamlit run dashboard.py
```

Dashboard:

http://localhost:8501

### Terminal 3: Automatic Monitoring

```bash
./.venv/Scripts/python.exe scheduler.py
```

For crawler-only monitoring:

```bash
./.venv/Scripts/python.exe scheduler.py --crawler-only
```

For individual monitoring operations:

```bash
./.venv/Scripts/python.exe scheduler.py --once crawler
./.venv/Scripts/python.exe scheduler.py --once search
./.venv/Scripts/python.exe scheduler.py --once verification
```

Search operations consume API credits.

## Local Demonstration

Use only owned, licensed or otherwise authorized video samples.

1. Register an original video using the dashboard.
2. Prepare an exact copy, a trimmed copy and an unrelated video.
3. Place the authorized candidate videos inside test_website.
4. Update index.html with the corresponding video links.
5. Start the local test website:

```bash
./.venv/Scripts/python.exe -m http.server 9000 --bind 127.0.0.1 --directory test_website
```

6. Execute the crawler or verification test.
7. Review matching cases, evidence and notifications.

The test videos are not distributed with the current application files.

## Dashboard Modules

| Module | Function |
|---|---|
| Overview | System statistics and recent cases |
| Register Video | Original video registration |
| Search Discovery | Search results and hybrid relevance analytics |
| Candidate Verification | Eligibility and fingerprint verification results |
| Monitoring Sources | Website source configuration |
| Monitoring Activity | Scheduler history and performance |
| Detection Cases | Evidence and human review |
| Notifications | Detection alerts and read/unread management |

## Monitoring Configuration

The sources.json file controls monitoring behavior.

Default configuration:

| Setting | Value |
|---|---|
| Website scan interval | 1 minute |
| Search interval | 60 minutes |
| Maximum crawler download | 100 MB |
| Crawler on startup | Enabled |
| Search on startup | Disabled |
| Default test source | http://127.0.0.1:9000 |

Increase the search interval when necessary to manage API usage.

## Experimental Results

### Controlled Video Verification

| Test sample | Similarity | Original coverage | Outcome |
|---|---:|---:|---|
| Exact copy | 100% | 100% | Match |
| Trimmed copy | 95.45% | 43.75% | Match |
| Unrelated video | 6.25% | 6.25% | No match |

The trimmed candidate achieved 95.45% candidate coverage with approximately 5.25 seconds of matching content.

### Search Discovery Experiment

| Metric | Result |
|---|---:|
| Total stored discoveries | 117 |
| Recognized original source | 1 |
| Other candidates | 116 |
| Hybrid-scored candidates | 36 |
| Text-only candidates | 80 |
| Total visual analyses | 37 |

### Adaptive Visual Benchmark

| Method | Known-source visual score |
|---|---:|
| Baseline thumbnail comparison | 61.43% |
| Fast adaptive comparison | 74.32% |

The adaptive comparison improved the known-source thumbnail score in the recorded experiment.

### Integration Testing

- Python compilation: Passed
- API connectivity: Passed
- Targeted fingerprint verification: Passed
- Duplicate comparison prevention: Passed
- Persistent verification history: Passed
- Notification management: Passed
- Dashboard integration: Passed
- Scheduler execution: Passed
- SQLite integrity checks: Passed

These results represent controlled prototype experiments, not statistically validated real-world accuracy.

## Searching a single video

In **Register Video**, enable **Search only this video after registration** to
run discovery once the upload succeeds. The checkbox defaults to off. To retry
without uploading again, select a registered ID in **Search Discovery** and
click **Search this video only**. Both actions use Serper credits and send
generated search terms to the provider. Configure SERPER_API_KEY in the
backend environment and restart FastAPI after changing it.

The synchronous endpoint `POST /originals/{original_id}/search` reports the
number of successful queries, current links, new links and errors. A busy
search returns HTTP 409. The dashboard retains history across originals.
Targeted searches perform discovery only. The scheduled search still checks all
registered videos, passes only current results to verification and records
partial or failed runs when provider requests fail. Standalone verification
can still review the saved history.

## Testing

Run `python -m unittest discover -s tests -v` from argus_id with Python 3.11+
and the project dependencies. The unit tests simulate search requests and
use temporary discovery files.

The integration scripts require appropriate local video fixtures and, in some cases, an initialized database and running test website.

```bash
./.venv/Scripts/python.exe test_source_identity.py
./.venv/Scripts/python.exe test_targeted_scan.py
./.venv/Scripts/python.exe test_web_verification.py
./.venv/Scripts/python.exe test_verification_history.py
./.venv/Scripts/python.exe test_alerts.py
```

Some integration tests modify local detection records or create test notifications. Use a dedicated test database or backed-up development environment.

## Security and Responsible Use

- Use only authorized downloadable video sources.
- Keep API credentials outside version control.
- Do not bypass platform access restrictions.
- Keep application servers bound to localhost.
- Human review is required for detection cases.
- Content similarity does not establish copyright ownership or infringement.
- Copyright notices are generated as drafts only.
- No complaints or takedown requests are automatically submitted.

## Current Limitations

- Automated candidate verification is currently restricted to the configured local authorized test source.
- External search discoveries require manual review.
- Cached video downloads may not reflect subsequent source changes.
- Search coverage depends on the external search provider.
- Thumbnail scores may produce false positives.
- Audio fingerprinting and deep-learning features are not implemented.
- Verification history contains recorded comparisons rather than guaranteed current source content.
- The application does not implement production authentication.
- In-app notifications require dashboard refresh or rerun.
- General detection accuracy requires evaluation using a larger labeled dataset.

## Future Enhancements

- Audio fingerprinting.
- Deep-learning-based video embeddings.
- Improved transformation-resistant fingerprinting.
- Distributed and scalable monitoring.
- Authorized platform integrations.
- Automated cache freshness validation.
- Comprehensive precision and recall evaluation.
- Secure multi-user authentication.
- Email and external notification integrations.

## Project Status

Functional academic prototype with integrated search discovery, video fingerprinting, monitoring, verification, evidence management and notification workflows.

Designed for research, educational demonstrations and authorized content monitoring.
