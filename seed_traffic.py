# seed_traffic.py  (OPTIONAL - for demo / screenshots only)
# Fills the traffic_logs collection with sample data for the last 14 days
# so the Traffic Logs chart has something to show.
#
# Run once:   python seed_traffic.py
# Remove it:  python seed_traffic.py --clear     (deletes ALL traffic logs)
import random, sys
from datetime import datetime, timedelta
from db import traffic_logs_collection, users_collection

if "--clear" in sys.argv:
    n = traffic_logs_collection.delete_many({}).deleted_count
    print(f"Deleted {n} traffic log entries.")
    sys.exit()

names = [u.get("name") for u in users_collection.find({}, {"name": 1}) if u.get("name")] or ["Demo User"]
pages = ["/", "/dashboard", "/roadmaps", "/careers", "/Course", "/assessment", "/chatbot", "/analytics"]
now = datetime.utcnow()
docs = []

for day in range(14):
    base = now - timedelta(days=day)
    for _ in range(random.randint(8, 30)):                       # page visits
        docs.append({"event": "page_view", "user": random.choice(names + [None]),
                     "path": random.choice(pages), "ip": f"192.168.1.{random.randint(2, 60)}",
                     "browser": "Seeded sample", "timestamp": base - timedelta(minutes=random.randint(0, 1000))})
    for _ in range(random.randint(2, 8)):                        # logins
        docs.append({"event": "login", "user": random.choice(names), "path": "/auth",
                     "ip": f"192.168.1.{random.randint(2, 60)}", "browser": "Seeded sample",
                     "timestamp": base - timedelta(minutes=random.randint(0, 1000))})
    for _ in range(random.randint(0, 3)):                        # failed logins
        docs.append({"event": "login_failed", "user": "unknown@mail.com", "path": "/auth",
                     "ip": f"10.0.0.{random.randint(2, 30)}", "browser": "Seeded sample",
                     "timestamp": base - timedelta(minutes=random.randint(0, 1000))})

traffic_logs_collection.insert_many(docs)
print(f"Inserted {len(docs)} sample traffic events.")
