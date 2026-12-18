from flask import Blueprint, request, jsonify, session, current_app
from db import posts_collection
from bson import ObjectId
from datetime import datetime
from werkzeug.utils import secure_filename
import os

posts_api = Blueprint("posts_api", __name__)

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "mp4", "webm", "mov"}


# ===============================
# HELPER FUNCTION
# ===============================
def allowed_file(filename):
    return "." in filename and \
           filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


# ===============================
# CREATE POST
# ===============================
@posts_api.route("/api/posts/create", methods=["POST"])
def create_post():

    if "user" not in session:
        return jsonify({"error": "Not logged in"}), 401

    text = request.form.get("text")
    media = request.files.get("media")

    username = session["user"]

    media_url = None
    media_type = None

    # ===== HANDLE FILE UPLOAD =====
    if media and media.filename != "":
        if not allowed_file(media.filename):
            return jsonify({"error": "Invalid file type"}), 400

        filename = secure_filename(media.filename)

        # ✅ Safe upload folder using project root
        upload_folder = os.path.join(current_app.root_path, "static", "uploads")
        os.makedirs(upload_folder, exist_ok=True)

        filepath = os.path.join(upload_folder, filename)
        media.save(filepath)

        # URL used by frontend
        media_url = "/static/uploads/" + filename

        if media.mimetype.startswith("image"):
            media_type = "image"
        elif media.mimetype.startswith("video"):
            media_type = "video"

    post = {
        "username": username,
        "text": text,
        "media_url": media_url,
        "media_type": media_type,
        "likes": [],
        "comments": [],
        "created_at": datetime.utcnow()
    }

    posts_collection.insert_one(post)

    return jsonify({"success": True})


# ===============================
# GET ALL POSTS
# ===============================
@posts_api.route("/api/posts/all")
def get_all_posts():

    posts = list(posts_collection.find().sort("created_at", -1))

    for p in posts:
        p["_id"] = str(p["_id"])
        p["likes"] = p.get("likes", [])
        p["comments"] = p.get("comments", [])
        p["media_url"] = p.get("media_url")
        p["media_type"] = p.get("media_type")

    return jsonify(posts)


# ===============================
# GET MY POSTS
# ===============================
@posts_api.route("/api/posts/my")
def get_my_posts():

    if "user" not in session:
        return jsonify([])

    username = session["user"]

    posts = list(posts_collection.find(
        {"username": username}
    ).sort("created_at", -1))

    for p in posts:
        p["_id"] = str(p["_id"])
        p["likes"] = p.get("likes", [])
        p["comments"] = p.get("comments", [])
        p["media_url"] = p.get("media_url")
        p["media_type"] = p.get("media_type")

    return jsonify(posts)


# ===============================
# LIKE / UNLIKE POST
# ===============================
@posts_api.route("/api/posts/like/<id>", methods=["POST"])
def like_post(id):

    if "user" not in session:
        return jsonify({"error": "Not logged in"}), 401

    username = session["user"]

    try:
        post = posts_collection.find_one({"_id": ObjectId(id)})
    except:
        return jsonify({"error": "Invalid ID"}), 400

    if not post:
        return jsonify({"error": "Post not found"}), 404

    if username in post.get("likes", []):
        posts_collection.update_one(
            {"_id": ObjectId(id)},
            {"$pull": {"likes": username}}
        )
    else:
        posts_collection.update_one(
            {"_id": ObjectId(id)},
            {"$push": {"likes": username}}
        )

    return jsonify({"success": True})


# ===============================
# ADD COMMENT
# ===============================
@posts_api.route("/api/posts/comment/<id>", methods=["POST"])
def add_comment(id):

    if "user" not in session:
        return jsonify({"error": "Not logged in"}), 401

    data = request.json
    text = data.get("text")

    if not text:
        return jsonify({"error": "Empty comment"}), 400

    username = session["user"]

    comment = {
        "username": username,
        "text": text,
        "created_at": datetime.utcnow()
    }

    try:
        posts_collection.update_one(
            {"_id": ObjectId(id)},
            {"$push": {"comments": comment}}
        )
    except:
        return jsonify({"error": "Invalid ID"}), 400

    return jsonify({"success": True})


# ===============================
# LOAD COMMENTS
# ===============================
@posts_api.route("/api/posts/comments/<id>")
def load_comments(id):

    try:
        post = posts_collection.find_one({"_id": ObjectId(id)})
    except:
        return jsonify([])

    if not post:
        return jsonify([])

    return jsonify(post.get("comments", []))
