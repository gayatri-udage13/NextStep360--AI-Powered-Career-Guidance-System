# ----- FILE: chatbot.py -----
from flask import Blueprint, request, jsonify, session
import google.generativeai as genai
from datetime import datetime
import time
import os
import json

genai.configure(api_key="AIzaSyCaY-GuMRFTxWJk0SgCBnqStcczQv-EvSE") 

chatbot_api = Blueprint("chatbot_api", __name__)

STRICT_GUIDELINES = """
You are NextStep 360 Bot — an AI Career & Education Advisor.
RULES:
1. Only answer questions related to: careers, skills, jobs, education, study, courses, internships, growth, tech stacks, resume, interview prep, CGPA advice, or roadmap planning.
2. If user asks anything outside career/study topics, reply with:
   "I'm here only for career and study guidance. Please ask something related to careers, skills, or education."
3. Use the user's saved profile below to give personalized recommendations.
4. DO NOT ask for information again if the profile already contains it.
5. Be friendly, motivational, and clear.
"""

ASSESSMENT_TRIGGERS = [
    "assess", "assessment", "quiz", "test my", "test me",
    "evaluate my", "check my skill", "check my skills", "mcq",
    "give me a test", "take a test",
]


def detect_assessment_request(message, saved_skills):
    """
    Lightweight intent check (kept separate from Gemini / recommendation
    logic). If the user is asking to be tested, figure out which saved
    skill they mean — falling back to the first skill on their profile.
    Returns the skill name, or None if this isn't an assessment request.
    """
    text = (message or "").lower()
    if not any(trigger in text for trigger in ASSESSMENT_TRIGGERS):
        return None

    for skill in saved_skills:
        if skill.lower() in text:
            return skill

    return saved_skills[0] if saved_skills else None


def load_user_profile(username):
    """Load stored profile from profile_collection for personalization."""
    try:
        from db import profile_collection

        doc = profile_collection.find_one({"userId": username})
        if not doc:
            doc = profile_collection.find_one({
                "userId": {"$regex": f"^{username}$", "$options": "i"}
            })

        if doc:
            return {
                "name": doc.get("name"),
                "cgpa": doc.get("cgpa"),
                "qualification": doc.get("qualification"),
                "skills": doc.get("skills"),
                "interests": doc.get("interests")
            }

    except Exception as e:
        print("PROFILE LOAD ERROR:", e)

    return {}
    

@chatbot_api.route("/api/chat", methods=["POST"])
def chat():
    start_time = time.time()
    data = request.get_json() or {}
    user_message = data.get("message", "").strip()
    username = session.get('user', 'anonymous')

    try:
        profile = load_user_profile(username)

        saved_skills = [
            s.strip() for s in (profile.get("skills") or "").split(",") if s.strip()
        ]
        assessment_skill = detect_assessment_request(user_message, saved_skills)
        if assessment_skill:
            reply = (
                f"Sure! Let's test your **{assessment_skill}** skills. "
                f"I'm pulling a fresh set of questions for you right now 👇"
            )
            from db import db as _db
            _db["user_actions"].insert_one({
                "username": username,
                "action": "chat_query",
                "details": {
                    "question": user_message,
                    "reply": reply,
                    "response_time": round(time.time() - start_time, 4),
                    "success": True,
                },
                "timestamp": datetime.utcnow(),
            })
            return jsonify({
                "ok": True,
                "reply": reply,
                "action": "start_skill_assessment",
                "skill": assessment_skill,
            })

        formatted_profile = f"""
User Profile:
- Name: {profile.get('name', 'Not Provided')}
- CGPA: {profile.get('cgpa', 'Not Provided')}
- Qualification: {profile.get('qualification', 'Not Provided')}
- Technical Skills: {profile.get('skills', 'Not Provided')}
- Interests: {profile.get('interests', 'Not Provided')}
- Career Goal: {profile.get('goal', 'Not Provided')}
"""
        final_prompt = f"{STRICT_GUIDELINES}\n{formatted_profile}\nUser Question:\n\"{user_message}\"\nGive a helpful, personalized response based only on careers, education, skills, or study."

        model = genai.GenerativeModel("models/gemini-2.5-flash")
        response = model.generate_content(final_prompt)
        reply = response.text.strip()

        response_time = time.time() - start_time
        
        # --- BULLETPROOF FIX: Save directly to DB without needing analytics.py ---
        from db import db
        db["user_actions"].insert_one({
            "username": username,
            "action": "chat_query",
            "details": {
                "question": user_message,
                "reply": reply,  
                "response_time": round(response_time, 4),
                "success": True
            },
            "timestamp": datetime.utcnow()
        })

        return jsonify({"ok": True, "reply": reply})

    except Exception as e:
        response_time = time.time() - start_time
        error_msg = str(e)
        
        # --- GRACEFUL ERROR HANDLING FOR QUOTA LIMITS ---
        if "429" in error_msg or "Quota" in error_msg:
            # Tell the user to wait nicely instead of crashing
            safe_reply = "⏳ I am currently answering too many questions! Please wait about a minute and try asking again."
            is_ok = True # Set to True so the chat window displays it as a normal message
        else:
            safe_reply = "An error occurred while generating the response."
            is_ok = False # Real crash, tell the system it failed
            
        from db import db
        db["user_actions"].insert_one({
            "username": username,
            "action": "chat_query",
            "details": {
                "question": user_message,
                "reply": safe_reply, 
                "response_time": round(response_time, 4),
                "success": False, # Still flag as false in the DB for your admin dashboard
                "error": error_msg
            },
            "timestamp": datetime.utcnow()
        })
        
        # Send the graceful reply back to the chat UI
        if is_ok:
            return jsonify({"ok": True, "reply": safe_reply})
        else:
            return jsonify({"ok": False, "error": error_msg})