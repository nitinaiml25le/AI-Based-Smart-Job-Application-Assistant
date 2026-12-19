"""Job Trust Analysis Agent: transparent credibility & risk checks without false fraud accusations."""
import re
import time
from typing import Any, Dict, List
from urllib.parse import urlparse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import BaseAgent
from app.models import Job, JobTrustReport
from app.services.ai_service import ai_service


SUSPICIOUS_PHRASES = [
    ("UPFRONT_FEE", "Upfront Payment / Registration Fee Mentioned", "high", r"(?i)(registration fee|security deposit|pay\s+(?:rs|inr|\$)\s*\d+|training fee|refundable deposit)"),
    ("UNOFFICIAL_CHAT", "Informal Messaging Channel Solicited", "medium", r"(?i)(whatsapp\s+only|telegram\s+@|dm\s+on\s+whatsapp|ping\s+on\s+telegram)"),
    ("PII_HARVEST", "Early Sensitive Personal Data Requested", "high", r"(?i)(aadhaar|pan\s+card\s+copy|bank\s+account\s+number|passport\s+scan|otp)"),
    ("GUARANTEED_INCOME", "Unrealistic / Guaranteed Earnings Claim", "medium", r"(?i)(earn\s+\$?\d+k?\s+daily|guaranteed\s+placement|no\s+interview\s+required|instant\s+offer\s+letter)"),
]

URL_SHORTENERS = {"bit.ly", "tinyurl.com", "t.co", "rb.gy", "cutt.ly", "is.gd"}


class JobTrustAnalysisAgent(BaseAgent):
    name = "JobTrustAnalysisAgent"

    async def analyze_listing(
        self,
        user_id: int,
        db: AsyncSession,
        job_id: int | None = None,
        title: str = "",
        company: str = "",
        location: str = "",
        salary_range: str = "",
        apply_url: str = "",
        description: str = "",
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        job = None
        if job_id:
            job = (await db.execute(select(Job).where(Job.id == job_id))).scalar_one_or_none()
            if job:
                title = job.title
                company = job.company
                location = job.location
                salary_range = job.salary_range
                apply_url = job.apply_url
                description = job.description

        indicators: List[Dict[str, str]] = []
        evidence_used: List[str] = []
        penalty = 0.0

        # 1. Description red-flag scan
        for code, label, sev, pattern in SUSPICIOUS_PHRASES:
            m = re.search(pattern, description or "")
            if m:
                indicators.append({
                    "code": code,
                    "label": label,
                    "severity": sev,
                    "reason": f"Job description contains phrase matching '{m.group(0)}'.",
                    "evidence": m.group(0),
                })
                evidence_used.append(f"JD text match: '{m.group(0)}'")
                penalty += 25.0 if sev == "high" else 14.0

        # 2. URL & domain inspection
        if not apply_url or not apply_url.strip():
            indicators.append({
                "code": "MISSING_APPLY_URL",
                "label": "Missing Official Application URL",
                "severity": "low",
                "reason": "No direct company career portal URL is attached to this listing.",
                "evidence": "apply_url is empty",
            })
            evidence_used.append("Missing apply_url field")
            penalty += 8.0
        else:
            parsed_url = urlparse(apply_url.strip())
            domain = parsed_url.netloc.lower()
            if parsed_url.scheme != "https":
                indicators.append({
                    "code": "INSECURE_HTTP",
                    "label": "Non-HTTPS Application Link",
                    "severity": "medium",
                    "reason": "Application URL does not use encrypted HTTPS.",
                    "evidence": apply_url[:120],
                })
                evidence_used.append(f"URL scheme: {parsed_url.scheme}")
                penalty += 15.0
            if any(short in domain for short in URL_SHORTENERS):
                indicators.append({
                    "code": "SHORTENED_URL",
                    "label": "Obfuscated / Shortened URL",
                    "severity": "medium",
                    "reason": "Shortened URLs hide the final destination domain.",
                    "evidence": domain,
                })
                evidence_used.append(f"URL shortener domain: {domain}")
                penalty += 15.0
            if "example.org" in domain or "example.com" in domain:
                indicators.append({
                    "code": "DEMO_PLACEHOLDER_URL",
                    "label": "Sample / Demo Placeholder URL",
                    "severity": "low",
                    "reason": "Listing uses an example placeholder link from demo catalog data.",
                    "evidence": domain,
                })
                evidence_used.append(f"Demo domain: {domain}")
                penalty += 5.0

        # 3. Missing company / thin description / salary anomalies
        if not company or len(company.strip()) < 2 or "confidential" in company.lower():
            indicators.append({
                "code": "VAGUE_COMPANY",
                "label": "Missing or Vague Company Identity",
                "severity": "medium",
                "reason": "Employer identity is missing or obscured, making independent verification harder.",
                "evidence": f"company='{company}'",
            })
            evidence_used.append("Company field missing/vague")
            penalty += 14.0

        if len((description or "").split()) < 25:
            indicators.append({
                "code": "THIN_DESCRIPTION",
                "label": "Minimal Role Details",
                "severity": "low",
                "reason": "Very short description lacks concrete responsibilities or tech stack.",
                "evidence": f"Word count: {len((description or '').split())}",
            })
            evidence_used.append("Low description detail")
            penalty += 10.0

        sal_nums = [int(n.replace(",", "")) for n in re.findall(r"\b\d[\d,]{3,}\b", salary_range or "")]
        if ("intern" in (title or "").lower()) and any(n >= 150000 for n in sal_nums) and "year" not in (salary_range or "").lower() and "lpa" not in (salary_range or "").lower():
            indicators.append({
                "code": "SALARY_ANOMALY",
                "label": "Unusually High Internship Stipend Claim",
                "severity": "medium",
                "reason": "Listed stipend appears unusually high for an internship; verify currency and period.",
                "evidence": salary_range,
            })
            evidence_used.append(f"Salary string: {salary_range}")
            penalty += 12.0

        # 4. Duplicate check across existing DB jobs
        if title and company:
            dups = (
                await db.execute(select(Job).where(Job.title.ilike(title.strip()), Job.company.ilike(company.strip())))
            ).scalars().all()
            if len(dups) > 1:
                indicators.append({
                    "code": "DUPLICATE_LISTING",
                    "label": "Duplicate Listing Detected",
                    "severity": "low",
                    "reason": f"Found {len(dups)} similar entries for this role & company in your workspace.",
                    "evidence": f"{len(dups)} matching DB records",
                })
                evidence_used.append("Duplicate job signature in local database")
                penalty += 6.0

        trust_score = max(10.0, round(96.0 - penalty, 1))
        risk_level = "Low" if trust_score >= 75 else "Moderate" if trust_score >= 50 else "Elevated"
        confidence = "High" if len(description or "") >= 120 and apply_url else "Medium" if description else "Low"

        precautions = [
            "Verify the job opening directly on the company's official careers page or LinkedIn.",
            "Never pay registration, training, or equipment deposits for an interview or offer.",
            "Do not share government IDs, bank details, or OTPs prior to verified formal onboarding.",
        ]
        if risk_level != "Low":
            precautions.insert(0, "Inspect flagged risk indicators carefully and confirm recruiter email domain matches the official company website.")

        # Optional Gemini refinement (strictly instructed never to accuse of fraud)
        is_live = False
        if ai_service.client and description:
            fallback = {"extra_precaution": precautions[0]}
            parsed, is_live = await ai_service.generate_json(
                "You are a Job Trust Analysis Agent. Summarize credibility risks objectively based ONLY on provided indicators. NEVER label a company fraudulent without definitive proof.",
                f"Title: {title}\nCompany: {company}\nIndicators: {indicators}\nReturn JSON: {{extra_precaution: string}}",
                fallback,
            )
            if parsed.get("extra_precaution") and parsed["extra_precaution"] not in precautions:
                precautions.append(str(parsed["extra_precaution"]))

        disclaimer = (
            "Advisory credibility check based solely on listing text, URL structure, and metadata. "
            "Risk flags highlight verification steps to take and are not an accusation of fraud."
        )

        report = JobTrustReport(
            user_id=user_id,
            job_id=job.id if job else None,
            title=title or "Untitled Role",
            company=company or "Unspecified",
            apply_url=apply_url or "",
            trust_score=trust_score,
            risk_level=risk_level,
            confidence_level=confidence,
            risk_indicators=indicators,
            evidence_used=evidence_used or ["Standard metadata inspection completed with no anomalies."],
            precautions=precautions,
            disclaimer=disclaimer,
        )
        db.add(report)
        await db.commit()
        await db.refresh(report)

        await self.log_execution(
            db, user_id, "trust-scan",
            f"Analyze trust & risk for '{report.title}'",
            "SUCCESS" if is_live else "FALLBACK",
            t0, f"Company: {report.company}", f"Trust: {trust_score}/100 ({risk_level})",
        )

        return {
            "id": report.id,
            "job_id": report.job_id,
            "title": report.title,
            "company": report.company,
            "apply_url": report.apply_url,
            "trust_score": report.trust_score,
            "risk_level": report.risk_level,
            "confidence_level": report.confidence_level,
            "risk_indicators": report.risk_indicators,
            "evidence_used": report.evidence_used,
            "precautions": report.precautions,
            "disclaimer": report.disclaimer,
            "created_at": report.created_at.isoformat(),
        }
