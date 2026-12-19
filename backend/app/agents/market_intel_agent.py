"""Market Intelligence Agent: analyzes ONLY actual stored job listings with honest source disclosure."""
from collections import Counter, defaultdict
import time
from typing import Any, Dict, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import BaseAgent
from app.models import Job, JobRequirement, MarketSnapshot, Skill
from app.services.resume_parser import deterministic_skill_scan


class MarketIntelligenceAgent(BaseAgent):
    name = "MarketIntelligenceAgent"

    async def analyze_market(self, user_id: int, db: AsyncSession) -> Dict[str, Any]:
        t0 = time.perf_counter()
        jobs = (await db.execute(select(Job).order_by(Job.created_at.desc()))).scalars().all()
        reqs = (await db.execute(select(JobRequirement))).scalars().all()
        req_by_job = {r.job_id: r for r in reqs}
        user_skills = {s.name.lower() for s in (await db.execute(select(Skill).where(Skill.user_id == user_id))).scalars().all()}

        total_jobs = len(jobs)
        skill_counter: Counter = Counter()
        pref_counter: Counter = Counter()
        by_company: Dict[str, Dict[str, Any]] = {}
        by_role_type: Dict[str, Counter] = defaultdict(Counter)
        sources_seen: Counter = Counter()
        dates_seen: List[str] = []

        for j in jobs:
            sources_seen[j.source_provider or ("Demo" if j.is_demo else "External")] += 1
            if j.created_at:
                dates_seen.append(j.created_at.date().isoformat())

            r = req_by_job.get(j.id)
            req_skills = list(r.required_skills or []) if r else deterministic_skill_scan(j.description)
            pref_skills = list(r.preferred_skills or []) if r else []

            for sk in req_skills:
                skill_counter[sk] += 1
                by_role_type[j.job_type or "Full-time"][sk] += 1
            for sk in pref_skills:
                pref_counter[sk] += 1
                if sk not in req_skills:
                    by_role_type[j.job_type or "Full-time"][sk] += 1

            comp_entry = by_company.setdefault(j.company, {"company": j.company, "roles": [], "required_skills": set()})
            comp_entry["roles"].append(j.title)
            comp_entry["required_skills"].update(req_skills)

        top_skills = [
            {
                "skill": sk,
                "count": cnt,
                "percentage": round(cnt / max(total_jobs, 1) * 100.0, 1),
                "user_has": sk.lower() in user_skills,
            }
            for sk, cnt in skill_counter.most_common(12)
        ]

        # Emerging skills = high-frequency preferred/adjacent skills not yet saturated in baseline
        emerging = [
            {"skill": sk, "mentions": cnt}
            for sk, cnt in pref_counter.most_common(6)
        ]

        company_comparisons = [
            {
                "company": c["company"],
                "roles_count": len(c["roles"]),
                "sample_roles": c["roles"][:2],
                "required_skills": sorted(c["required_skills"])[:8],
            }
            for c in list(by_company.values())[:8]
        ]

        role_trends = [
            {
                "job_type": jt,
                "top_skills": [{"skill": sk, "count": cnt} for sk, cnt in ctr.most_common(5)],
            }
            for jt, ctr in by_role_type.items()
        ]

        missing_market_skills = [s["skill"] for s in top_skills if not s["user_has"]][:4]
        recommendations = [
            f"Learn {sk} — requested in {next((t['percentage'] for t in top_skills if t['skill'] == sk), 0)}% of analyzed listings."
            for sk in missing_market_skills
        ] or ["Your current skills align well with the most frequent requirements in stored job listings."]

        data_sources = [
            {"provider": prov, "listings_count": cnt}
            for prov, cnt in sources_seen.items()
        ]
        date_range = f"{min(dates_seen)} to {max(dates_seen)}" if dates_seen else "No listings stored yet"
        limitations = (
            f"Insights are aggregated strictly from {total_jobs} stored job listing(s) collected on {date_range}. "
            "No external or fabricated macro-market statistics are used. Run Smart Job Search with Adzuna/JSearch keys configured to broaden live market coverage."
        )

        # Compare against previous MarketSnapshot for historical delta if one exists
        prev_snap = (
            await db.execute(
                select(MarketSnapshot).where(MarketSnapshot.user_id == user_id).order_by(MarketSnapshot.created_at.desc())
            )
        ).scalars().first()
        prev_counts = {s["skill"]: s["count"] for s in (prev_snap.top_skills or [])} if prev_snap else {}
        for s in top_skills:
            s["delta_since_last"] = s["count"] - prev_counts.get(s["skill"], 0) if prev_snap else 0

        snap = MarketSnapshot(
            user_id=user_id,
            jobs_analyzed=total_jobs,
            top_skills=top_skills,
            emerging_skills=emerging,
            company_comparisons=company_comparisons,
            role_trends=role_trends,
            recommendations=recommendations,
            data_sources=data_sources,
            limitations=limitations,
        )
        db.add(snap)
        await db.commit()
        await db.refresh(snap)

        await self.log_execution(
            db, user_id, f"market-{snap.id}",
            "Aggregate Job Market Intelligence Radar",
            "SUCCESS", t0, f"Jobs stored: {total_jobs}", f"Top skill: {top_skills[0]['skill'] if top_skills else 'None'}",
        )

        return {
            "id": snap.id,
            "jobs_analyzed": snap.jobs_analyzed,
            "top_skills": snap.top_skills,
            "emerging_skills": snap.emerging_skills,
            "company_comparisons": snap.company_comparisons,
            "role_trends": snap.role_trends,
            "recommendations": snap.recommendations,
            "data_sources": snap.data_sources,
            "collection_window": date_range,
            "limitations": snap.limitations,
            "created_at": snap.created_at.isoformat(),
        }
