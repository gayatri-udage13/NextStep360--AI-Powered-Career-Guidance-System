# ----- FILE: skill_assessment_api.py -----
"""
Skill Assessment API
=====================
Scope of this module (deliberately narrow):
    1. Read the skills the user already saved in their profile (DB only).
    2. Ask assessment_scraper.py for a fresh, web-sourced quiz for one of
       those skills.
    3. Grade the answers and store the attempt.

It never touches recommendation logic (profile_api.py) or roadmap logic
(backend/recommender.py, roadmaps.html) — that separation is intentional
so this feature can change independently.
"""

from datetime import datetime

from flask import Blueprint, jsonify, request, session

from assessment_scraper import get_fresh_questions
from assessment_banks import get_aptitude_questions, get_personality_questions, PERSONA_DESCRIPTIONS
from db import db, profile_collection

skill_assessment_api = Blueprint(
    "skill_assessment_api", __name__, url_prefix="/skill-assessment"
)

skill_assessments_collection = db["skill_assessments"]

SESSION_QUESTIONS_KEY = "skill_quiz_bank"
SESSION_SKILL_KEY = "skill_quiz_active_skill"
SESSION_APTITUDE_KEY = "aptitude_quiz_bank"
SESSION_PERSONALITY_KEY = "personality_quiz_bank"


def _get_user_skills():
    """Fetch ONLY the skills field, straight from the database."""
    user = session.get("user")
    if not user:
        return []

    doc = profile_collection.find_one({"userId": user}) or profile_collection.find_one(
        {"userId": {"$regex": f"^{user}$", "$options": "i"}}
    )
    if not doc:
        return []

    raw_skills = doc.get("skills") or ""
    skills = [s.strip() for s in raw_skills.split(",") if s.strip()]
    return skills


# ===============================
# GET /skill-assessment/skills
# ===============================
@skill_assessment_api.route("/skills", methods=["GET"])
def my_skills():
    if "user" not in session:
        return jsonify({"error": "Not logged in"}), 401

    skills = _get_user_skills()
    return jsonify({"skills": skills})


# ===============================
# POST /skill-assessment/start
# body: { "skill": "Python" }  (optional - defaults to first saved skill)
# ===============================
@skill_assessment_api.route("/start", methods=["POST"])
def start_skill_assessment():
    if "user" not in session:
        return jsonify({"error": "Not logged in"}), 401

    data = request.get_json() or {}
    requested_skill = (data.get("skill") or "").strip()

    saved_skills = _get_user_skills()

    if requested_skill:
        skill = requested_skill
    elif saved_skills:
        skill = saved_skills[0]
    else:
        return jsonify({
            "error": "no_skills_found",
            "message": (
                "You don't have any skills saved on your profile yet. "
                "Add a skill (e.g. Python, SQL, Java) in your profile and try again."
            ),
        }), 400

    count = int(data.get("count", 15))
    count = max(5, min(count, 20))

    questions = get_fresh_questions(skill, count=count)
    if not questions:
        return jsonify({
            "error": "no_questions_found",
            "message": f"Couldn't fetch questions for '{skill}' right now. Try again in a moment.",
        }), 502

    # Keep the answers server-side only.
    session[SESSION_QUESTIONS_KEY] = questions
    session[SESSION_SKILL_KEY] = skill
    session.modified = True

    client_questions = [
        {
            "question": q["question"],
            "options": q["options"],
            "difficulty": q.get("difficulty", "Medium"),
            "skill_name": q.get("skill_name", skill),
        }
        for q in questions
    ]

    return jsonify({
        "skill": skill,
        "source": questions[0].get("source", "web"),
        "total": len(client_questions),
        "questions": client_questions,
    })


# ===============================
# POST /skill-assessment/submit
# body: { "answers": ["optionText", "optionText", ...] }
# ===============================
@skill_assessment_api.route("/submit", methods=["POST"])
def submit_skill_assessment():
    if "user" not in session:
        return jsonify({"error": "Not logged in"}), 401

    data = request.get_json() or {}
    user_answers = data.get("answers") or []

    questions = session.get(SESSION_QUESTIONS_KEY)
    skill = session.get(SESSION_SKILL_KEY, "Unknown")

    if not questions:
        return jsonify({"error": "No active assessment. Start a new one first."}), 400

    correct = 0
    details = []

    for i, q in enumerate(questions):
        correct_answer = (q.get("answer") or "").strip().lower()
        given = (user_answers[i] or "").strip().lower() if i < len(user_answers) and user_answers[i] else ""
        is_correct = bool(given) and given == correct_answer
        if is_correct:
            correct += 1

        details.append({
            "question": q["question"],
            "your_answer": user_answers[i] if i < len(user_answers) else None,
            "correct_answer": q.get("answer"),
            "is_correct": is_correct,
            "difficulty": q.get("difficulty", "Medium"),
        })

    total = len(questions)

    skill_assessments_collection.insert_one({
        "user": session.get("user"),
        "type": "skill",
        "skill": skill,
        "score": correct,
        "total": total,
        "source": questions[0].get("source", "web") if questions else "web",
        "details": details,
        "timestamp": datetime.utcnow(),
    })

    # clear the active quiz so a repeat click fetches fresh questions
    session.pop(SESSION_QUESTIONS_KEY, None)
    session.pop(SESSION_SKILL_KEY, None)
    session.modified = True

    return jsonify({
        "skill": skill,
        "score": correct,
        "total": total,
        "percentage": round((correct / total) * 100) if total else 0,
        "details": details,
    })


# ===============================
# APTITUDE MODULE
# Generic reasoning questions — same for every user, no skill/profile
# dependency at all, no scraping needed (nothing to scrape per-skill).
# ===============================
@skill_assessment_api.route("/aptitude/start", methods=["GET"])
def start_aptitude_test():
    if "user" not in session:
        return jsonify({"error": "Not logged in"}), 401

    questions = get_aptitude_questions(count=15)
    session[SESSION_APTITUDE_KEY] = questions
    session.modified = True

    client_questions = [
        {"question": q["question"], "options": q["options"], "difficulty": q.get("difficulty", "Medium")}
        for q in questions
    ]
    return jsonify({"total": len(client_questions), "questions": client_questions})


@skill_assessment_api.route("/aptitude/submit", methods=["POST"])
def submit_aptitude_test():
    if "user" not in session:
        return jsonify({"error": "Not logged in"}), 401

    data = request.get_json() or {}
    user_answers = data.get("answers") or []
    questions = session.get(SESSION_APTITUDE_KEY)

    if not questions:
        return jsonify({"error": "No active aptitude test. Start a new one first."}), 400

    correct = 0
    details = []
    for i, q in enumerate(questions):
        correct_answer = (q.get("answer") or "").strip().lower()
        given = (user_answers[i] or "").strip().lower() if i < len(user_answers) and user_answers[i] else ""
        is_correct = bool(given) and given == correct_answer
        if is_correct:
            correct += 1
        details.append({
            "question": q["question"],
            "your_answer": user_answers[i] if i < len(user_answers) else None,
            "correct_answer": q.get("answer"),
            "is_correct": is_correct,
            "difficulty": q.get("difficulty", "Medium"),
        })

    total = len(questions)
    skill_assessments_collection.insert_one({
        "user": session.get("user"),
        "type": "aptitude",
        "skill": "Aptitude",
        "score": correct,
        "total": total,
        "source": "offline-bank",
        "details": details,
        "timestamp": datetime.utcnow(),
    })

    session.pop(SESSION_APTITUDE_KEY, None)
    session.modified = True

    return jsonify({
        "score": correct,
        "total": total,
        "percentage": round((correct / total) * 100) if total else 0,
        "details": details,
    })


# ===============================
# PERSONALITY FIT MODULE
# No right/wrong answers — each option maps to a trait, and the result
# is whichever trait the user picked most often.
# ===============================
@skill_assessment_api.route("/personality/start", methods=["GET"])
def start_personality_test():
    if "user" not in session:
        return jsonify({"error": "Not logged in"}), 401

    questions = get_personality_questions()
    session[SESSION_PERSONALITY_KEY] = questions
    session.modified = True

    client_questions = [
        {"question": q["question"], "options": [o["text"] for o in q["options"]]}
        for q in questions
    ]
    return jsonify({"total": len(client_questions), "questions": client_questions})


@skill_assessment_api.route("/personality/submit", methods=["POST"])
def submit_personality_test():
    if "user" not in session:
        return jsonify({"error": "Not logged in"}), 401

    data = request.get_json() or {}
    user_answers = data.get("answers") or []
    questions = session.get(SESSION_PERSONALITY_KEY)

    if not questions:
        return jsonify({"error": "No active personality test. Start a new one first."}), 400

    trait_counts = {"Analytical": 0, "Creative": 0, "Collaborative": 0, "Leadership": 0}

    for i, q in enumerate(questions):
        chosen_text = user_answers[i] if i < len(user_answers) else None
        if not chosen_text:
            continue
        for opt in q["options"]:
            if opt["text"] == chosen_text:
                trait_counts[opt["trait"]] = trait_counts.get(opt["trait"], 0) + 1
                break

    dominant_trait = max(trait_counts, key=trait_counts.get) if any(trait_counts.values()) else "Analytical"
    total_answered = sum(trait_counts.values())

    skill_assessments_collection.insert_one({
        "user": session.get("user"),
        "type": "personality",
        "skill": "Personality Fit",
        "score": trait_counts[dominant_trait],
        "total": total_answered,
        "source": "offline-bank",
        "details": {"trait_counts": trait_counts, "dominant_trait": dominant_trait},
        "timestamp": datetime.utcnow(),
    })

    session.pop(SESSION_PERSONALITY_KEY, None)
    session.modified = True

    return jsonify({
        "dominant_trait": dominant_trait,
        "description": PERSONA_DESCRIPTIONS.get(dominant_trait, ""),
        "trait_counts": trait_counts,
    })


# ===============================
# GET /skill-assessment/history
# ===============================
@skill_assessment_api.route("/history", methods=["GET"])
def skill_assessment_history():
    if "user" not in session:
        return jsonify({"error": "Not logged in"}), 401

    records = list(
        skill_assessments_collection.find({"user": session["user"]}, {"_id": 0})
        .sort("timestamp", -1)
        .limit(20)
    )
    return jsonify({"history": records})


# ===============================
# GET /skill-assessment/dashboard
# Aggregated stats for the analytics dashboard. Reads ONLY this module's
# own skill_assessments_collection, and only the Programming/Skill test
# attempts (type == "skill") - no recommendation/roadmap data.
# ===============================
@skill_assessment_api.route("/dashboard", methods=["GET"])
def skill_assessment_dashboard():
    if "user" not in session:
        return jsonify({"error": "Not logged in"}), 401

    results = list(
        skill_assessments_collection.find(
            {"user": session["user"], "type": {"$in": ["skill", None]}}, {"_id": 0}
        ).sort("timestamp", -1)
    )

    if not results:
        return jsonify({"message": "No attempts yet", "skill_dashboard": [], "difficulty_chart": {}})

    skill_stats = {}
    difficulty_stats = {"Easy": {"total": 0, "correct": 0}, "Medium": {"total": 0, "correct": 0}, "Hard": {"total": 0, "correct": 0}}

    for r in results:
        skill = r.get("skill", "Unknown")
        details = r.get("details", [])
        correct = r.get("score", 0)
        total = r.get("total", len(details))
        incorrect = total - correct

        if skill not in skill_stats:
            skill_stats[skill] = {
                "skill_name": skill,
                "total_questions": total,
                "correct_questions": correct,
                "incorrect_questions": incorrect,
                "score": correct,
                "attempts": 1,
            }
            for q in details:
                diff = q.get("difficulty", "Medium")
                if diff in difficulty_stats:
                    difficulty_stats[diff]["total"] += 1
                    if q.get("is_correct"):
                        difficulty_stats[diff]["correct"] += 1
        else:
            skill_stats[skill]["attempts"] += 1

    diff_percentages = {}
    for d, counts in difficulty_stats.items():
        diff_percentages[d] = round((counts["correct"] / counts["total"]) * 100) if counts["total"] else 0

    return jsonify({
        "skill_dashboard": list(skill_stats.values()),
        "difficulty_chart": diff_percentages,
    })
