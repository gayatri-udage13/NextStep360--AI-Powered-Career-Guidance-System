from statistics import mean
from db import db, profile_collection, skill_assessments_collection
from profile_api import tokenize, normalize_skill

# Yahan un accounts ke naam likho jo test/demo ke the (unhe hata dena hai)
EXCLUDE = {"anonymous", "admin"}

chats = [c for c in db["user_actions"].find({"action": "chat_query"})
         if c.get("username") not in EXCLUDE]

times = [c["details"]["response_time"] for c in chats
         if c.get("details", {}).get("success") and "response_time" in c["details"]]
success = [c for c in chats if c.get("details", {}).get("success")]

print("Chatbot users:", len({c["username"] for c in chats}))
print("Total questions:", len(chats))
print("Mean response time (s):", round(mean(times), 2) if times else "no data")
print("Success rate (%):", round(100 * len(success) / len(chats), 1) if chats else "no data")

quiz = [q for q in skill_assessments_collection.find({"type": "skill"})
        if q.get("user") not in EXCLUDE]
pcts = [100 * q["score"] / q["total"] for q in quiz if q.get("total")]
print("Mean skill-quiz score (%):", round(mean(pcts), 1) if pcts else "no data")

latest = {}
for q in sorted(quiz, key=lambda x: x["timestamp"]):
    if q.get("total"):
        latest[(q["user"], normalize_skill(q["skill"]))] = 100 * q["score"] / q["total"]

declared, tested, verified = [], [], []
for p in profile_collection.find({}):
    user = p.get("userId")
    if user in EXCLUDE:
        continue
    skills = {normalize_skill(t) for t in tokenize(p.get("skills") or "")}
    skills.discard("")
    if not skills:
        continue
    t = [s for s in skills if (user, s) in latest]
    v = [s for s in t if latest[(user, s)] >= 70]
    declared.append(len(skills)); tested.append(len(t)); verified.append(len(v))

print("Students with profiles:", len(declared))
print("Mean declared skills:", round(mean(declared), 1) if declared else "no data")
print("Mean skills tested:", round(mean(tested), 1) if tested else "no data")
print("Mean skills verified (>=70%):", round(mean(verified), 1) if verified else "no data")