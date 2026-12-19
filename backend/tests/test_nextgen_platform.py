"""Comprehensive tests covering existing workflows + all 8 new Career Intelligence features."""
from io import BytesIO
from tests.conftest import register_and_auth


def _minimal_pdf_bytes(text: str) -> bytes:
    """Create a valid minimal text PDF using ReportLab or pure PDF stream so pypdf parses it cleanly."""
    # Simple valid single-page PDF 1.4 with readable text stream
    safe = text.replace("(", "[").replace(")", "]").replace("\n", " ")
    stream = f"BT /F1 12 Tf 50 720 Td ({safe}) Tj ET".encode("latin-1", errors="ignore")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream)} >> stream\n".encode() + stream + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    out = BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = []
    for o in objs:
        offsets.append(out.tell())
        out.write(o)
    xref_pos = out.tell()
    out.write(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode())
    for off in offsets:
        out.write(f"{off:010d} 00000 n \n".encode())
    out.write(f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF".encode())
    return out.getvalue()


def test_auth_profile_jobs_resume_and_tracker(client):
    assert client.get("/api/health").status_code == 200
    headers = register_and_auth(client, "core@college.edu", "Aarav Verma")

    # Profile update
    upd = client.put(
        "/api/profile",
        headers=headers,
        json={
            "college": "BMSCE",
            "degree": "B.E.",
            "branch": "CSE",
            "programming_languages": ["Python", "SQL"],
            "technical_skills": ["Python", "FastAPI", "React", "SQL", "Docker"],
            "projects": [{"title": "SmartRAG", "description": "Built RAG assistant with Python and FastAPI", "tech_stack": ["Python", "FastAPI"]}],
            "certifications": ["AWS Cloud Practitioner"],
            "preferred_roles": ["AI / Machine Learning Intern"],
            "preferred_locations": ["Bengaluru", "Remote"],
        },
    )
    assert upd.status_code == 200

    # Job Search & JD Analysis
    jobs_res = client.post("/api/jobs/search", headers=headers, json={"keywords": "AI", "location": "", "job_type": ""})
    assert jobs_res.status_code == 200
    matches = jobs_res.json()["matches"]
    assert len(matches) >= 1
    job_id = matches[0]["job_id"]
    assert client.get(f"/api/jobs/{job_id}/analysis", headers=headers).status_code == 200

    # PDF upload & validation
    bad_pdf = client.post("/api/resume/upload", headers=headers, files={"file": ("bad.pdf", b"FAKE", "application/pdf")})
    assert bad_pdf.status_code == 400

    pdf_bytes = _minimal_pdf_bytes("Aarav Verma Education Projects Python FastAPI React SQL Git 40% latency reduction")
    good_pdf = client.post(
        "/api/resume/upload",
        headers=headers,
        files={"file": ("aarav.pdf", pdf_bytes, "application/pdf")},
        data={"target_jd": "Looking for Python FastAPI SQL engineer"},
    )
    assert good_pdf.status_code == 200
    assert good_pdf.json()["ats_score"] > 0

    # Application tracker
    app_res = client.post("/api/applications", headers=headers, json={"job_id": job_id, "company_name": "NeuralStack", "job_title": "AI Intern", "status": "Saved"})
    assert app_res.status_code == 200
    app_id = app_res.json()["id"]
    assert client.patch(f"/api/applications/{app_id}", headers=headers, json={"status": "Applied"}).status_code == 200


def test_skill_evidence_graph_and_adaptive_lab(client):
    headers = register_and_auth(client, "evidence@college.edu", "Diya Nair")
    client.put(
        "/api/profile",
        headers=headers,
        json={
            "technical_skills": ["Python", "Docker", "SQL"],
            "projects": [{"title": "API Gateway", "description": "Python FastAPI service", "tech_stack": ["Python"]}],
        },
    )

    # Feature 1: Evidence Graph (Docker is claimed-only; Python is documented via project)
    g1 = client.get("/api/evidence/graph", headers=headers)
    assert g1.status_code == 200
    nodes = {n["skill_name"]: n for n in g1.json()["nodes"]}
    assert nodes["Python"]["status"] == "documented"
    assert nodes["Docker"]["status"] == "claimed"

    # Link GitHub URL to Docker -> upgrades to documented
    g2 = client.post("/api/evidence/github", headers=headers, json={"skill_name": "Docker", "github_url": "https://github.com/diya/docker-demo"})
    assert g2.status_code == 200
    nodes2 = {n["skill_name"]: n for n in g2.json()["nodes"]}
    assert nodes2["Docker"]["status"] == "documented"

    # Invalid URL rejected
    bad_gh = client.post("/api/evidence/github", headers=headers, json={"skill_name": "Docker", "github_url": "https://evil.example.com/foo"})
    assert bad_gh.status_code == 400

    # Upload project doc (.md)
    doc_up = client.post(
        "/api/evidence/upload-doc",
        headers=headers,
        data={"skill_name": "SQL"},
        files={"file": ("notes.md", b"# SQL Indexing\nCreated B-tree composite indexes for fast joins.", "text/markdown")},
    )
    assert doc_up.status_code == 200

    # Practical challenge & submit
    ch = client.post("/api/evidence/challenge", headers=headers, json={"skill_name": "Python"})
    assert ch.status_code == 200
    sub = client.post(
        "/api/evidence/challenge/submit",
        headers=headers,
        json={
            "skill_name": "Python",
            "submission_text": "Implemented async FastAPI endpoint in Python with Pydantic schema validation, SQL index optimization, LRU cache, error handling, and pytest unit tests for edge cases.",
        },
    )
    assert sub.status_code == 200
    assert sub.json()["evaluation"]["score"] >= 60

    # Feature 3: Adaptive Skill Verification Lab (3 questions + difficulty escalation)
    start = client.post("/api/assessment/start", headers=headers, json={"skill_name": "Python", "domain": "Programming", "initial_difficulty": "Beginner"})
    assert start.status_code == 200
    sess_id = start.json()["id"]
    for idx in range(3):
        ans = client.post(
            "/api/assessment/submit",
            headers=headers,
            json={
                "session_id": sess_id,
                "question_index": idx,
                "submission_text": "Use a hash set for O(n) lookup iteration, async await non-blocking connection pool with timeout, and hashmap plus doubly linked list for O(1) LRU eviction and TTL.",
            },
        )
        assert ans.status_code == 200
    assert ans.json()["status"] == "completed"
    assert len(client.get("/api/assessment/history", headers=headers).json()["sessions"]) == 1


def test_job_trust_simulator_recruiter_interview_market_sprints(client):
    headers = register_and_auth(client, "nextgen@college.edu", "Rohan Kulkarni")
    pdf_bytes = _minimal_pdf_bytes("Rohan Kulkarni Education Technical Skills Python SQL React Git Projects Built ML classifier 92% accuracy github.com/rohan")
    client.post("/api/resume/upload", headers=headers, files={"file": ("rohan.pdf", pdf_bytes, "application/pdf")})
    client.post("/api/jobs/search", headers=headers, json={"keywords": "AI", "location": "", "job_type": ""})

    # Feature 2: Job Trust & Risk Analyzer
    risky = client.post(
        "/api/trust/analyze",
        headers=headers,
        json={
            "title": "Urgent Remote Intern",
            "company": "Confidential",
            "salary_range": "200000",
            "apply_url": "http://bit.ly/fake-apply",
            "description": "Pay registration fee Rs 1500 and message on WhatsApp only with Aadhaar copy.",
        },
    )
    assert risky.status_code == 200
    assert risky.json()["risk_level"] in {"Moderate", "Elevated"}
    assert len(risky.json()["risk_indicators"]) >= 3
    assert len(client.get("/api/trust/reports", headers=headers).json()["reports"]) >= 1

    # Feature 4: Career Twin & What-If Simulator
    sim = client.post(
        "/api/simulator/run",
        headers=headers,
        json={
            "scenario_name": "Learn PyTorch & 2 ML Projects",
            "target_role": "AI / Machine Learning Engineer",
            "horizon_days": 60,
            "added_skills": ["PyTorch", "Machine Learning", "Docker"],
            "added_projects_count": 2,
            "dsa_boost": True,
        },
    )
    assert sim.status_code == 200
    assert sim.json()["simulated_role_match"] >= sim.json()["baseline_role_match"]
    assert "not" in sim.json()["disclaimer"].lower()

    # Feature 5: Recruiter Perspective Simulator
    rec = client.post("/api/recruiter/simulate", headers=headers, json={"target_role": "AI / Machine Learning Engineer"})
    assert rec.status_code == 200
    assert "ats_screening" in rec.json()["perspectives"]
    assert "hiring_manager" in rec.json()["perspectives"]

    # Feature 6: Adaptive Interview Intelligence + Follow-up + History
    iv = client.post("/api/interview/generate", headers=headers, json={"role_title": "Backend Engineer"})
    assert iv.status_code == 200
    q_id = iv.json()["questions"][0]["id"]
    ev = client.post("/api/interview/evaluate", headers=headers, json={"question_id": q_id, "user_answer": "Use stateless JWT auth, database indexing on foreign keys, schema validation, and Redis caching for hot reads."})
    assert ev.status_code == 200 and ev.json()["communication_score"] > 0
    fu = client.post("/api/interview/follow-up", headers=headers, json={"question_id": q_id, "previous_answer": "Use stateless JWT auth and database indexing."})
    assert fu.status_code == 200 and fu.json()["is_follow_up"] is True
    assert client.get("/api/interview/history", headers=headers).json()["summary"]["total_responses"] >= 1

    # Feature 7: Job Market Intelligence Radar
    radar = client.get("/api/market/radar", headers=headers)
    assert radar.status_code == 200
    assert radar.json()["jobs_analyzed"] >= 1
    assert "limitations" in radar.json()

    # Feature 8: Autonomous Learning Sprint Planner + Recalibration
    sp = client.post("/api/sprints", headers=headers, json={"target_role": "AI / Machine Learning Engineer", "duration_days": 7})
    assert sp.status_code == 200
    sp_id = sp.json()["id"]
    task_id = sp.json()["tasks"][0]["id"]
    tog = client.patch(f"/api/sprints/tasks/{task_id}", headers=headers, json={"is_completed": True})
    assert tog.status_code == 200 and tog.json()["completed_tasks"] == 1
    recal = client.post(f"/api/sprints/{sp_id}/recalibrate", headers=headers)
    assert recal.status_code == 200 and recal.json()["recalibrated_count"] == 1

    # Dashboard Intelligence & Orchestrator Full Suite
    suite = client.post("/api/agents/workflow", headers=headers, json={"workflow_type": "full_employability_suite"})
    assert suite.status_code == 200
    dash = client.get("/api/agents/dashboard-summary", headers=headers)
    assert dash.status_code == 200
    assert "intelligence" in dash.json()
    assert "verified_skill_score" in dash.json()["intelligence"]
