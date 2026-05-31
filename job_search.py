"""
job_search.py
-------------
Phase 2: Job search across LinkedIn, Indeed, and Naukri.

Strategy:
- Adzuna API (free, reliable) — proxies Indeed-style results globally
- JSearch via RapidAPI — covers LinkedIn + Indeed
- Naukri — web scraping via Playwright (no public API)
"""

import json
import os
import time
from dataclasses import dataclass, field, asdict
from typing import Optional
import urllib.request
import urllib.parse


# ── Data model ────────────────────────────────────────────────────────────────

@dataclass
class Job:
    id: str
    title: str
    company: str
    location: str
    source: str                      # "linkedin", "indeed", "naukri", "adzuna"
    url: str
    description: str = ""
    salary: str = ""
    posted_date: str = ""
    job_type: str = ""               # full-time, part-time, contract
    remote: bool = False
    skills_required: list = field(default_factory=list)
    match_score: float = 0.0         # filled in Phase 3
    match_reason: str = ""           # filled in Phase 3

    def to_dict(self):
        return asdict(self)


# ── Adzuna API (free tier — global, covers India too) ─────────────────────────

class AdzunaSearcher:
    """
    Free API. Sign up at https://developer.adzuna.com
    Covers India, US, UK, and 15+ countries.
    """

    BASE_URL = "https://api.adzuna.com/v1/api/jobs"

    def __init__(self):
        self.app_id = os.environ.get("ADZUNA_APP_ID", "")
        self.api_key = os.environ.get("ADZUNA_API_KEY", "")

    def is_configured(self) -> bool:
        return bool(self.app_id and self.api_key)

    def search(self, keywords: str, location: str = "india", max_results: int = 20) -> list[Job]:
        if not self.is_configured():
            print("[Adzuna] Skipped — ADZUNA_APP_ID / ADZUNA_API_KEY not set")
            return []

        country = "in" if "india" in location.lower() else "us"
        params = urllib.parse.urlencode({
            "app_id": self.app_id,
            "app_key": self.api_key,
            "results_per_page": min(max_results, 50),
            "what": keywords,
            "where": location,
            "content-type": "application/json",
        })
        url = f"{self.BASE_URL}/{country}/search/1?{params}"

        try:
            with urllib.request.urlopen(url, timeout=10) as resp:
                data = json.loads(resp.read())
        except Exception as e:
            print(f"[Adzuna] Request failed: {e}")
            return []

        jobs = []
        for item in data.get("results", []):
            jobs.append(Job(
                id=f"adzuna_{item.get('id', '')}",
                title=item.get("title", ""),
                company=item.get("company", {}).get("display_name", ""),
                location=item.get("location", {}).get("display_name", ""),
                source="indeed_adzuna",
                url=item.get("redirect_url", ""),
                description=item.get("description", ""),
                salary=self._parse_salary(item),
                posted_date=item.get("created", "")[:10],
                job_type=item.get("contract_time", ""),
            ))
        print(f"[Adzuna] Found {len(jobs)} jobs for '{keywords}'")
        return jobs

    def _parse_salary(self, item: dict) -> str:
        min_s = item.get("salary_min")
        max_s = item.get("salary_max")
        if min_s and max_s:
            return f"₹{int(min_s):,} – ₹{int(max_s):,}"
        return ""


# ── JSearch via RapidAPI (LinkedIn + Indeed) ──────────────────────────────────

class JSearchSearcher:
    """
    RapidAPI JSearch — covers LinkedIn, Indeed, Glassdoor, ZipRecruiter.
    Free tier: 200 requests/month.
    Sign up at https://rapidapi.com/letscrape-6bRBa3QguO5/api/jsearch
    """

    BASE_URL = "https://jsearch.p.rapidapi.com/search"

    def __init__(self):
        self.api_key = os.environ.get("RAPIDAPI_KEY", "")

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def search(self, keywords: str, location: str = "India", max_results: int = 20) -> list[Job]:
        if not self.is_configured():
            print("[JSearch] Skipped — RAPIDAPI_KEY not set")
            return []

        params = urllib.parse.urlencode({
            "query": f"{keywords} in {location}",
            "page": "1",
            "num_pages": "1",
            "date_posted": "month",
        })
        url = f"{self.BASE_URL}?{params}"
        req = urllib.request.Request(url, headers={
            "X-RapidAPI-Key": self.api_key,
            "X-RapidAPI-Host": "jsearch.p.rapidapi.com",
        })

        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read())
        except Exception as e:
            print(f"[JSearch] Request failed: {e}")
            return []

        jobs = []
        for item in data.get("data", [])[:max_results]:
            source = "linkedin" if "linkedin" in item.get("job_apply_link", "").lower() else "indeed"
            jobs.append(Job(
                id=f"jsearch_{item.get('job_id', '')}",
                title=item.get("job_title", ""),
                company=item.get("employer_name", ""),
                location=f"{item.get('job_city', '')}, {item.get('job_country', '')}".strip(", "),
                source=source,
                url=item.get("job_apply_link", item.get("job_google_link", "")),
                description=item.get("job_description", "")[:1000],
                salary=self._parse_salary(item),
                posted_date=item.get("job_posted_at_datetime_utc", "")[:10],
                job_type=item.get("job_employment_type", ""),
                remote=item.get("job_is_remote", False),
                skills_required=item.get("job_required_skills") or [],
            ))
        print(f"[JSearch] Found {len(jobs)} jobs for '{keywords}'")
        return jobs

    def _parse_salary(self, item: dict) -> str:
        min_s = item.get("job_min_salary")
        max_s = item.get("job_max_salary")
        period = item.get("job_salary_period", "")
        if min_s and max_s:
            return f"{min_s:,} – {max_s:,} {period}"
        return ""


# ── Naukri scraper (Playwright) ───────────────────────────────────────────────

class NaukriSearcher:
    """
    Naukri has no public API. We scrape using Playwright.
    Install: pip install playwright && playwright install chromium
    """

    def is_configured(self) -> bool:
        try:
            import playwright  # noqa
            return True
        except ImportError:
            return False

    def search(self, keywords: str, location: str = "India", max_results: int = 20) -> list[Job]:
        if not self.is_configured():
            print("[Naukri] Skipped — playwright not installed. Run: pip install playwright && playwright install chromium")
            return []

        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            return []

        keyword_slug = keywords.lower().replace(" ", "-")
        location_slug = location.lower().replace(" ", "-")
        url = f"https://www.naukri.com/{keyword_slug}-jobs-in-{location_slug}"

        jobs = []
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                page = browser.new_page(user_agent=(
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                ))
                page.goto(url, timeout=20000)
                page.wait_for_timeout(3000)

                cards = page.query_selector_all("article.jobTuple")[:max_results]
                for card in cards:
                    try:
                        title_el = card.query_selector("a.title")
                        company_el = card.query_selector("a.subTitle")
                        loc_el = card.query_selector("li.location span")
                        salary_el = card.query_selector("li.salary span")
                        desc_el = card.query_selector("div.job-description")

                        title = title_el.inner_text().strip() if title_el else ""
                        link = title_el.get_attribute("href") if title_el else ""
                        company = company_el.inner_text().strip() if company_el else ""
                        loc = loc_el.inner_text().strip() if loc_el else ""
                        salary = salary_el.inner_text().strip() if salary_el else ""
                        desc = desc_el.inner_text().strip() if desc_el else ""

                        if title:
                            jobs.append(Job(
                                id=f"naukri_{hash(link)}",
                                title=title,
                                company=company,
                                location=loc,
                                source="naukri",
                                url=link,
                                description=desc,
                                salary=salary,
                            ))
                    except Exception:
                        continue

                browser.close()
        except Exception as e:
            print(f"[Naukri] Scraping failed: {e}")

        print(f"[Naukri] Found {len(jobs)} jobs for '{keywords}'")
        return jobs


# ── AI Ranking with Claude ────────────────────────────────────────────────────

def rank_jobs_with_claude(jobs: list[Job], profile: dict) -> list[Job]:
    """
    Use Claude to score each job against the candidate profile.
    Returns jobs sorted by match_score descending.
    """
    import anthropic

    if not jobs:
        return []

    client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

    profile_summary = f"""
Candidate: {profile.get('personal', {}).get('name', 'Unknown')}
Title: {profile.get('current_title', '')}
Years of experience: {profile.get('years_of_experience', 0)}
Skills: {', '.join(profile.get('skills', {}).get('technical', [])[:15])}
Keywords: {', '.join(profile.get('keywords', [])[:15])}
Preferred roles: {', '.join(profile.get('job_preferences', {}).get('preferred_roles', []))}
Seniority: {profile.get('job_preferences', {}).get('seniority_level', '')}
"""

    jobs_text = "\n\n".join([
        f"JOB {i+1}:\nTitle: {j.title}\nCompany: {j.company}\nLocation: {j.location}\nDescription: {j.description[:400]}"
        for i, j in enumerate(jobs[:20])  # limit to 20 per API call
    ])

    prompt = f"""
You are a job matching expert. Score each job against this candidate profile.

CANDIDATE PROFILE:
{profile_summary}

JOBS TO EVALUATE:
{jobs_text}

Return ONLY a JSON array (no markdown) with one object per job in this exact format:
[
  {{"job_index": 1, "score": 85, "reason": "Strong match — Python and 5 years exp align well with JD requirements"}},
  {{"job_index": 2, "score": 42, "reason": "Partial match — role requires Java which candidate lacks"}}
]

Score 0-100. Be specific in the reason (max 15 words).
"""

    try:
        message = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}]
        )
        response = message.content[0].text.strip()
        if response.startswith("```"):
            response = "\n".join(l for l in response.splitlines() if not l.strip().startswith("```"))

        scores = json.loads(response)
        for item in scores:
            idx = item["job_index"] - 1
            if 0 <= idx < len(jobs):
                jobs[idx].match_score = item["score"]
                jobs[idx].match_reason = item["reason"]
    except Exception as e:
        print(f"[Claude Ranking] Failed: {e}")

    return sorted(jobs, key=lambda j: j.match_score, reverse=True)


# ── Main search pipeline ──────────────────────────────────────────────────────

def search_jobs(
    profile: dict,
    extra_keywords: str = "",
    location: str = "India",
    max_per_source: int = 15,
    rank_with_ai: bool = True,
) -> list[Job]:
    """
    Full pipeline: build search query from profile → search all sources → AI rank.

    Args:
        profile:        Parsed resume profile dict from Phase 1.
        extra_keywords: Additional keywords from the user (e.g. "remote fintech").
        location:       Target job location.
        max_per_source: Max jobs to fetch per source.
        rank_with_ai:   Whether to rank results with Claude.

    Returns:
        List of Job objects sorted by match score.
    """
    # Build search query from profile
    preferred_roles = profile.get("job_preferences", {}).get("preferred_roles", [])
    top_skills = profile.get("skills", {}).get("technical", [])[:5]
    current_title = profile.get("current_title", "")

    base_query = preferred_roles[0] if preferred_roles else current_title
    if extra_keywords:
        base_query = f"{base_query} {extra_keywords}"

    print(f"\n🔍 Searching for: '{base_query}' in {location}")
    print("─" * 50)

    all_jobs = []

    # Search all sources
    searchers = [
        AdzunaSearcher(),
        JSearchSearcher(),
        NaukriSearcher(),
    ]

    for searcher in searchers:
        try:
            results = searcher.search(base_query, location, max_per_source)
            all_jobs.extend(results)
        except Exception as e:
            print(f"[{searcher.__class__.__name__}] Error: {e}")

    # Deduplicate by title + company
    seen = set()
    unique_jobs = []
    for job in all_jobs:
        key = f"{job.title.lower()}_{job.company.lower()}"
        if key not in seen:
            seen.add(key)
            unique_jobs.append(job)

    print(f"\n✅ Total unique jobs found: {len(unique_jobs)}")

    # AI ranking
    if rank_with_ai and unique_jobs and os.environ.get("ANTHROPIC_API_KEY"):
        print("🤖 Ranking with Claude...")
        unique_jobs = rank_jobs_with_claude(unique_jobs, profile)

    return unique_jobs


# ── CLI entry point ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python job_search.py <path_to_profile.json> [location]")
        sys.exit(1)

    profile = json.loads(open(sys.argv[1]).read())
    location = sys.argv[2] if len(sys.argv) > 2 else "India"

    jobs = search_jobs(profile, location=location)

    print(f"\n── Top 10 Matches ──────────────────────────────────")
    for i, job in enumerate(jobs[:10], 1):
        score = f"[{job.match_score:.0f}%]" if job.match_score else ""
        print(f"{i:2}. {score} {job.title} @ {job.company} ({job.location}) — {job.source}")
        if job.match_reason:
            print(f"    {job.match_reason}")
