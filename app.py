from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from email.message import EmailMessage
import sqlite3, os, re, random, smtplib, time, math, threading

app = Flask(__name__)
currentdirectory = os.path.dirname(os.path.abspath(__file__))
app.secret_key = "VffM8JTkic"
app.config["PERMANENT_SESSION_LIFETIME"] = 60*60*24*7
#---Variables---
email_pattern = re.compile(r"^[a-zA-Z.]+@(student\.)?mmu\.edu\.my$")
username_pattern = re.compile(r"^[a-zA-Z0-9_]+$")
#backend to prevent spamming code emails
resend_lock = threading.Lock()
lastcode_sent = {}
otp_tries = {}

#---Put all functions here---
#Check email function, is not None is so that return is boolean
def verify_email(email):
    return email_pattern.fullmatch(email.strip()) is not None
#check username only contains alphabets, numbers, underscore and period 
def verify_username(username):
    return username_pattern.fullmatch(username.strip()) is not None
#check username have at least a letter cause they can do ______ and it still works
def verify_username_has_letter(username):
    return bool(re.search(r"[a-zA-Z]", username))
#initiate database (create database table and file if currently it doesnt exists)
def init_database():
    connection = sqlite3.connect("database.db")

    connection.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            email TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT "user"
        )
    """)
#generate otp code
def gen_OTP():
    OTP = ""
    for i in range(6):
        OTP += str(random.randint(0,9))
    return OTP
#send code by email
def send_OTP(OTP,email):
    server = smtplib.SMTP('smtp.gmail.com', 587)
    server.starttls()

    server.login("mmulostlink@gmail.com", "ypdy qhxr zxnl uvuy")
    msg = EmailMessage()
    msg["Subject"] = "Your MMU LostLink Verification Code"
    msg["From"] = "MMU LostLink <mmulostlink@gmail.com>"
    msg["To"] = email
    msg["Reply-To"] = "noreply@gmail.com"
    msg.set_content(f"Your verification code is: {OTP}\n\nThis code expires in 5 minutes.\n\n\n(Ignore this message if you didn't request this.)")
    server.send_message(msg)
#set a user become admin
def setadmin():
    connection = sqlite3.connect("database.db")

    connection.execute(
        "UPDATE users SET role = ? WHERE username = ?",("admin", "jimlong")
    )
    connection.commit()
    connection.close()
def setTestUser():
    connection = sqlite3.connect("database.db")
    connection.execute(
        """
        INSERT INTO users (username, email, password, role)
        VALUES (?, ?, ?, ?)
        """,
        (
            "testuser","testuser@mmu.edu.my",generate_password_hash("testpassword"),"user",
        ),
    )

    connection.commit()
    connection.close()

#HOMEPAGE ROUTE
@app.route("/")
def home():
    return render_template("index.html")


#SIGN UP ROUTE i haven't finish this
@app.route("/signup",methods=["POST","GET"])
def signup():
    #Variables
    user_input = {}
    errors = {}

    if request.method == "GET":
        return render_template("signup.html", errors=errors, user_input=user_input)

    if request.method == "POST":
        Username = request.form.get("Username")
        Email = request.form.get("Email")
        Password = request.form.get("Password")
        cPassword = request.form.get("cPassword")

        if not Username:
            errors["Username"] = "Username is required."
        elif len(Username) < 5:
            errors["Username"] = "Username must be at least 5 characters."
        elif len(Username) > 20:
            errors["Username"] = "Username must not exceed 20 characters."
        elif verify_username(Username) == False:
            errors["Username"] = "Username can only contain alphabets, numbers and underscores."
        elif verify_username_has_letter(Username) == False:
            errors["Username"] = "Username must contain at least one letter."
        
        if not Email:
            errors["Email"] = "Email is required."
        elif verify_email(Email) == False:
            errors["Email"] = "Invalid email. Please use MMU email address."

        if not Password:
            errors["Password"] = "Password is required."
        elif len(Password) < 8:
            errors["Password"] = "Password must be at least 8 characters"

        if not cPassword:
            errors["cPassword"] = "Please confirm your password."
        elif Password != cPassword:
            errors["cPassword"] = "Password do not match."

        if errors:
            return render_template("signup.html", errors=errors, user_input=request.form)
        
        init_database()

        connection = sqlite3.connect("database.db")
        user = connection.execute("SELECT * FROM users WHERE username = ? OR email = ?", (Username, Email)).fetchone()
        connection.close()

        if user:
            errors["Username"] = "Username or email is already registered"
            return render_template("signup.html", errors=errors, user_input=request.form)
        session["otp_purpose"] = "signup"
        OTP = gen_OTP()
        session["OTP_code"] = OTP
        session["otp_timelimit"] = time.time()
        lastcode_sent[Email] = time.time()
        send_OTP(OTP, Email)
        otp_tries[Email] = 0
        session["Username"] = Username
        session["user_email"] = Email
        session["Password"] = Password
        session.modified = True
        return redirect(url_for("enterOTP"))

@app.route("/login",methods=["POST","GET"])
def login():
    #Variables
    user_input = {}
    errors = {}

    if request.method == "GET":
        return render_template("login.html", errors=errors, user_input=user_input)
    
    if request.method == "POST":
        Username_or_email = request.form.get("Username_or_email")
        input_password = request.form.get("Password")

        if not Username_or_email:
            errors["Username_or_email"] = "Please enter your username or MMU email."

        if not input_password:
            errors["Password"] = "Pleaser enter your password."

        if errors:
            return render_template("login.html", errors=errors, user_input=request.form)
        
        init_database()
        connection = sqlite3.connect("database.db")
        user = connection.execute("SELECT * FROM users WHERE username = ? OR email = ?", (Username_or_email, Username_or_email)).fetchone()
        connection.close()
        if user:
            if check_password_hash(user[3], input_password):
                session["otp_purpose"] = "login"
                email = user[2]
                session["user_email"] = email
                OTP = gen_OTP()
                session["OTP_code"] = OTP
                session["otp_timelimit"] = time.time()
                lastcode_sent[email] = time.time()
                send_OTP(OTP, email)
                otp_tries[email] = 0
    
            else:
                errors["Password"] = "Incorrect password."
        else:
            errors["Username_or_email"] = f"No username or email with '{Username_or_email}' was found"
        
        if errors:
            return render_template("login.html", errors=errors, user_input=request.form)
        
    return redirect(url_for("enterOTP"))

@app.route("/OTP",methods=["POST","GET"])  
def enterOTP():
    errors = {}
    OTP = session.get("OTP_code")
    email = session.get("user_email")
    resend_msg = session.pop("resend_msg", None)
    print(OTP)
    if resend_msg:
        errors["resend"] = resend_msg
    #prevents users to enter enterOTP for no reason
    if "user_email" not in session:
        return redirect(url_for("login"))
        
    if request.method == "GET":
        return render_template("OTP.html", errors=errors)

    if request.method == "POST":
        input_otp = request.form.get("OTP")
        time_limit = session.get("otp_timelimit")

        if otp_tries.get(email, 0) > 5:
            session.pop("OTP_code", None)
            errors["otp"] = "Too many attempts, please resend a new code."

        elif time_limit is None or OTP is None:
            errors["otp"] = "Your verification code has expired. Please request a new one."

        elif time.time() - time_limit > 300:
            session.pop("OTP_code", None)
            session.pop("otp_timelimit", None)
            errors["otp"] = "Your verification code has expired. Please request a new one."

        elif not input_otp:
            errors["otp"] = "Please enter your verification code."

        elif session["OTP_code"] == input_otp:
            purpose = session.get("otp_purpose")
        else:
            otp_tries[email] = otp_tries.get(email, 0) + 1
            errors["otp"] = "Wrong verification code."

        if errors:
            return render_template("OTP.html", errors=errors)

        if purpose == "login":
            session.pop("OTP_code", None)
            session.pop("otp_timelimit", None)
            session["logged_email"] = session.get("user_email", None)
            session.pop("user_email", None)
            session.permanent = True
            return "success login"

        if purpose == "reset":
            session.pop("OTP_code", None)
            session.pop("otp_timelimit", None)
            session["otp_verified"] = True
            return redirect(url_for("new_pass"))

        if purpose == "signup":
            init_database()
            Password = session["Password"]
            Username = session["Username"]
            Email = session["user_email"]
            connection = sqlite3.connect("database.db") 
            hashed = generate_password_hash(Password)
            connection.execute(
                "INSERT INTO users (username, email, password) VALUES (?, ?, ?)",
                (Username, Email, hashed),
            )
            connection.commit()
            connection.close
            session["logged_email"] = session.get("user_email", None)
            session.pop("OTP_code", None)
            session.pop("otp_timelimit", None)
            session.pop("user_email", None)
            session.pop("Password", None)
            session.pop("Username", None)
            session.permanent = True
            return "homepage"
    
@app.route("/resend",methods=["POST"])
def resendcode():
    errors = {}
    email = session["user_email"]
    time_before = lastcode_sent.get(email, 0)

    connection = sqlite3.connect("database.db")
    user = connection.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    connection.close()
    with resend_lock:
        if time.time() - time_before >= 60:
            session["otp_timelimit"] = time.time()
            lastcode_sent[email] = time.time()
            if user:
                OTP = gen_OTP()
                session["OTP_code"] = OTP
                send_OTP(OTP, email)
                otp_tries[email] = 0
        else:
            leftover_time = 60 - (time.time() - time_before)
            session["resend_msg"] = math.ceil(leftover_time)
        
        
        return redirect(url_for("enterOTP"))

@app.route("/forgot",methods=["POST", "GET"])
def forgot():
    errors = {}
    if request.method == "GET":
        return render_template("forgot.html", errors=errors)
    
    if request.method == "POST":
        Email = request.form.get("Email")
        session["user_email"] = Email

        if not Email:
            errors["Email"] = "Email is required."
        elif verify_email(Email) == False:
            errors["Email"] = "Invalid email."
        
        if errors:
            return render_template("forgot.html", errors=errors)
        session["otp_verified"] = False
        session["otp_purpose"] = "reset"

        connection = sqlite3.connect("database.db")
        user = connection.execute("SELECT * FROM users WHERE email = ?", (Email,)).fetchone()
        connection.close()
        if user:
            OTP = gen_OTP()
            session["OTP_code"] = OTP
            session["otp_timelimit"] = time.time()
            lastcode_sent[Email] = time.time()
            send_OTP(OTP, Email)
            otp_tries[Email] = 0

        return redirect(url_for("enterOTP"))

@app.route("/new",methods=["POST", "GET"])
def new_pass():
    errors = {}
    email = session["user_email"]
    connection = sqlite3.connect("database.db")
    user = connection.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    connection.close()

    if "user_email" not in session or session.get("otp_purpose") != "reset" or session.get("otp_verified") != True or not user:
        return redirect(url_for("home"))

    
    if request.method == "GET":
        return render_template("new_pass.html", errors=errors)
    if request.method == "POST":
        Password = request.form.get("Password")
        cPassword = request.form.get("cPassword")

        if not Password:
            errors["Password"] = "Password is required."
        elif len(Password) < 8:
            errors["Password"] = "Password must be at least 8 characters"
    
        if not cPassword:
            errors["cPassword"] = "Please confirm your password."
        elif Password != cPassword:
            errors["cPassword"] = "Password is incorrect."

        if errors:
            return render_template("new_pass.html", errors=errors)

        hashed = generate_password_hash(Password)
        with sqlite3.connect("database.db") as connection:
            connection.execute("UPDATE users SET password = ? WHERE email = ?",(hashed, email),)
            session.pop("user_email", None)
            session.pop("otp_purpose", None)
            session.pop("otp_verified", None)
            flash("Successfully created a new password.")
        return redirect(url_for("login"))

@app.route("/admin",methods=["GET"])
def admin():
    if "logged_email" not in session:
        return redirect(url_for("home"))
    connection = sqlite3.connect("database.db")
    users = connection.execute("SELECT role FROM users where email = ?",(session["logged_email"],)).fetchone()
    if users is None or users[0] != "admin":
        return redirect(url_for("home"))
    
    users = connection.execute("SELECT id, username, email, role FROM users").fetchall()
    connection.close()

    return render_template("admin.html", users=users)

@app.route("/admin/users",methods=["GET"])
def admin_users():

    if "logged_email" not in session:
        return redirect(url_for("home"))
    
    connection = sqlite3.connect("database.db")

    users = connection.execute("SELECT role FROM users where email = ?",(session["logged_email"],)).fetchone()
    
    if users is None or users[0] != "admin":
        connection.close()
        return redirect(url_for("home"))

    users = connection.execute("SELECT id, username, email, role FROM users").fetchall()
    connection.close()

    return render_template("admin_users.html", users=users)

@app.route("/admin/users/<int:uid>/role", methods=["POST"])
def update_user_role(uid):
    if "logged_email" not in session:
        return redirect(url_for("home"))
    
    new_role = request.form.get("role")
    
    connection = sqlite3.connect("database.db")
    user = connection.execute("SELECT role FROM users WHERE email = ?",(session["logged_email"],)).fetchone()
   
    if user is None or user[0] != "admin":
        connection.close()
        return redirect(url_for("home"))

    connection.execute("UPDATE users SET role = ? WHERE id = ?",(new_role, uid))
    connection.commit()
    connection.close()
    return redirect(url_for("admin_users"))

if __name__ == "__main__":
    app.run(debug=True)