"""Upgraded AI Interview Prep Agent: dynamic follow-ups, difficulty adaptation, communication scoring & history."""
import time
from typing import Any, Dict, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.agents.base import BaseAgent
from app.models import Interview, InterviewQuestion, InterviewResponse
from app.services.ai_service import ai_service


class AIInterviewPrepAgent(BaseAgent):
    name = "AIInterviewPrepAgent"

    async def create_session(
        self,
        user_id: int,
        role_title: str,
        job_description: str,
        job_id: int | None,
        workflow_id: str,
        db: AsyncSession,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        fallback = {
            "questions": [
                {
                    "type": "Technical",
                    "difficulty": "Medium",
                    "question": f"Explain how you would design a scalable REST API and database schema for a core feature in a {role_title} role.",
                    "model_answer": "Discuss stateless authentication, proper indexing on foreign keys, input validation via schemas, pagination, and caching hot reads.",
                    "key_concepts": ["Indexing", "Stateless Auth", "Validation", "Caching"],
                },
                {
                    "type": "Technical",
                    "difficulty": "Medium",
                    "question": "How do you debug a sudden latency spike or memory bottleneck in a backend service?",
                    "model_answer": "Check structured logs and P95 metrics, profile slow SQL queries (N+1 problems), inspect blocking I/O in async loops, and verify payload sizes.",
                    "key_concepts": ["N+1 Queries", "Async I/O", "Profiling", "Observability"],
                },
                {
                    "type": "HR",
                    "difficulty": "Easy",
                    "question": "Tell me about a technical project where requirements changed midway. How did you adapt?",
                    "model_answer": "Use the STAR method: describe the project context, the specific requirement pivot, how you modularized your code to adapt quickly, and the measurable result.",
                    "key_concepts": ["STAR Method", "Adaptability", "Ownership"],
                },
                {
                    "type": "Scenario",
                    "difficulty": "Hard",
                    "question": f"Practical Scenario ({role_title}): An endpoint's error rate spikes 10x right after deployment while CPU stays normal. Walk through your triage in the first 10 minutes.",
                    "model_answer": "Check recent release diffs/configs, inspect dependency timeouts/connection pools, sample structured error logs, roll back or feature-flag if customer-facing, and verify fix with health checks.",
                    "key_concepts": ["Triage", "Rollback", "Logs", "Dependency Timeout"],
                },
            ]
        }

        prompt = (
            f"Target Role: {role_title}\nJob Description:\n{job_description[:2500]}\n\n"
            "Generate 4 tailored interview questions (3 Technical, 1 HR) with difficulty tags. "
            "Return JSON: {\"questions\": [{\"type\": \"Technical\"|\"HR\", \"difficulty\": \"Easy\"|\"Medium\"|\"Hard\", \"question\": \"...\", \"model_answer\": \"...\", \"key_concepts\": [\"...\"]}]}"
        )
        parsed, is_live = await ai_service.generate_json(
            "You are Agent 6: AI Interview Preparation Agent. Generate realistic placement & engineering interview questions.",
            prompt,
            fallback,
        )

        interview = Interview(
            user_id=user_id,
            job_id=job_id,
            round_name=f"{role_title} Adaptive Interview",
        )
        db.add(interview)
        await db.flush()

        saved_qs: List[Dict[str, Any]] = []
        for q in parsed.get("questions", fallback["questions"]):
            iq = InterviewQuestion(
                interview_id=interview.id,
                question_type=q.get("type", "Technical"),
                question_text=q.get("question", ""),
                model_answer=q.get("model_answer", ""),
                key_concepts=q.get("key_concepts", []),
                difficulty=q.get("difficulty", "Medium"),
                is_follow_up=False,
            )
            db.add(iq)
            await db.flush()
            saved_qs.append({
                "id": iq.id,
                "question_type": iq.question_type,
                "question_text": iq.question_text,
                "model_answer": iq.model_answer,
                "key_concepts": iq.key_concepts,
                "difficulty": iq.difficulty,
                "is_follow_up": iq.is_follow_up,
            })

        await db.commit()
        await self.log_execution(
            db, user_id, workflow_id,
            f"Generate adaptive mock interview for '{role_title}'",
            "SUCCESS" if is_live else "FALLBACK",
            t0, f"Role: {role_title}", f"Generated {len(saved_qs)} questions",
        )
        return {"interview_id": interview.id, "round_name": interview.round_name, "questions": saved_qs}

    async def evaluate_answer(
        self,
        user_id: int,
        question: InterviewQuestion,
        user_answer: str,
        workflow_id: str,
        db: AsyncSession,
        speech_metrics: Dict[str, Any] | None = None,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        concepts = question.key_concepts or []
        hits = [c for c in concepts if c.lower() in user_answer.lower()]
        misses = [c for c in concepts if c not in hits]
        words = len(user_answer.split())

        relevance_score = min(100.0, round((len(hits) / max(len(concepts), 1)) * 70.0 + min(30.0, words * 0.7), 1))
        has_structure = any(sep in user_answer for sep in [".", "\n", ";"]) and words >= 22
        comm_score = min(96.0, round(45.0 + min(35.0, words * 0.7) + (15.0 if has_structure else 0.0), 1))
        tech_accuracy = min(100.0, round((len(hits) / max(len(concepts), 1)) * 80.0 + (20.0 if words >= 20 else words), 1))
        base_score = round(relevance_score * 0.5 + tech_accuracy * 0.25 + comm_score * 0.25, 1)

        # Optional browser speech pace & pause summary (strictly factual, zero psychological diagnosis)
        speech_out: Dict[str, Any] = {}
        if speech_metrics:
            dur_sec = max(1.0, float(speech_metrics.get("duration_seconds", 0) or 1.0))
            wpm = float(speech_metrics.get("words_per_minute") or round(words / dur_sec * 60.0, 1))
            pauses = int(speech_metrics.get("pause_count", 0) or 0)
            pace_label = "Balanced pace (110-160 WPM)" if 110 <= wpm <= 160 else ("Fast delivery — try pausing between key points" if wpm > 160 else "Deliberate/slow pace — tighten transitions")
            speech_out = {
                "words_per_minute": wpm,
                "pause_count": pauses,
                "duration_seconds": round(dur_sec, 1),
                "pace_feedback": pace_label,
                "disclaimer": "Speech cadence metrics reflect speaking rate and pauses only; no psychological or emotional inference is performed.",
            }

        improved_ex = (
            f"Structured Example: Start with the direct goal, explicitly cover {', '.join(misses[:3] or concepts[:2])}, "
            f"and close with a concrete tradeoff or metric. Reference anchor: {question.model_answer}"
        )

        fallback = {
            "score": base_score,
            "relevance_score": relevance_score,
            "technical_accuracy": tech_accuracy,
            "communication_score": comm_score,
            "strengths": [f"Addressed key concept: {h}" for h in hits] or ["Provided a coherent response structure."],
            "weak_areas": [f"Missed or under-explained: {c}" for c in misses][:3],
            "improvement_feedback": (
                f"Technical Accuracy {tech_accuracy}%, Relevance {relevance_score}%, Communication {comm_score}%. "
                f"Compare your points with the model answer: {question.model_answer}"
            ),
            "improved_example": improved_ex,
        }

        prompt = (
            f"Question ({question.question_type} - {question.difficulty}): {question.question_text}\n"
            f"Expected Concepts: {concepts}\nModel Answer: {question.model_answer}\n"
            f"Candidate Answer: {user_answer}\n\n"
            "Evaluate constructively. Return JSON with keys: score (0-100), technical_accuracy (0-100), relevance_score (0-100), "
            "communication_score (0-100), strengths (list), weak_areas (list), improvement_feedback (string), improved_example (string)."
        )
        parsed, is_live = await ai_service.generate_json(
            "You are Agent 6: Adaptive Interview Coach. Grade technical accuracy, relevance, and communication clarity, and give a concise improved answer example.",
            prompt,
            fallback,
        )

        score = float(parsed.get("score", base_score))
        rel = float(parsed.get("relevance_score", relevance_score))
        comm = float(parsed.get("communication_score", comm_score))
        tech_acc = float(parsed.get("technical_accuracy", tech_accuracy))
        imp_example = str(parsed.get("improved_example", improved_ex))

        speech_out["technical_accuracy"] = tech_acc
        resp = InterviewResponse(
            question_id=question.id,
            user_id=user_id,
            user_answer=user_answer,
            score=score,
            communication_score=comm,
            relevance_score=rel,
            difficulty_at_attempt=question.difficulty or "Medium",
            strengths=parsed.get("strengths", fallback["strengths"]),
            weak_areas=parsed.get("weak_areas", fallback["weak_areas"]),
            improvement_feedback=parsed.get("improvement_feedback", fallback["improvement_feedback"]),
            improved_example=imp_example,
            speech_metrics=speech_out,
        )
        db.add(resp)
        await db.commit()

        # Recommend difficulty adaptation for follow-up
        cur_diff = question.difficulty or "Medium"
        next_diff = "Hard" if score >= 78 and cur_diff != "Hard" else ("Easy" if score < 50 and cur_diff != "Easy" else cur_diff)

        await self.log_execution(
            db, user_id, workflow_id,
            f"Evaluate interview answer Q#{question.id} ({cur_diff})",
            "SUCCESS" if is_live else "FALLBACK",
            t0, f"Answer words: {words}", f"Score: {score}/100, Next difficulty: {next_diff}",
        )
        return {
            "score": resp.score,
            "technical_accuracy": tech_acc,
            "relevance_score": resp.relevance_score,
            "communication_score": resp.communication_score,
            "recommended_next_difficulty": next_diff,
            "strengths": resp.strengths,
            "weak_areas": resp.weak_areas,
            "improvement_feedback": resp.improvement_feedback,
            "improved_example": resp.improved_example,
            "speech_metrics": resp.speech_metrics,
            "model_answer": question.model_answer,
        }

    async def generate_follow_up(
        self,
        user_id: int,
        parent_question: InterviewQuestion,
        previous_answer: str,
        db: AsyncSession,
    ) -> Dict[str, Any]:
        """Generate a dynamic follow-up question probing gaps or scaling difficulty based on the student's previous answer."""
        t0 = time.perf_counter()
        concepts = parent_question.key_concepts or ["Architecture", "Tradeoffs"]
        missed = [c for c in concepts if c.lower() not in previous_answer.lower()]
        probe_topic = missed[0] if missed else concepts[0]

        prev_words = len(previous_answer.split())
        next_diff = "Hard" if prev_words >= 35 and not missed else ("Easy" if prev_words < 15 else "Medium")

        fallback = {
            "question_text": (
                f"Follow-up ({next_diff}): In your previous answer, you touched on parts of the solution. "
                f"How specifically would '{probe_topic}' behave under failure or high load, and what tradeoff would you make?"
            ),
            "model_answer": f"Explain concrete failure handling, tradeoffs, and metrics around {probe_topic} building directly on your prior answer.",
            "key_concepts": [probe_topic, "Tradeoffs", "Edge Cases"],
        }

        prompt = (
            f"Original Question ({parent_question.question_type}): {parent_question.question_text}\n"
            f"Candidate's Previous Answer: {previous_answer[:2500]}\n"
            f"Target Difficulty: {next_diff}\nMissed Concepts: {missed}\n"
            "Generate 1 sharp, realistic follow-up question probing what they missed or pushing deeper. "
            "Return JSON: {question_text: string, model_answer: string, key_concepts: list of strings}."
        )
        parsed, is_live = await ai_service.generate_json(
            "You are an Adaptive Interviewer. Ask dynamic follow-up questions conditioned on the candidate's previous answer.",
            prompt,
            fallback,
        )

        fu = InterviewQuestion(
            interview_id=parent_question.interview_id,
            question_type=parent_question.question_type,
            question_text=parsed.get("question_text", fallback["question_text"]),
            model_answer=parsed.get("model_answer", fallback["model_answer"]),
            key_concepts=parsed.get("key_concepts", fallback["key_concepts"]),
            difficulty=next_diff,
            parent_question_id=parent_question.id,
            is_follow_up=True,
        )
        db.add(fu)
        await db.commit()
        await db.refresh(fu)

        await self.log_execution(
            db, user_id, f"followup-{fu.id}",
            f"Generate dynamic follow-up to Q#{parent_question.id} ({next_diff})",
            "SUCCESS" if is_live else "FALLBACK",
            t0, f"Probed: {probe_topic}", f"Created follow-up Q#{fu.id}",
        )
        return {
            "id": fu.id,
            "question_type": fu.question_type,
            "question_text": fu.question_text,
            "model_answer": fu.model_answer,
            "key_concepts": fu.key_concepts,
            "difficulty": fu.difficulty,
            "is_follow_up": fu.is_follow_up,
            "parent_question_id": fu.parent_question_id,
        }
