from flask import Flask, render_template, redirect, session
from flask import jsonify, request
from extensions import socketio
from db import db, users_collection, private_messages_collection
from flask_cors import CORS
from auth import auth
from flask_socketio import join_room
from datetime import datetime
from chatbot import chatbot_api
from admin_auth import admin_auth
from admin_api import admin_api
from contact_api import contact_api
from profile_api import profile_api
from community_routes import community_routes
from posts_api import posts_api
import os
from werkzeug.utils import secure_filename
from courses_api import courses_api
from skill_assessment_api import skill_assessment_api
from traffic import register_traffic_logging

active_connections = {}

app = Flask(__name__)

socketio.init_app(app)
UPLOAD_FOLDER = "static/uploads"
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

CORS(app, supports_credentials=True)

app.secret_key = "your_secret_key"
users_collection.update_many({}, {"$set": {"status": "offline"}})

app.register_blueprint(auth)
app.register_blueprint(chatbot_api)
app.register_blueprint(admin_auth)
app.register_blueprint(admin_api)
app.register_blueprint(contact_api)
app.register_blueprint(profile_api)
app.register_blueprint(community_routes)
app.register_blueprint(posts_api)
app.register_blueprint(courses_api, url_prefix="/api")
app.register_blueprint(skill_assessment_api)
register_traffic_logging(app)   # records page visits for the admin Traffic Logs panel

# ===============================
# ONLINE COUNT FUNCTION
# ===============================
def emit_online_count():
    count = users_collection.count_documents({"status": "online"})
    socketio.emit("online_count", {"count": count})

# ===============================
# SOCKET CONNECT
# ===============================
@socketio.on("connect")
def handle_connect():
    email = session.get("user")
    if not email:
        return

    join_room(email)
    active_connections[email] = active_connections.get(email, 0) + 1

    if active_connections[email] == 1:
        users_collection.update_one(
            {"email": email},
            {"$set": {"status": "online"}}
        )

    emit_online_count()

# ===============================
# SOCKET DISCONNECT
# ===============================
@socketio.on("disconnect")
def handle_disconnect():
    email = session.get("user")
    if not email:
        return

    if email in active_connections:
        active_connections[email] -= 1

        if active_connections[email] <= 0:
            users_collection.update_one(
                {"email": email},
                {"$set": {"status": "offline"}}
            )
            del active_connections[email]

    emit_online_count()

@socketio.on("private_message")
def handle_private_message(data):
    sender = session.get("user")
    receiver = data.get("receiver")
    message = data.get("message")

    if not sender or not receiver or not message:
        return

    # 🔥 Save to DB AND store result
    inserted = private_messages_collection.insert_one({
        "sender": sender,
        "receiver": receiver,
        "message": message,
        "timestamp": datetime.utcnow()
    })

    # ✅ Create message object WITH ID
    message_data = {
        "id": str(inserted.inserted_id),   # ✅ now this works
        "sender": sender,
        "receiver": receiver,
        "message": message,
        "time": datetime.utcnow().strftime("%H:%M")
    }

    # Send to sender
    socketio.emit("new_message", message_data, room=sender)

    # Send to receiver
    socketio.emit("new_message", message_data, room=receiver)

@app.route('/')
def home():
    if 'user' in session:
        return render_template('index.html', username=session['user'])
    return render_template('auth.html')

@app.route('/roadmaps')
def roadmaps():
    if 'user' not in session:
        return redirect('/login')
    
    username = session['user']
    return render_template('roadmaps.html', username=username)

@app.route('/intro')
def intro():
    if 'user' in session:
        return render_template('intro.html', username=session['user'])
    return redirect('/')

@app.route('/chatbot')
def chatbot():
    if 'user' in session:
        return render_template('chatbot.html', username=session['user'])
    return redirect('/')

@app.route('/careers')
def careers():
    if 'user' in session:
        return render_template('careers.html', username=session['user'])
    return redirect('/')

@app.route('/Course')
def course():
    if 'user' in session:
        return render_template('Course.html', username=session['user'])
    return redirect('/')

@app.route('/analytics')
def analytics():
    if 'user' in session:
        return render_template('analytics.html', username=session['user'])
    return redirect('/')

@app.route('/assessment')
def assessment():
    if 'user' in session:
        return render_template('assessment.html', username=session['user'])
    return redirect('/')

@app.route('/dashboard')
def dashboard():
    if 'user' in session:
        return render_template('dashboard.html', username=session['user'])
    return redirect('/')

@app.route('/Community')
def community():
    if 'user' in session:
        return render_template('Community.html', username=session['user'])
    return redirect('/')

@app.route("/get_online_users")
def get_online_users():
    count = users_collection.count_documents({"status": "online"})
    return jsonify({"count": count})

@app.route("/get_members")
def get_members():
    users = list(users_collection.find({}, {"password": 0}))
    for u in users:
        u["_id"] = str(u["_id"])
    return jsonify(users)

@app.route("/api/chat/messages/<username>")
def get_messages(username):
    if "user" not in session:
        return jsonify([])

    current_user = session["user"]

    messages = list(private_messages_collection.find({
        "$or": [
            {"sender": current_user, "receiver": username},
            {"sender": username, "receiver": current_user}
        ]
    }).sort("timestamp", 1))

    formatted = []
    for m in messages:
        formatted.append({
            "id": str(m["_id"]),  # add this
            "sender": m["sender"],
            "message": m["message"],
            "time": m["timestamp"].strftime("%H:%M")
        })

    return jsonify(formatted)

@app.route("/login", methods=["POST"])
def login():
    data = request.form
    email = data.get("email")
    password = data.get("password")

    user = users_collection.find_one({
        "email": email,
        "password": password
    })

    if user:
        session["user"] = email   # store email in session

        users_collection.update_one(
            {"email": email},
            {"$set": {"status": "online"}}
        )

        return redirect("/Community")

    return "Invalid login"

@app.route("/logout")
def logout():
    email = session.get("user")

    if email:
        users_collection.update_one(
            {"email": email},
            {"$set": {"status": "offline"}}
        )

    session.clear()
    return redirect("/")

if __name__ == "__main__":
    socketio.run(app, debug=True, allow_unsafe_werkzeug=True)