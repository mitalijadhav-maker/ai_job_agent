"""
resume_parser.py
----------------
Phase 1: Resume parsing & structured profile extraction using Claude API.

Supports PDF and DOCX resume uploads.
Extracts: personal info, skills, experience, education, keywords.
"""

import json
import os
from pathlib import Path

import anthropic
import fitz  # PyMuPDF
from docx import Document


# ── Claude client ────────────────────────────────────────────────────────────

def get_client() -> anthropic.Anthropic:
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise EnvironmentError(
            "ANTHROPIC_API_KEY not set. Export it before running:\n"
            "  export ANTHROPIC_API_KEY=sk-ant-..."
        )
    return anthropic.Anthropic(api_key=api_key)


# ── Text extraction ───────────────────────────────────────────────────────────

def extract_text_from_pdf(file_path: str) -> str:
    """Extract raw text from a PDF resume using PyMuPDF."""
    doc = fitz.open(file_path)
    pages = [page.get_text("text") for page in doc]
    doc.close()
    return "\n".join(pages).strip()


def extract_text_from_docx(file_path: str) -> str:
    """Extract raw text from a DOCX resume."""
    doc = Document(file_path)
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    return "\n".join(paragraphs).strip()


def extract_text(file_path: str) -> str:
    """Auto-detect file type and extract text."""
    ext = Path(file_path).suffix.lower()
    if ext == ".pdf":
        return extract_text_from_pdf(file_path)
    elif ext in (".docx", ".doc"):
        return extract_text_from_docx(file_path)
    elif ext == ".txt":
        return Path(file_path).read_text(encoding="utf-8")
    else:
        raise ValueError(f"Unsupported file type: {ext}. Use PDF, DOCX, or TXT.")


# ── Claude extraction prompt ──────────────────────────────────────────────────

EXTRACTION_SYSTEM_PROMPT = """
You are an expert resume parser. Extract structured information from the raw resume text provided.
Return ONLY valid JSON — no markdown, no preamble, no explanation.

The JSON schema must follow this structure exactly:
{
  "personal": {
    "name": "Full Name",
    "email": "email@example.com",
    "phone": "phone number or null",
    "location": "City, Country or null",
    "linkedin": "LinkedIn URL or null",
    "github": "GitHub URL or null",
    "portfolio": "Portfolio URL or null"
  },
  "summary": "Professional summary in 2-3 sentences, synthesized from the resume",
  "current_title": "Most recent job title",
  "years_of_experience": 5,
  "skills": {
    "technical": ["Python", "SQL", "AWS"],
    "soft": ["Leadership", "Communication"],
    "tools": ["Jira", "Git", "Docker"],
    "languages": ["English", "Hindi"]
  },
  "experience": [
    {
      "company": "Company Name",
      "title": "Job Title",
      "location": "City, Country",
      "start_date": "Jan 2020",
      "end_date": "Present",
      "duration_months": 24,
      "description": "Brief description of role",
      "achievements": ["Achievement 1", "Achievement 2"],
      "technologies": ["Tech1", "Tech2"]
    }
  ],
  "education": [
    {
      "institution": "University Name",
      "degree": "Bachelor of Engineering",
      "field": "Computer Science",
      "graduation_year": 2018,
      "gpa": null
    }
  ],
  "certifications": [
    {
      "name": "Certification Name",
      "issuer": "Issuing Organization",
      "year": 2022
    }
  ],
  "keywords": ["keyword1", "keyword2"],
  "job_preferences": {
    "preferred_roles": ["Software Engineer", "Backend Developer"],
    "preferred_industries": [],
    "seniority_level": "Senior",
    "work_type": "Full-time",
    "open_to_remote": true
  }
}

Rules:
- If a field is unknown or not present, use null (not empty string).
- For years_of_experience, calculate from the earliest job start date.
- keywords should be the 10-15 most important skills/terms for job matching.
- preferred_roles should be inferred from job history if not explicitly stated.
- seniority_level must be one of: Intern, Junior, Mid, Senior, Lead, Principal, Director, VP, C-Suite.
"""


def parse_resume_with_claude(raw_text: str) -> dict:
    """
    Send raw resume text to Claude and get back a structured profile dict.
    """
    client = get_client()

    message = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=2048,
        system=EXTRACTION_SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": f"Parse this resume and return structured JSON:\n\n{raw_text}"
            }
        ]
    )

    response_text = message.content[0].text.strip()

    # Strip markdown code fences if Claude adds them despite instructions
    if response_text.startswith("```"):
        lines = response_text.splitlines()
        response_text = "\n".join(
            line for line in lines
            if not line.strip().startswith("```")
        )

    try:
        return json.loads(response_text)
    except json.JSONDecodeError as e:
        raise ValueError(f"Claude returned invalid JSON: {e}\n\nRaw response:\n{response_text}")


# ── Main pipeline ─────────────────────────────────────────────────────────────

def parse_resume(file_path: str, save_output: bool = True) -> dict:
    """
    Full pipeline: file → raw text → Claude → structured profile dict.

    Args:
        file_path: Path to PDF, DOCX, or TXT resume file.
        save_output: If True, saves the profile JSON next to the input file.

    Returns:
        Structured profile dictionary.
    """
    print(f"[1/3] Extracting text from: {file_path}")
    raw_text = extract_text(file_path)

    if not raw_text.strip():
        raise ValueError("No text could be extracted from the resume. Is it a scanned image?")

    print(f"[2/3] Sending to Claude for structured extraction ({len(raw_text)} chars)...")
    profile = parse_resume_with_claude(raw_text)

    if save_output:
        output_path = Path(file_path).with_suffix(".profile.json")
        output_path.write_text(json.dumps(profile, indent=2, ensure_ascii=False))
        print(f"[3/3] Profile saved to: {output_path}")
    else:
        print("[3/3] Extraction complete.")

    return profile


# ── CLI entry point ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python resume_parser.py <path_to_resume.pdf>")
        sys.exit(1)

    profile = parse_resume(sys.argv[1])
    print("\n── Extracted Profile ──────────────────────────────")
    print(json.dumps(profile, indent=2))
