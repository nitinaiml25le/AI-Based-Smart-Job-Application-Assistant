"""Adaptive Assessment & Practical Competency Arena Agent."""
import time
from typing import Any, Dict, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import BaseAgent
from app.models import SkillAssessmentAttempt, SkillAssessmentSession, SkillEvidence
from app.services.ai_service import ai_service
from app.services.code_sandbox import evaluate_python_submission, evaluate_sql_submission


DIFFICULTY_LADDER = ["Beginner", "Intermediate", "Advanced"]

ARENA_TRACKS: Dict[str, Dict[str, Any]] = {
    "python_code": {
        "domain": "Programming",
        "sandbox_supported": True,
        "execution_mode": "python_subprocess",
        "limitation_note": "Executed in an isolated `python -I -S` subprocess with 2.5s timeout and no network/filesystem writes.",
        "challenges": {
            "Beginner": {
                "prompt": "Write a Python function `find_duplicates(nums)` that returns a sorted list of elements appearing more than once in O(n) average time.",
                "function_name": "find_duplicates",
                "starter_code": "def find_duplicates(nums):\n    # Return sorted list of duplicates\n    pass\n",
                "test_cases": [
                    {"args": [[1, 2, 3, 2, 4, 1]], "expected": [1, 2]},
                    {"args": [[5, 6, 7]], "expected": []},
                ],
                "expected_concepts": ["set", "dict", "sorted", "return", "for"],
            },
            "Intermediate": {
                "prompt": "Write a Python function `group_by_key(records, key)` that groups a list of dicts into `{value: count}` while skipping items missing `key`.",
                "function_name": "group_by_key",
                "starter_code": "def group_by_key(records, key):\n    pass\n",
                "test_cases": [
                    {"args": [[{"role": "ml"}, {"role": "be"}, {"role": "ml"}, {}], "role"], "expected": {"ml": 2, "be": 1}},
                ],
                "expected_concepts": ["dict", "get", "in", "return", "for"],
            },
            "Advanced": {
                "prompt": "Write a Python function `merge_intervals(intervals)` that merges overlapping `[start, end]` pairs and returns the sorted merged list.",
                "function_name": "merge_intervals",
                "starter_code": "def merge_intervals(intervals):\n    pass\n",
                "test_cases": [
                    {"args": [[[1, 3], [2, 6], [8, 10], [9, 12]]], "expected": [[1, 6], [8, 12]]},
                    {"args": [[]], "expected": []},
                ],
                "expected_concepts": ["sort", "max", "append", "return", "intervals"],
            },
        },
    },
    "sql_query": {
        "domain": "Databases",
        "sandbox_supported": True,
        "execution_mode": "sqlite_memory",
        "limitation_note": "Read-only SELECT/WITH queries executed against an ephemeral in-memory SQLite table.",
        "challenges": {
            "Beginner": {
                "prompt": "Given table `applications(id, company, status, score)`, write a SQL SELECT query returning `(company, score)` for rows where `status = 'Interview'` ordered by `score DESC`.",
                "schema_sql": "CREATE TABLE applications(id INT, company TEXT, status TEXT, score INT);",
                "seed_sql": "INSERT INTO applications VALUES (1,'Acme','Applied',72),(2,'BetaAI','Interview',88),(3,'CloudX','Interview',94),(4,'Delta','Rejected',51);",
                "expected_rows": [["CloudX", 94], ["BetaAI", 88]],
                "starter_code": "SELECT company, score FROM applications WHERE status = 'Interview' ORDER BY score DESC;",
                "expected_concepts": ["select", "from", "where", "order by", "desc"],
            },
            "Intermediate": {
                "prompt": "Given `candidates(id, name)` and `assessments(candidate_id, score)`, write a SQL query returning `(name, ROUND(AVG(score), 1))` grouped by candidate where AVG(score) >= 75, ordered by name ASC.",
                "schema_sql": "CREATE TABLE candidates(id INT, name TEXT); CREATE TABLE assessments(candidate_id INT, score INT);",
                "seed_sql": "INSERT INTO candidates VALUES (1,'Asha'),(2,'Rohan'); INSERT INTO assessments VALUES (1,80),(1,90),(2,60),(2,70);",
                "expected_rows": [["Asha", 85.0]],
                "starter_code": "SELECT c.name, ROUND(AVG(a.score), 1) FROM candidates c JOIN assessments a ON c.id = a.candidate_id GROUP BY c.id, c.name HAVING AVG(a.score) >= 75 ORDER BY c.name ASC;",
                "expected_concepts": ["join", "group by", "having", "avg"],
            },
            "Advanced": {
                "prompt": "Given `applications(id, company, status, score)`, write a SQL query returning `(status, COUNT(*))` ordered by count DESC, status ASC.",
                "schema_sql": "CREATE TABLE applications(id INT, company TEXT, status TEXT, score INT);",
                "seed_sql": "INSERT INTO applications VALUES (1,'A','Applied',70),(2,'B','Applied',75),(3,'C','Interview',90);",
                "expected_rows": [["Applied", 2], ["Interview", 1]],
                "starter_code": "SELECT status, COUNT(*) FROM applications GROUP BY status ORDER BY COUNT(*) DESC, status ASC;",
                "expected_concepts": ["count", "group by", "order by"],
            },
        },
    },
    "debugging": {
        "domain": "Programming",
        "sandbox_supported": True,
        "execution_mode": "python_subprocess",
        "limitation_note": "Python debugging challenges run inside an isolated `python -I -S` subprocess.",
        "challenges": {
            "Beginner": {
                "prompt": "Fix the off-by-one and mutable-default bug in `running_totals(nums)` so `running_totals([2, 4, 6])` returns `[2, 6, 12]` cleanly across repeated calls.",
                "function_name": "running_totals",
                "starter_code": "def running_totals(nums, acc=[]):\n    # Buggy: mutates default list across calls\n    total = 0\n    for x in nums:\n        total += x\n        acc.append(total)\n    return acc\n",
                "test_cases": [
                    {"args": [[2, 4, 6]], "expected": [2, 6, 12]},
                    {"args": [[1, 1]], "expected": [1, 2]},
                ],
                "expected_concepts": ["def", "return", "for", "append"],
            },
            "Intermediate": {
                "prompt": "Fix `safe_ratio(a, b)` so it returns `round(a / b, 2)` and returns `0.0` when `b == 0` instead of raising ZeroDivisionError.",
                "function_name": "safe_ratio",
                "starter_code": "def safe_ratio(a, b):\n    return a / b\n",
                "test_cases": [
                    {"args": [10, 4], "expected": 2.5},
                    {"args": [5, 0], "expected": 0.0},
                ],
                "expected_concepts": ["if", "zero", "round", "return"],
            },
            "Advanced": {
                "prompt": "Fix `unique_preserve_order(items)` so it deduplicates items in O(n) time while preserving original order.",
                "function_name": "unique_preserve_order",
                "starter_code": "def unique_preserve_order(items):\n    return list(set(items))\n",
                "test_cases": [
                    {"args": [["b", "a", "b", "c", "a"]], "expected": ["b", "a", "c"]},
                ],
                "expected_concepts": ["set", "append", "in", "return"],
            },
        },
    },
    "dsa": {
        "domain": "Programming",
        "sandbox_supported": True,
        "execution_mode": "python_subprocess",
        "limitation_note": "DSA Python challenges run inside an isolated `python -I -S` subprocess.",
        "challenges": {
            "Beginner": {
                "prompt": "Implement `two_sum_indices(nums, target)` returning the two indices `[i, j]` (i < j) whose values add up to `target` in O(n) time.",
                "function_name": "two_sum_indices",
                "starter_code": "def two_sum_indices(nums, target):\n    pass\n",
                "test_cases": [
                    {"args": [[2, 7, 11, 15], 9], "expected": [0, 1]},
                    {"args": [[3, 2, 4], 6], "expected": [1, 2]},
                ],
                "expected_concepts": ["dict", "enumerate", "target", "return"],
            },
            "Intermediate": {
                "prompt": "Implement `is_valid_brackets(s)` returning True if `()`, `[]`, `{}` are balanced and properly nested.",
                "function_name": "is_valid_brackets",
                "starter_code": "def is_valid_brackets(s):\n    pass\n",
                "test_cases": [
                    {"args": ["({[]})"], "expected": True},
                    {"args": ["([)]"], "expected": False},
                ],
                "expected_concepts": ["stack", "pop", "dict", "return"],
            },
            "Advanced": {
                "prompt": "Implement `max_subarray_sum(nums)` using Kadane's algorithm for a non-empty list.",
                "function_name": "max_subarray_sum",
                "starter_code": "def max_subarray_sum(nums):\n    pass\n",
                "test_cases": [
                    {"args": [[-2, 1, -3, 4, -1, 2, 1, -5, 4]], "expected": 6},
                ],
                "expected_concepts": ["max", "for", "return"],
            },
        },
    },
    "java_rubric": {
        "domain": "Programming",
        "sandbox_supported": False,
        "execution_mode": "non_executable_rubric",
        "limitation_note": "Non-executable rubric evaluation: JDK compilation/JVM sandbox is not bundled in this local environment, so Java solutions are evaluated via static concept & OOP rubric.",
        "challenges": {
            "Beginner": {
                "prompt": "Write a Java `Stack` or `HashMap`-backed frequency counter method and explain `equals()`/`hashCode()` contract and time complexity.",
                "starter_code": "public Map<String, Integer> countFreq(List<String> items) {\n    // Write clean Java solution + complexity notes\n}",
                "expected_concepts": ["hashmap", "getordefault", "equals", "hashcode", "o(n)"],
            },
            "Intermediate": {
                "prompt": "Design a thread-safe Java singleton or bounded queue using `ConcurrentHashMap` / `ReentrantLock` and explain memory visibility (`volatile` / happens-before).",
                "starter_code": "public class SafeRegistry {\n    // Describe or write Java concurrency control\n}",
                "expected_concepts": ["synchronized", "volatile", "concurrenthashmap", "lock", "thread"],
            },
            "Advanced": {
                "prompt": "Refactor a blocking Java Spring REST endpoint to non-blocking CompletableFuture/Virtual Threads with bounded executor pool and timeout handling.",
                "starter_code": "public CompletableFuture<ResponseEntity<String>> fetchAsync() {\n    // Implementation & timeout policy\n}",
                "expected_concepts": ["completablefuture", "executor", "timeout", "exception", "thread"],
            },
        },
    },
    "ai_ml": {
        "domain": "AI/ML",
        "sandbox_supported": False,
        "execution_mode": "non_executable_rubric",
        "limitation_note": "Evaluated via structured ML architecture & experimental rigor rubric (no GPU training container required).",
        "challenges": {
            "Beginner": {
                "prompt": "Design a leakage-free preprocessing + classification pipeline for predicting student placement outcomes without overfitting, specifying split strategy and evaluation metric.",
                "starter_code": "1. Data Split:\n2. Pipeline Fit Rule:\n3. Metric Choice:",
                "expected_concepts": ["pipeline", "leakage", "cross-validation", "precision", "recall"],
            },
            "Intermediate": {
                "prompt": "A RAG chatbot hallucinates unsupported salary claims from job posts. Propose chunking, citation grounding, and prompt-injection guards.",
                "starter_code": "1. Chunking/Retrieval:\n2. Grounding Check:\n3. Prompt-Injection Filter:",
                "expected_concepts": ["grounding", "citation", "sanitization", "retrieval", "faithfulness"],
            },
            "Advanced": {
                "prompt": "Explain how you benchmark latency vs accuracy tradeoffs when deploying an LLM + embedding re-ranker on a 16GB RAM CPU laptop.",
                "starter_code": "Architecture & Benchmark Plan:",
                "expected_concepts": ["latency", "quantization", "cache", "fallback", "benchmark"],
            },
        },
    },
    "project": {
        "domain": "Programming",
        "sandbox_supported": False,
        "execution_mode": "non_executable_rubric",
        "limitation_note": "Project architecture & engineering design evaluated via structured deliverable rubric.",
        "challenges": {
            "Beginner": {
                "prompt": "Outline an end-to-end REST API + SQLite mini-project with 3 endpoints, Pydantic validation, error handling, and pytest coverage.",
                "starter_code": "Endpoints:\nSchema Validation:\nTest Cases:",
                "expected_concepts": ["pydantic", "validation", "status code", "pytest", "schema"],
            },
            "Intermediate": {
                "prompt": "Design an asynchronous background job queue for PDF resume parsing with file-size limits, magic-byte validation, and status polling.",
                "starter_code": "Upload Guardrails:\nAsync Worker:\nStatus Contract:",
                "expected_concepts": ["validation", "size", "async", "isolation", "error"],
            },
            "Advanced": {
                "prompt": "Architect a multi-tenant student portfolio API enforcing strict per-user row ownership, audit logging, and sliding-window rate limits.",
                "starter_code": "Ownership Enforcement:\nAudit Schema:\nRate Limiter:",
                "expected_concepts": ["ownership", "jwt", "audit", "rate limit", "isolation"],
            },
        },
    },
}

DOMAIN_QUESTIONS: Dict[str, Dict[str, List[Dict[str, Any]]]] = {
    "Programming": {
        "Beginner": [{
            "prompt": "Write or explain a function that finds duplicate values in an array in O(n) time instead of O(n^2), and state what data structure makes this possible.",
            "expected_concepts": ["hash", "set", "o(n)", "lookup", "iteration"],
        }],
        "Intermediate": [{
            "prompt": "How do you prevent race conditions or blocking I/O bottlenecks in an async API handler when querying a database and calling an external service?",
            "expected_concepts": ["async", "await", "non-blocking", "connection pool", "timeout", "lock"],
        }],
        "Advanced": [{
            "prompt": "Design a thread-safe / async-safe TTL cache with bounded capacity (LRU eviction) and explain its time complexity for get and put operations.",
            "expected_concepts": ["o(1)", "hashmap", "doubly linked list", "ordereddict", "eviction", "ttl"],
        }],
    },
    "Databases": {
        "Beginner": [{
            "prompt": "Explain the difference between PRIMARY KEY, UNIQUE constraint, and FOREIGN KEY with a concrete two-table example (e.g., users and orders).",
            "expected_concepts": ["primary", "unique", "foreign", "referential", "null"],
        }],
        "Intermediate": [{
            "prompt": "A SQL query joining 3 tables takes 4 seconds. Walk through how you use EXPLAIN, composite indexes, and query refactoring to optimize it.",
            "expected_concepts": ["explain", "index", "b-tree", "composite", "scan", "select"],
        }],
        "Advanced": [{
            "prompt": "Compare optimistic vs pessimistic locking in high-concurrency inventory or booking transactions and explain isolation anomalies they prevent.",
            "expected_concepts": ["version", "lock", "deadlock", "isolation", "phantom", "dirty read"],
        }],
    },
    "AI/ML": {
        "Beginner": [{
            "prompt": "Why do we split data into train, validation, and test sets, and what happens if normalization is fitted on the whole dataset before splitting?",
            "expected_concepts": ["leakage", "validation", "generalization", "overfitting", "split"],
        }],
        "Intermediate": [{
            "prompt": "For an imbalanced binary classification problem (2% positives), why is accuracy misleading and which metrics/techniques should you use instead?",
            "expected_concepts": ["precision", "recall", "f1", "pr-auc", "threshold", "class weight"],
        }],
        "Advanced": [{
            "prompt": "Design an evaluation pipeline for a Retrieval-Augmented Generation (RAG) system covering retrieval quality, groundedness, and prompt-injection defense.",
            "expected_concepts": ["recall@k", "faithfulness", "grounding", "hallucination", "chunk", "sanitization"],
        }],
    },
    "Communication": {
        "Beginner": [{
            "prompt": "Explain a complex technical bug you solved to a non-technical product stakeholder in 4 clear, jargon-free sentences focusing on impact.",
            "expected_concepts": ["problem", "impact", "fix", "outcome", "clear"],
        }],
        "Intermediate": [{
            "prompt": "A teammate proposes an architecture you believe won't scale. Write a constructive response proposing an objective comparison without creating friction.",
            "expected_concepts": ["tradeoff", "benchmark", "goal", "collaborate", "evidence"],
        }],
        "Advanced": [{
            "prompt": "Your team will miss a critical release deadline by 3 days due to an unexpected dependency failure. Draft the executive update covering status, options, and mitigation.",
            "expected_concepts": ["status", "root cause", "options", "tradeoff", "mitigation", "timeline"],
        }],
    },
}


class AdaptiveAssessmentAgent(BaseAgent):
    name = "AdaptiveAssessmentAgent"

    async def _generate_question(self, skill_name: str, domain: str, difficulty: str, prev_weak: List[str]) -> Dict[str, Any]:
        bank = DOMAIN_QUESTIONS.get(domain, DOMAIN_QUESTIONS["Programming"])
        fallback_q = bank.get(difficulty, bank["Beginner"])[0]
        prompt_text = fallback_q["prompt"].replace("a function", f"a {skill_name} function")

        if ai_service.client:
            ai_prompt = (
                f"Skill: {skill_name}\nDomain: {domain}\nTarget Difficulty: {difficulty}\n"
                f"Previous Weak Concepts to probe: {prev_weak}\n"
                "Generate 1 practical, unambiguous assessment question/mini-task. "
                "Return JSON: {prompt: string, expected_concepts: list of 4-6 lowercase keywords}."
            )
            parsed, is_live = await ai_service.generate_json(
                "You are an Adaptive Skill Verification Lab Agent. Create practical, difficulty-calibrated assessments.",
                ai_prompt,
                {"prompt": prompt_text, "expected_concepts": fallback_q["expected_concepts"]},
            )
            if is_live and parsed.get("prompt"):
                return {
                    "prompt": str(parsed["prompt"]),
                    "expected_concepts": [str(x).lower() for x in parsed.get("expected_concepts", fallback_q["expected_concepts"])],
                }
        return {"prompt": prompt_text, "expected_concepts": fallback_q["expected_concepts"]}

    async def start_arena_session(
        self,
        user_id: int,
        skill_name: str,
        track_type: str,
        initial_difficulty: str,
        db: AsyncSession,
    ) -> Dict[str, Any]:
        """v3.0 Innovation C: Start a Practical Competency Arena session (sandboxed Python/SQL or transparent rubric)."""
        t0 = time.perf_counter()
        track_key = track_type if track_type in ARENA_TRACKS else "python_code"
        track = ARENA_TRACKS[track_key]
        diff = initial_difficulty if initial_difficulty in DIFFICULTY_LADDER else "Beginner"
        ch = track["challenges"].get(diff, track["challenges"]["Beginner"])

        questions_asked = [{
            "q_index": 0,
            "difficulty": diff,
            "prompt": ch["prompt"],
            "starter_code": ch.get("starter_code", ""),
            "expected_concepts": ch.get("expected_concepts", []),
            "function_name": ch.get("function_name", ""),
            "test_cases": ch.get("test_cases", []),
            "schema_sql": ch.get("schema_sql", ""),
            "seed_sql": ch.get("seed_sql", ""),
            "expected_rows": ch.get("expected_rows", []),
        }]

        sess = SkillAssessmentSession(
            user_id=user_id,
            skill_name=skill_name.strip(),
            domain=track["domain"],
            track_type=track_key,
            test_cases=ch.get("test_cases", []),
            current_difficulty=diff,
            questions_asked=questions_asked,
            status="in_progress",
        )
        db.add(sess)
        await db.commit()
        await db.refresh(sess)

        await self.log_execution(
            db, user_id, f"arena-{sess.id}",
            f"Start Practical Competency Arena ({track_key} / {diff})",
            "SUCCESS", t0, skill_name, f"Mode: {track['execution_mode']}",
        )
        return self._serialize_session(sess, [])

    async def start_session(
        self,
        user_id: int,
        skill_name: str,
        domain: str,
        initial_difficulty: str,
        db: AsyncSession,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        diff = initial_difficulty if initial_difficulty in DIFFICULTY_LADDER else "Beginner"
        q1 = await self._generate_question(skill_name, domain, diff, [])
        questions_asked = [{
            "q_index": 0,
            "difficulty": diff,
            "prompt": q1["prompt"],
            "expected_concepts": q1["expected_concepts"],
        }]

        sess = SkillAssessmentSession(
            user_id=user_id,
            skill_name=skill_name.strip(),
            domain=domain,
            current_difficulty=diff,
            questions_asked=questions_asked,
            status="in_progress",
        )
        db.add(sess)
        await db.commit()
        await db.refresh(sess)

        await self.log_execution(
            db, user_id, f"assess-{sess.id}",
            f"Start adaptive {domain} lab for {skill_name} ({diff})",
            "SUCCESS", t0, skill_name, f"Session #{sess.id} started",
        )
        return self._serialize_session(sess, [])

    async def submit_and_adapt(
        self,
        user_id: int,
        session_id: int,
        question_index: int,
        submission_text: str,
        db: AsyncSession,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        sess = (
            await db.execute(select(SkillAssessmentSession).where(SkillAssessmentSession.id == session_id, SkillAssessmentSession.user_id == user_id))
        ).scalar_one_or_none()
        if not sess:
            raise ValueError("Assessment session not found.")

        q_list = list(sess.questions_asked or [])
        target_q = next((q for q in q_list if q["q_index"] == question_index), None)
        if not target_q:
            raise ValueError("Invalid question index.")

        track_key = getattr(sess, "track_type", "conceptual") or "conceptual"
        track_meta = ARENA_TRACKS.get(track_key, {})
        exec_mode = track_meta.get("execution_mode", "rubric")
        test_results: List[Dict[str, Any]] = []
        rubric_breakdown: Dict[str, Any] = {}
        passed_cnt = 0
        total_cnt = 0
        is_live = False

        if exec_mode == "python_subprocess" and target_q.get("function_name"):
            sandbox_res = evaluate_python_submission(
                code=submission_text,
                function_name=target_q["function_name"],
                test_cases=target_q.get("test_cases", []),
            )
            test_results = sandbox_res.get("test_results", [])
            passed_cnt = int(sandbox_res.get("passed", 0))
            total_cnt = int(sandbox_res.get("total", 0))
            if sandbox_res.get("blocked_reason"):
                score = 15.0
                feedback = f"Sandbox blocked or failed: {sandbox_res['blocked_reason']}"
                weak = ["sandbox_safety_or_syntax"]
                rubric_breakdown = {"execution": "blocked", "passed": 0, "total": sandbox_res["total"]}
            else:
                passed = passed_cnt
                total = max(1, total_cnt)
                score = round((passed / total) * 85.0 + 15.0, 1) if passed == total else round((passed / total) * 70.0 + 10.0, 1)
                feedback = f"Isolated Python sandbox executed {passed}/{total} test case(s) safely."
                weak = [f"Failed test case #{r['case']}" for r in test_results if not r.get("passed")]
                rubric_breakdown = {"execution": "python_subprocess", "passed": passed, "total": total}
        elif exec_mode == "sqlite_memory" and target_q.get("schema_sql"):
            sql_res = evaluate_sql_submission(
                sql_query=submission_text,
                schema_sql=target_q["schema_sql"],
                seed_sql=target_q["seed_sql"],
                expected_rows=target_q.get("expected_rows", []),
            )
            test_results = sql_res.get("test_results", [])
            passed_cnt = int(sql_res.get("passed", 0))
            total_cnt = int(sql_res.get("total", 1))
            if sql_res.get("blocked_reason"):
                score = 15.0
                feedback = f"SQL Arena rejected/failed query: {sql_res['blocked_reason']}"
                weak = ["sql_syntax_or_readonly_policy"]
                rubric_breakdown = {"execution": "blocked", "passed": 0, "total": 1}
            else:
                ok = passed_cnt == 1
                score = 95.0 if ok else 40.0
                feedback = "SQL result matched expected dataset!" if ok else "Query executed safely, but returned rows differed from expected result."
                weak = [] if ok else ["query_logic_or_ordering"]
                rubric_breakdown = {"execution": "sqlite_memory", "passed": passed_cnt, "total": 1}
        else:
            concepts = [c.lower() for c in target_q.get("expected_concepts", [])]
            sub_lower = submission_text.lower()
            hits = [c for c in concepts if c in sub_lower]
            misses = [c for c in concepts if c not in sub_lower]
            words = len(submission_text.split())

            concept_ratio = (len(hits) / len(concepts)) if concepts else 0.5
            base_score = min(98.0, round(concept_ratio * 65.0 + min(30.0, words * 0.65) + (5.0 if words >= 25 else 0.0), 1))

            fallback = {
                "score": base_score,
                "feedback": (
                    f"Rubric evaluation ({exec_mode}): demonstrated {len(hits)}/{len(concepts)} target concepts ({words} words). "
                    + ("Strong technical reasoning." if base_score >= 70 else "Elaborate on missing concepts and edge cases.")
                ),
                "weak_concepts": misses[:4],
            }
            parsed, is_live = await ai_service.generate_json(
                "You are an Adaptive Assessment Evaluator. Grade strictly and constructively from 0-100.",
                f"Skill: {sess.skill_name} ({target_q['difficulty']})\nPrompt: {target_q['prompt']}\nExpected Concepts: {concepts}\nSubmission: {submission_text[:4000]}\nReturn JSON: {{score: number, feedback: string, weak_concepts: list}}",
                fallback,
            )
            score = float(min(100.0, max(0.0, parsed.get("score", base_score))))
            weak = [str(w) for w in parsed.get("weak_concepts", misses[:4])]
            feedback = str(parsed.get("feedback", fallback["feedback"]))
            rubric_breakdown = {"execution": exec_mode, "concept_hits": hits, "concept_misses": misses}

        # Difficulty adaptation rule
        cur_idx = DIFFICULTY_LADDER.index(target_q["difficulty"]) if target_q["difficulty"] in DIFFICULTY_LADDER else 0
        if score >= 78.0 and cur_idx < 2:
            next_diff = DIFFICULTY_LADDER[cur_idx + 1]
        elif score < 50.0 and cur_idx > 0:
            next_diff = DIFFICULTY_LADDER[cur_idx - 1]
        else:
            next_diff = DIFFICULTY_LADDER[cur_idx]

        attempt = SkillAssessmentAttempt(
            session_id=sess.id,
            user_id=user_id,
            question_index=question_index,
            difficulty=target_q["difficulty"],
            question_prompt=target_q["prompt"],
            submission_text=submission_text,
            score=score,
            feedback=feedback,
            weak_concepts=weak,
            next_difficulty=next_diff,
            execution_result={"test_results": test_results, "rubric_breakdown": rubric_breakdown},
            passed_tests=passed_cnt,
            total_tests=total_cnt,
        )
        db.add(attempt)
        await db.flush()

        attempts = (
            await db.execute(
                select(SkillAssessmentAttempt)
                .where(SkillAssessmentAttempt.session_id == sess.id)
                .order_by(SkillAssessmentAttempt.question_index.asc())
            )
        ).scalars().all()

        avg_score = round(sum(a.score for a in attempts) / len(attempts), 1)
        all_weak = list(dict.fromkeys([w for a in attempts for w in (a.weak_concepts or [])]))

        sess.overall_score = avg_score
        sess.current_difficulty = next_diff
        sess.weak_concepts = all_weak[:6]

        # Generate up to 3 adaptive questions per session
        if len(attempts) < 3 and len(q_list) <= len(attempts):
            track_key = getattr(sess, "track_type", "rubric") or "rubric"
            if track_key in ARENA_TRACKS:
                ch = ARENA_TRACKS[track_key]["challenges"].get(next_diff, ARENA_TRACKS[track_key]["challenges"]["Beginner"])
                q_list.append({
                    "q_index": len(q_list),
                    "difficulty": next_diff,
                    "prompt": ch["prompt"],
                    "starter_code": ch.get("starter_code", ""),
                    "expected_concepts": ch.get("expected_concepts", []),
                    "function_name": ch.get("function_name", ""),
                    "test_cases": ch.get("test_cases", []),
                    "schema_sql": ch.get("schema_sql", ""),
                    "seed_sql": ch.get("seed_sql", ""),
                    "expected_rows": ch.get("expected_rows", []),
                })
            else:
                next_q = await self._generate_question(sess.skill_name, sess.domain, next_diff, weak)
                q_list.append({
                    "q_index": len(q_list),
                    "difficulty": next_diff,
                    "prompt": next_q["prompt"],
                    "expected_concepts": next_q["expected_concepts"],
                })
            sess.questions_asked = q_list
        elif len(attempts) >= 3:
            sess.status = "completed"
            sess.improvement_tasks = [
                f"Review '{w}' in {sess.skill_name} and implement a 30-minute mini-example."
                for w in all_weak[:3]
            ] or [f"Advance to {next_diff} applied projects in {sess.skill_name}."]

            # Propagate tested score to SkillEvidence cleanly
            ev = (
                await db.execute(select(SkillEvidence).where(SkillEvidence.user_id == user_id, SkillEvidence.skill_name.ilike(sess.skill_name)))
            ).scalar_one_or_none()
            if not ev:
                ev = SkillEvidence(user_id=user_id, skill_name=sess.skill_name)
                db.add(ev)
            ch = dict(ev.practical_challenge or {})
            ch["submission_score"] = max(float(ch.get("submission_score", 0.0)), avg_score)
            ch["completed"] = avg_score >= 60.0
            ev.practical_challenge = ch
            if avg_score >= 75.0 and (ev.github_links or ev.evidence_sources):
                ev.verification_status = "verified"
                ev.confidence_score = round(max(float(ev.confidence_score or 0.0), min(100.0, avg_score)), 1)
            elif avg_score >= 60.0 and ev.verification_status in ("claimed", "documented"):
                ev.verification_status = "tested"
                ev.confidence_score = round(max(float(ev.confidence_score or 0.0), min(85.0, avg_score)), 1)

        await db.commit()
        await db.refresh(sess)

        await self.log_execution(
            db, user_id, f"assess-{sess.id}",
            f"Evaluate Q#{question_index + 1} ({target_q['difficulty']} -> {next_diff})",
            "SUCCESS" if is_live else "FALLBACK",
            t0, f"Skill: {sess.skill_name}", f"Score: {score}/100, Session avg: {avg_score}",
        )
        return self._serialize_session(sess, attempts)

    @staticmethod
    def _serialize_session(sess: SkillAssessmentSession, attempts: List[SkillAssessmentAttempt]) -> Dict[str, Any]:
        track_key = getattr(sess, "track_type", "conceptual") or "conceptual"
        track_meta = ARENA_TRACKS.get(track_key, {})
        return {
            "id": sess.id,
            "skill_name": sess.skill_name,
            "domain": sess.domain,
            "track_type": track_key,
            "sandbox_supported": bool(track_meta.get("sandbox_supported", False)),
            "execution_mode": track_meta.get("execution_mode", "conceptual_rubric"),
            "execution_limitation_note": track_meta.get("limitation_note", "Conceptual & keyword rubric evaluation."),
            "current_difficulty": sess.current_difficulty,
            "status": sess.status,
            "overall_score": sess.overall_score,
            "questions_asked": sess.questions_asked,
            "weak_concepts": sess.weak_concepts,
            "improvement_tasks": sess.improvement_tasks,
            "created_at": sess.created_at.isoformat(),
            "attempts": [
                {
                    "id": a.id,
                    "question_index": a.question_index,
                    "difficulty": a.difficulty,
                    "score": a.score,
                    "feedback": a.feedback,
                    "weak_concepts": a.weak_concepts,
                    "next_difficulty": a.next_difficulty,
                    "passed_tests": getattr(a, "passed_tests", 0) or 0,
                    "total_tests": getattr(a, "total_tests", 0) or 0,
                    "test_results": (getattr(a, "execution_result", {}) or {}).get("test_results", []),
                    "rubric_breakdown": (getattr(a, "execution_result", {}) or {}).get("rubric_breakdown", {}),
                }
                for a in attempts
            ],
        }
