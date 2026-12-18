from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017/")
db = client["nextstep360"]
users_collection = db["users"]
contacts_collection= db["contacts"]
profile_collection = db["profile"] 
broadcast_collection = db["broadcasts"]
posts_collection = db["posts"]
private_messages_collection = db["private_messages"]
courses_collection = db["courses"]
results_collection = db["results"]
skill_assessments_collection = db["skill_assessments"]
traffic_logs_collection = db["traffic_logs"]
traffic_logs_collection.create_index("timestamp")   # fast date-range queries for the admin chart
