"""Skill Evidence Verification Agent: distinguishes claimed, documented, tested, and verified skills."""
import re
import time
from typing import Any, Dict, List
from urllib.parse import urlparse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import BaseAgent
from app.models import (
    Resume,
    Skill,
    SkillAssessmentSession,
    SkillEvidence,
    SkillEvidenceHistory,
    StudentProfile,
)
from app.services.ai_service import ai_service
from app.services.resume_parser import deterministic_skill_scan


def _classify_status(sources: List[Dict[str, Any]], has_github: bool, has_doc: bool, best_test_score: float) -> tuple[str, float]:
    """
    Strictly distinguish:
    - claimed: only appears in profile skill list or resume keyword scan without project/doc/test proof
    - documented: linked to concrete project description, certification, GitHub URL, or uploaded project documentation
    - tested: passed an adaptive assessment or practical verification challenge (>= 60%)
    - verified: both documented AND tested (>= 65%), or strong multi-evidence + high practical score (>= 75%)
    """
    doc_sources = [s for s in sources if s.get("type") in {"project", "certification", "github", "project_doc"}]
    has_documentation = bool(doc_sources or has_github or has_doc)
    passed_test = best_test_score >= 60.0

    if has_documentation and best_test_score >= 65.0:
        score = min(98.0, round(65.0 + len(doc_sources) * 5.0 + (best_test_score - 65.0) * 0.6, 1))
        return "verified", score
    if best_test_score >= 80.0:
        return "verified", min(92.0, round(best_test_score, 1))
    if passed_test:
        return "tested", min(78.0, round(50.0 + best_test_score * 0.3, 1))
    if has_documentation:
        score = min(64.0, round(38.0 + len(doc_sources) * 8.0 + (10.0 if has_github else 0.0) + (10.0 if has_doc else 0.0), 1))
        return "documented", score
    return "claimed", 20.0


class SkillEvidenceVerificationAgent(BaseAgent):
    name = "SkillEvidenceVerificationAgent"

    async def sync_and_build_graph(self, user_id: int, workflow_id: str, db: AsyncSession) -> Dict[str, Any]:
        t0 = time.perf_counter()
        prof = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == user_id))).scalar_one_or_none()
        skills = (await db.execute(select(Skill).where(Skill.user_id == user_id))).scalars().all()
        resumes = (await db.execute(select(Resume).where(Resume.user_id == user_id).order_by(Resume.created_at.desc()))).scalars().all()
        assessments = (
            await db.execute(select(SkillAssessmentSession).where(SkillAssessmentSession.user_id == user_id))
        ).scalars().all()

        # Collect candidate skills from profile, skills table, projects, and resumes
        skill_sources: Dict[str, List[Dict[str, Any]]] = {}

        def add_src(skill_label: str, src: Dict[str, Any]):
            key = skill_label.strip()
            if not key:
                return
            # Case-insensitive merge
            existing_key = next((k for k in skill_sources if k.lower() == key.lower()), key)
            skill_sources.setdefault(existing_key, [])
            if not any(x.get("type") == src.get("type") and x.get("title") == src.get("title") for x in skill_sources[existing_key]):
                skill_sources[existing_key].append(src)

        for s in skills:
            add_src(s.name, {"type": "profile_claim", "title": "Student Profile Skill List", "snippet": f"Proficiency: {s.proficiency}"})

        if prof:
            for lang in (prof.programming_languages or []):
                add_src(lang, {"type": "profile_claim", "title": "Programming Languages", "snippet": "Listed in profile"})

            for proj in (prof.projects or []):
                p_title = proj.get("title", "Student Project")
                p_desc = proj.get("description", "")
                stack = list(proj.get("tech_stack") or []) + deterministic_skill_scan(f"{p_title} {p_desc}")
                for sk in stack:
                    add_src(sk, {"type": "project", "title": f"Project: {p_title}", "snippet": p_desc[:140]})

            for cert in (prof.certifications or []):
                cert_str = str(cert)
                matched = deterministic_skill_scan(cert_str)
                for sk in matched:
                    add_src(sk, {"type": "certification", "title": f"Certification: {cert_str}", "snippet": cert_str})

        for r in resumes[:2]:
            for sk in (r.parsed_data or {}).get("extracted_skills", []) or deterministic_skill_scan(r.raw_text):
                add_src(sk, {"type": "resume_mention", "title": f"Resume: {r.filename}", "snippet": "Mentioned in resume (requires project/test proof)"})

        # Existing evidence records (keep GitHub links, uploaded docs, challenge scores)
        existing_rows = (
            await db.execute(select(SkillEvidence).where(SkillEvidence.user_id == user_id))
        ).scalars().all()
        by_name = {row.skill_name.lower(): row for row in existing_rows}

        # Best assessment scores per skill
        best_test_by_skill: Dict[str, float] = {}
        for sess in assessments:
            k = sess.skill_name.lower()
            best_test_by_skill[k] = max(best_test_by_skill.get(k, 0.0), float(sess.overall_score or 0.0))

        nodes: List[Dict[str, Any]] = []
        edges: List[Dict[str, Any]] = []

        for sk_name, srcs in skill_sources.items():
            row = by_name.get(sk_name.lower())
            if not row:
                row = SkillEvidence(user_id=user_id, skill_name=sk_name)
                db.add(row)

            # Merge persistent manual evidence (github_links, uploaded_docs, challenge)
            github_links = list(row.github_links or [])
            uploaded_docs = list(row.uploaded_docs or [])
            challenge = dict(row.practical_challenge or {})
            merged_srcs = list(srcs)
            for gh in github_links:
                merged_srcs.append({"type": "github", "title": "GitHub Repository", "url": gh, "snippet": gh})
            for doc in uploaded_docs:
                merged_srcs.append({"type": "project_doc", "title": f"Doc: {doc.get('filename')}", "snippet": doc.get("summary", "")[:120]})

            best_score = max(best_test_by_skill.get(sk_name.lower(), 0.0), float(challenge.get("submission_score", 0.0)))
            status, conf = _classify_status(merged_srcs, bool(github_links), bool(uploaded_docs), best_score)

            prev_status = row.verification_status
            row.evidence_sources = merged_srcs
            row.verification_status = status
            row.confidence_score = conf

            if prev_status != status or prev_status is None:
                db.add(SkillEvidenceHistory(
                    user_id=user_id,
                    skill_name=sk_name,
                    status_snapshot=status,
                    confidence_score=conf,
                    note=f"Evidence sync updated status to {status}",
                ))

            nodes.append({
                "id": f"skill:{sk_name}",
                "skill_name": sk_name,
                "status": status,
                "confidence_score": conf,
                "evidence_count": len([s for s in merged_srcs if s["type"] not in {"profile_claim", "resume_mention"}]),
                "sources": merged_srcs,
                "github_links": github_links,
                "uploaded_docs": uploaded_docs,
                "practical_challenge": challenge,
            })

            for s in merged_srcs:
                edges.append({
                    "from": f"skill:{sk_name}",
                    "to": s["title"],
                    "evidence_type": s["type"],
                })

        await db.commit()

        claimed_only = [n["skill_name"] for n in nodes if n["status"] == "claimed"]
        documented = [n["skill_name"] for n in nodes if n["status"] == "documented"]
        tested = [n["skill_name"] for n in nodes if n["status"] == "tested"]
        verified = [n["skill_name"] for n in nodes if n["status"] == "verified"]

        total = max(len(nodes), 1)
        verified_skill_score = round((len(verified) * 1.0 + len(tested) * 0.7 + len(documented) * 0.4) / total * 100.0, 1)

        history_rows = (
            await db.execute(
                select(SkillEvidenceHistory)
                .where(SkillEvidenceHistory.user_id == user_id)
                .order_by(SkillEvidenceHistory.recorded_at.desc())
                .limit(25)
            )
        ).scalars().all()

        await self.log_execution(
            db, user_id, workflow_id,
            "Build Skill Evidence Intelligence Graph",
            "SUCCESS",
            t0,
            f"Skills analyzed: {len(nodes)}",
            f"Verified: {len(verified)}, Tested: {len(tested)}, Documented: {len(documented)}, Claimed-only: {len(claimed_only)}",
        )

        return {
            "summary": {
                "total_skills": len(nodes),
                "claimed_count": len(claimed_only),
                "documented_count": len(documented),
                "tested_count": len(tested),
                "verified_count": len(verified),
                "verified_skill_score": verified_skill_score,
                "claimed_without_evidence": claimed_only,
            },
            "nodes": nodes,
            "edges": edges,
            "history": [
                {
                    "id": h.id,
                    "skill_name": h.skill_name,
                    "status": h.status_snapshot,
                    "confidence_score": h.confidence_score,
                    "note": h.note,
                    "recorded_at": h.recorded_at.isoformat(),
                }
                for h in history_rows
            ],
        }

    async def attach_github_evidence(self, user_id: int, skill_name: str, github_url: str, note: str, db: AsyncSession) -> Dict[str, Any]:
        parsed = urlparse(github_url.strip())
        if parsed.scheme not in {"http", "https"} or "github.com" not in parsed.netloc.lower():
            raise ValueError("Please enter a valid https://github.com/... repository URL.")

        row = (
            await db.execute(select(SkillEvidence).where(SkillEvidence.user_id == user_id, SkillEvidence.skill_name.ilike(skill_name.strip())))
        ).scalar_one_or_none()
        if not row:
            row = SkillEvidence(user_id=user_id, skill_name=skill_name.strip())
            db.add(row)

        links = list(row.github_links or [])
        if github_url.strip() not in links:
            links.append(github_url.strip())
        row.github_links = links
        await db.commit()
        return await self.sync_and_build_graph(user_id, "evidence-github", db)

    async def generate_practical_challenge(self, user_id: int, skill_name: str, db: AsyncSession) -> Dict[str, Any]:
        t0 = time.perf_counter()
        fallback = {
            "prompt": (
                f"Practical Verification Task for {skill_name}: Describe a concrete real-world problem you solved "
                f"(or would solve) using {skill_name}. Include: (1) architecture or core algorithm/commands used, "
                "(2) one edge case or failure mode you handled, and (3) how you verified correctness."
            ),
            "criteria": [
                f"Accurate technical terminology specific to {skill_name}",
                "Concrete implementation steps or code/query logic",
                "Edge-case handling and verification strategy",
            ],
        }
        parsed, is_live = await ai_service.generate_json(
            "You are a Skill Evidence Verification Agent. Design one concise practical verification challenge to prove real hands-on skill competence.",
            f"Skill: {skill_name}. Return JSON with keys: prompt (string), criteria (list of 3 strings).",
            fallback,
        )

        row = (
            await db.execute(select(SkillEvidence).where(SkillEvidence.user_id == user_id, SkillEvidence.skill_name.ilike(skill_name.strip())))
        ).scalar_one_or_none()
        if not row:
            row = SkillEvidence(user_id=user_id, skill_name=skill_name.strip())
            db.add(row)

        challenge = {
            "prompt": parsed.get("prompt", fallback["prompt"]),
            "criteria": parsed.get("criteria", fallback["criteria"]),
            "completed": False,
            "submission_score": float((row.practical_challenge or {}).get("submission_score", 0.0)),
        }
        row.practical_challenge = challenge
        await db.commit()

        await self.log_execution(
            db, user_id, "evidence-challenge",
            f"Generate practical challenge for {skill_name}",
            "SUCCESS" if is_live else "FALLBACK",
            t0, skill_name, "Challenge created",
        )
        return {"skill_name": row.skill_name, "challenge": challenge, "is_live_ai": is_live}

    async def evaluate_challenge(self, user_id: int, skill_name: str, submission_text: str, db: AsyncSession) -> Dict[str, Any]:
        t0 = time.perf_counter()
        row = (
            await db.execute(select(SkillEvidence).where(SkillEvidence.user_id == user_id, SkillEvidence.skill_name.ilike(skill_name.strip())))
        ).scalar_one_or_none()
        challenge = dict((row.practical_challenge if row else None) or {})
        criteria = challenge.get("criteria", ["Technical accuracy", "Edge-case handling", "Testing/verification"])

        words = len(submission_text.split())
        skill_hit = skill_name.lower() in submission_text.lower()
        tech_markers = sum(1 for k in ["api", "query", "index", "test", "error", "async", "model", "complexity", "edge", "cache", "function", "schema"] if k in submission_text.lower())
        base_score = min(94.0, round(35.0 + min(30.0, words * 0.6) + (12.0 if skill_hit else 0.0) + min(18.0, tech_markers * 4.0), 1))

        fallback = {
            "score": base_score,
            "passed": base_score >= 60.0,
            "feedback": (
                f"Submission evaluated ({words} words, {tech_markers} engineering markers). "
                + ("Demonstrates practical applied understanding." if base_score >= 60 else "Add concrete code/query steps, edge cases, and testing details.")
            ),
        }
        parsed, is_live = await ai_service.generate_json(
            "You are a Skill Evidence Verification Agent. Grade this practical skill proof honestly from 0 to 100.",
            f"Skill: {skill_name}\nCriteria: {criteria}\nChallenge: {challenge.get('prompt', '')}\nSubmission:\n{submission_text[:4000]}\nReturn JSON: {{score: number, passed: boolean, feedback: string}}",
            fallback,
        )

        score = float(min(100.0, max(0.0, parsed.get("score", base_score))))
        passed = bool(parsed.get("passed", score >= 60.0))

        if not row:
            row = SkillEvidence(user_id=user_id, skill_name=skill_name.strip())
            db.add(row)

        challenge["completed"] = passed
        challenge["submission_score"] = max(float(challenge.get("submission_score", 0.0)), score)
        challenge["last_feedback"] = str(parsed.get("feedback", fallback["feedback"]))
        row.practical_challenge = challenge
        await db.commit()

        await self.log_execution(
            db, user_id, "evidence-eval",
            f"Evaluate practical proof for {skill_name}",
            "SUCCESS" if is_live else "FALLBACK",
            t0, f"{words} words", f"Score: {score}/100 (passed={passed})",
        )
        graph = await self.sync_and_build_graph(user_id, "evidence-sync", db)
        return {"evaluation": {"score": score, "passed": passed, "feedback": challenge["last_feedback"]}, "graph": graph, "is_live_ai": is_live}
