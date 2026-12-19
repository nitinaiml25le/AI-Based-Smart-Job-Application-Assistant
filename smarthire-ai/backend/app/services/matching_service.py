from typing import Any, Dict, List


def compute_transparent_match(
    student_skills: List[str],
    preferred_locations: List[str],
    experience_level: str,
    degree: str,
    required_skills: List[str],
    preferred_skills: List[str],
    job_location: str,
    job_type: str,
) -> Dict[str, Any]:
    norm_student = {s.strip().lower(): s.strip() for s in student_skills if s.strip()}
    norm_req = [s.strip() for s in required_skills if s.strip()]
    norm_pref = [s.strip() for s in preferred_skills if s.strip()]

    matching = []
    partial = []
    missing = []

    for req in norm_req:
        rl = req.lower()
        if rl in norm_student:
            matching.append(req)
        elif any(rl in sk or sk in rl for sk in norm_student):
            partial.append(req)
        else:
            missing.append(req)

    for pref in norm_pref:
        pl = pref.lower()
        if pl in norm_student and pref not in matching:
            matching.append(pref)
        elif pl not in norm_student and pref not in missing and pref not in partial:
            partial.append(pref)

    total_req = max(len(norm_req), 1)
    req_hits = sum(1 for r in norm_req if r in matching) + 0.5 * sum(1 for r in norm_req if r in partial)
    skills_score = min(100.0, round((req_hits / total_req) * 100.0, 1))

    education_score = 90.0 if degree else 70.0

    if job_type.lower() in ("internship", "fresher") and experience_level.lower() in ("fresher", "student", "0-1 years"):
        experience_score = 95.0
    else:
        experience_score = 75.0

    loc_lower = job_location.lower()
    if "remote" in loc_lower or not preferred_locations or any(p.lower() in loc_lower for p in preferred_locations):
        location_score = 100.0
    else:
        location_score = 60.0

    overall = round(
        0.60 * skills_score + 0.15 * education_score + 0.15 * experience_score + 0.10 * location_score,
        1,
    )

    explanation = (
        f"Overall {overall}% match: Matched {len(matching)} skills ({', '.join(matching[:4]) or 'none'}), "
        f"{len(partial)} partial/adjacent skills, and {len(missing)} missing core skills "
        f"({', '.join(missing[:3]) or 'none'})."
    )

    return {
        "compatibility_score": overall,
        "skills_score": skills_score,
        "education_score": education_score,
        "experience_score": experience_score,
        "location_score": location_score,
        "matching_skills": matching,
        "partial_skills": partial,
        "missing_skills": missing,
        "explanation": explanation,
    }


def compute_placement_readiness(
    skill_count: int,
    has_resume: bool,
    ats_score: float,
    project_count: int,
    cert_count: int,
    avg_interview_score: float,
    avg_job_compatibility: float,
) -> Dict[str, Any]:
    tech_pts = min(25.0, skill_count * 2.5)
    resume_pts = round((ats_score / 100.0) * 20.0, 1) if has_resume else 5.0
    project_pts = min(20.0, project_count * 7.0)
    cert_pts = min(10.0, cert_count * 5.0)
    interview_pts = round((avg_interview_score / 100.0) * 15.0, 1) if avg_interview_score > 0 else 6.0
    match_pts = round((avg_job_compatibility / 100.0) * 10.0, 1) if avg_job_compatibility > 0 else 5.0

    total = round(min(100.0, tech_pts + resume_pts + project_pts + cert_pts + interview_pts + match_pts), 1)
    return {
        "total_score": total,
        "breakdown": {
            "technical_skills_25": tech_pts,
            "resume_quality_20": resume_pts,
            "projects_20": project_pts,
            "certifications_10": cert_pts,
            "interview_practice_15": interview_pts,
            "market_compatibility_10": match_pts,
        },
        "note": "Calculated from profile completeness, ATS score, projects, mock interviews, and job match averages.",
    }
