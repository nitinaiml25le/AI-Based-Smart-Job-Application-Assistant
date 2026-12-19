import hashlib
import logging
from typing import Any, Dict, List
import httpx
from app.config import settings

logger = logging.getLogger("smarthire.jobs")

DEMO_JOBS: List[Dict[str, Any]] = [
    {
        "external_id": "demo-ml-intern-01",
        "title": "AI / Machine Learning Intern",
        "company": "NeuralStack Labs (Demo Listing)",
        "location": "Bengaluru, India (Hybrid)",
        "job_type": "Internship",
        "experience_required": "0-1 Years (Student/Fresher)",
        "salary_range": "Rs. 25,000 - Rs. 35,000 / month",
        "description": (
            "Join our Applied AI team to build LLM evaluation pipelines, RAG workflows, and NLP classifiers. "
            "Required skills: Python, PyTorch or Scikit-Learn, REST APIs, SQL, Git. "
            "Preferred: FastAPI, Docker, HuggingFace Transformers, vector databases."
        ),
        "apply_url": "https://example.org/careers/ai-ml-intern-demo",
        "source_provider": "SmartHire Demo Mode",
        "is_demo": True,
    },
    {
        "external_id": "demo-fs-grad-02",
        "title": "Junior Full-Stack Software Engineer (React + Python)",
        "company": "CloudPulse Systems (Demo Listing)",
        "location": "Hyderabad / Remote, India",
        "job_type": "Fresher",
        "experience_required": "0-1 Years",
        "salary_range": "7.5 - 10.5 LPA",
        "description": (
            "Build scalable B2B SaaS workflows using React, TypeScript, Tailwind CSS, and FastAPI. "
            "Required: JavaScript, TypeScript, React, Python, SQL, REST API design. "
            "Preferred: PostgreSQL, Docker, AWS basics, CI/CD, unit testing."
        ),
        "apply_url": "https://example.org/careers/fullstack-grad-demo",
        "source_provider": "SmartHire Demo Mode",
        "is_demo": True,
    },
    {
        "external_id": "demo-data-analyst-03",
        "title": "Associate Data & Business Intelligence Analyst",
        "company": "FinSight Analytics (Demo Listing)",
        "location": "Pune / Bengaluru, India",
        "job_type": "Fresher",
        "experience_required": "0-2 Years",
        "salary_range": "6.0 - 8.5 LPA",
        "description": (
            "Analyze product funnels, build automated KPI dashboards, and run A/B experiment statistics. "
            "Required: SQL, Python, Pandas, Data Visualization, Statistics. "
            "Preferred: PowerBI or Tableau, dbt, Snowflake."
        ),
        "apply_url": "https://example.org/careers/data-analyst-demo",
        "source_provider": "SmartHire Demo Mode",
        "is_demo": True,
    },
    {
        "external_id": "demo-backend-intern-04",
        "title": "Backend API & Cloud Engineering Intern",
        "company": "Veloce Infra (Demo Listing)",
        "location": "Remote, India",
        "job_type": "Internship",
        "experience_required": "Pre-final / Final Year Student",
        "salary_range": "Rs. 20,000 - Rs. 30,000 / month",
        "description": (
            "Design high-throughput microservices, caching layers, and automated background workers. "
            "Required: Python or Go, REST APIs, Linux, Git, Databases. "
            "Preferred: FastAPI, Redis, Docker, Kubernetes fundamentals."
        ),
        "apply_url": "https://example.org/careers/backend-intern-demo",
        "source_provider": "SmartHire Demo Mode",
        "is_demo": True,
    },
    {
        "external_id": "demo-ai-agent-05",
        "title": "Junior GenAI & Agentic Systems Developer",
        "company": "SynthMind Technologies (Demo Listing)",
        "location": "Bengaluru, India",
        "job_type": "Fresher",
        "experience_required": "0-1 Years",
        "salary_range": "9.0 - 13.0 LPA",
        "description": (
            "Develop tool-using AI agents, structured output pipelines, and automated enterprise copilots. "
            "Required: Python, LLM APIs, Prompt Engineering, JSON Schema, FastAPI. "
            "Preferred: LangGraph, React, Vector Search, Evaluation Harnesses."
        ),
        "apply_url": "https://example.org/careers/genai-agent-dev-demo",
        "source_provider": "SmartHire Demo Mode",
        "is_demo": True,
    },
]


class JobProviderAdapter:
    async def search(self, keywords: str, location: str = "", job_type: str = "") -> tuple[List[Dict[str, Any]], str]:
        if settings.ADZUNA_APP_ID and settings.ADZUNA_APP_KEY:
            jobs = await self._search_adzuna(keywords, location)
            if jobs:
                return self._filter_and_dedupe(jobs, job_type), "Adzuna Live API"

        if settings.RAPIDAPI_KEY:
            jobs = await self._search_jsearch(keywords, location)
            if jobs:
                return self._filter_and_dedupe(jobs, job_type), "JSearch Live API"

        filtered = self._filter_demo(keywords, location, job_type)
        return filtered, "Demo Mode (Configure ADZUNA or RAPIDAPI keys in .env for live feeds)"

    async def _search_adzuna(self, keywords: str, location: str) -> List[Dict[str, Any]]:
        url = f"https://api.adzuna.com/v1/api/jobs/{settings.ADZUNA_COUNTRY}/search/1"
        params = {
            "app_id": settings.ADZUNA_APP_ID,
            "app_key": settings.ADZUNA_APP_KEY,
            "what": keywords,
            "results_per_page": 15,
            "content-type": "application/json",
        }
        if location:
            params["where"] = location
        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                resp = await client.get(url, params=params)
                resp.raise_for_status()
                data = resp.json()
            results = []
            for item in data.get("results", []):
                title = item.get("title", "Software Role")
                jtype = "Internship" if "intern" in title.lower() else "Full-time"
                sal_min = item.get("salary_min")
                sal_max = item.get("salary_max")
                salary = f"{int(sal_min):,} - {int(sal_max):,}" if sal_min and sal_max else "Not Disclosed"
                results.append({
                    "external_id": f"adzuna-{item.get('id')}",
                    "title": title,
                    "company": item.get("company", {}).get("display_name", "Hiring Company"),
                    "location": item.get("location", {}).get("display_name", location or "India"),
                    "job_type": jtype,
                    "experience_required": "0-2 Years",
                    "salary_range": salary,
                    "description": item.get("description", ""),
                    "apply_url": item.get("redirect_url", ""),
                    "source_provider": "Adzuna",
                    "is_demo": False,
                })
            return results
        except Exception as exc:
            logger.error(f"Adzuna API error: {exc}")
            return []

    async def _search_jsearch(self, keywords: str, location: str) -> List[Dict[str, Any]]:
        url = "https://jsearch.p.rapidapi.com/search"
        query = f"{keywords} in {location}".strip() if location else keywords
        headers = {
            "X-RapidAPI-Key": settings.RAPIDAPI_KEY,
            "X-RapidAPI-Host": "jsearch.p.rapidapi.com",
        }
        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                resp = await client.get(url, headers=headers, params={"query": query, "num_pages": "1"})
                resp.raise_for_status()
                data = resp.json()
            results = []
            for item in data.get("data", [])[:15]:
                title = item.get("job_title", "Role")
                jtype = "Internship" if "intern" in title.lower() else (item.get("job_employment_type") or "Full-time")
                results.append({
                    "external_id": f"jsearch-{item.get('job_id')}",
                    "title": title,
                    "company": item.get("employer_name", "Company"),
                    "location": item.get("job_city") or item.get("job_country") or "Remote",
                    "job_type": jtype,
                    "experience_required": "0-2 Years",
                    "salary_range": "Not Disclosed",
                    "description": (item.get("job_description") or "")[:3000],
                    "apply_url": item.get("job_apply_link") or "",
                    "source_provider": "JSearch",
                    "is_demo": False,
                })
            return results
        except Exception as exc:
            logger.error(f"JSearch API error: {exc}")
            return []

    def _filter_and_dedupe(self, jobs: List[Dict[str, Any]], job_type: str) -> List[Dict[str, Any]]:
        seen = set()
        unique = []
        for j in jobs:
            sig = hashlib.md5(f"{j['title'].lower()}|{j['company'].lower()}".encode()).hexdigest()
            if sig in seen:
                continue
            seen.add(sig)
            if job_type and job_type.lower() not in j["job_type"].lower() and job_type.lower() not in j["title"].lower():
                continue
            unique.append(j)
        return unique

    def _filter_demo(self, keywords: str, location: str, job_type: str) -> List[Dict[str, Any]]:
        kw_tokens = [t.lower() for t in keywords.split() if len(t) > 1]
        matched = []
        for job in DEMO_JOBS:
            haystack = f"{job['title']} {job['description']} {job['job_type']}".lower()
            if job_type and job_type.lower() not in job["job_type"].lower():
                continue
            if location and location.lower() not in job["location"].lower() and "remote" not in job["location"].lower():
                continue
            if not kw_tokens or any(tok in haystack for tok in kw_tokens):
                matched.append(job)
        return matched if matched else DEMO_JOBS


job_provider = JobProviderAdapter()
