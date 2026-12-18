from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from db import users_collection
from flask_bcrypt import Bcrypt
from traffic import log_event

bcrypt = Bcrypt()
auth = Blueprint('auth', __name__)

@auth.route('/auth', methods=['GET', 'POST'])
def auth_page():
    if request.method == 'POST':
        action = request.form.get("action")
        email = request.form.get("email")
        password = request.form.get("password")

        if action == "register":
            name = request.form.get("name")
            existing_user = users_collection.find_one({"email": email})
            if existing_user:
                flash("User already exists!")
                return redirect(url_for("auth.auth_page"))
            hashed_pw = bcrypt.generate_password_hash(password).decode('utf-8')
            users_collection.insert_one({"name": name, "email": email, "password": hashed_pw})
            log_event("register", user=name)
            flash("Registration successful! Please log in.")
            return redirect(url_for("auth.auth_page"))

        elif action == "login":
         user = users_collection.find_one({"email": email})
         if user:
            if user.get("is_banned", False):
                log_event("login_blocked", user=user.get("name"))
                flash("Your account is banned. Contact admin.")
                return redirect(url_for("auth.auth_page"))

            if bcrypt.check_password_hash(user['password'], password):
                session['user'] = user['name']
                log_event("login", user=user['name'])
                return redirect(url_for("home"))
        log_event("login_failed", user=email)
        flash("Invalid email or password!")

    return render_template('auth.html')

@auth.route('/logout')
def logout():
    log_event("logout")
    session.clear()
    return redirect(url_for('auth.auth_page'))
