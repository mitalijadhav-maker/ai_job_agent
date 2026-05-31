# AI Job Agent — Phase 1: Resume Parser

Extract a fully structured candidate profile from any PDF, DOCX, or TXT resume using Claude claude-sonnet-4-20250514.

## Quick start

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Set your API key
```bash
export ANTHROPIC_API_KEY=sk-ant-...
```
Get your key at https://console.anthropic.com

### 3a. Run the Streamlit UI
```bash
streamlit run app.py
```
Open http://localhost:8501 in your browser.

### 3b. Or run from the command line
```bash
python resume_parser.py /path/to/resume.pdf
```
This saves a `resume.profile.json` next to the input file.

---

## What gets extracted

| Field | Details |
|-------|---------|
| Personal info | Name, email, phone, location, LinkedIn, GitHub |
| Summary | Auto-synthesized 2-3 sentence summary |
| Current title | Most recent job title |
| Years of experience | Calculated from earliest job date |
| Skills | Technical, tools, soft skills, languages |
| Experience | Each role: company, title, dates, achievements, technologies |
| Education | Degree, field, institution, graduation year |
| Certifications | Name, issuer, year |
| Keywords | 10-15 top terms for job matching (used in Phase 2) |
| Job preferences | Inferred preferred roles, seniority, remote preference |

---

## Output: profile.json

The extracted profile is a structured JSON object that feeds directly into:
- **Phase 2** — Job search (keywords + preferences used as search filters)
- **Phase 3** — AI matching (resume skills matched against JD requirements)
- **Phase 4** — Auto-apply (personal info used to fill ATS forms)

---

## Project structure

```
phase1/
├── resume_parser.py   # Core parsing logic (text extraction + Claude API)
├── app.py             # Streamlit UI
├── requirements.txt   # Dependencies
└── README.md          # This file
```

---

## Notes

- Scanned/image-based PDFs are not supported (no OCR). Use text-based PDFs.
- The Claude prompt is tuned for English resumes. Multilingual support is possible with minor prompt changes.
- The `profile.json` is the contract between Phase 1 and all subsequent phases — don't change its schema without updating downstream code.
