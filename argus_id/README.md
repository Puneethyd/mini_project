# Argus-ID — development starter
Independent local prototype; do not overwrite your existing repository. Python 3.11 recommended. Use only owned or licensed test videos. No complaints are submitted.

## Windows PowerShell
Open this extracted folder in VS Code.
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn api:app --host 127.0.0.1 --port 8000
```
In a second terminal:
```powershell
.\.venv\Scripts\python.exe -m streamlit run dashboard.py
```
Register an original, copy an authorized test candidate into media/, click Scan, review the case and download a dry-run notice. API docs: http://127.0.0.1:8000/docs.
OpenCV supplies video decoding; codec support varies. No separate FFmpeg command is used here. Keep both servers local; there is no authentication. Upload cap 200 MiB; fingerprinting samples approximately once per second, capped at four hours; matching currently compares only first 600 samples. Scores are heuristic, not probabilities. Low-motion videos may cause false positives. No audio or deep features in this baseline.

## Tests
`python -m unittest discover -s tests` from this folder with dependencies installed. Test on diverse licensed videos before making accuracy claims.

See docs/ROADMAP.md for integration steps and limitations.
