from flask import Flask, request, jsonify, session
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from datetime import timedelta
import uuid
from datetime import datetime, timedelta

app = Flask(__name__)
CORS(app, supports_credentials=True)

# Secret key for session
app.secret_key = "secret123"
app.permanent_session_lifetime = timedelta(days=7)

# ================= DATABASE =================
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)
reset_tokens = {}

# ================= MODELS =================
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    email = db.Column(db.String(100), unique=True)
    password = db.Column(db.String(100))


class Opportunity(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer)   # 🔥 IMPORTANT (link to user)
    name = db.Column(db.String(200))
    duration = db.Column(db.String(50))
    startDate = db.Column(db.String(50))
    description = db.Column(db.Text)
    skills = db.Column(db.Text)
    category = db.Column(db.String(100))
    futureOpportunities = db.Column(db.Text)
    maxApplicants = db.Column(db.Integer)


# ================= INIT DB =================
with app.app_context():
    db.create_all()


# ================= SIGNUP =================
@app.route('/api/signup', methods=['POST'])
def signup():
    data = request.get_json()

    name = data.get('name')
    email = data.get('email')
    password = data.get('password')
    confirm = data.get('confirmPassword')

    if not all([name, email, password, confirm]):
        return jsonify({"success": False, "message": "All fields required"}), 400

    if password != confirm:
        return jsonify({"success": False, "message": "Passwords do not match"}), 400

    if len(password) < 8:
        return jsonify({"success": False, "message": "Password must be at least 8 characters"}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({"success": False, "message": "Email already exists"}), 400

    user = User(name=name, email=email, password=password)
    db.session.add(user)
    db.session.commit()

    return jsonify({"success": True})


# ================= FORGOT PASSWORD =================
@app.route('/api/forgot-password', methods=['POST'])
def forgot_password():
    data = request.get_json()
    email = data.get('email')

    user = User.query.filter_by(email=email).first()

    if user:
        token = str(uuid.uuid4())
        reset_tokens[token] = {
            "user_id": user.id,
            "expires": datetime.utcnow() + timedelta(hours=1)
        }

        # For now just print reset link (as per task requirement)
        print("RESET LINK:", f"http://localhost:5000/reset/{token}")

    return jsonify({"message": "If email exists, reset link sent"})


#
# ================= RESET PASSWORD =================
@app.route('/api/reset-password/<token>', methods=['POST'])
def reset_password(token):
    data = request.get_json()
    new_password = data.get('password')
    confirm = data.get('confirmPassword')

    # Basic validation
    if not new_password or not confirm:
        return jsonify({"success": False, "message": "All fields required"}), 400

    if new_password != confirm:
        return jsonify({"success": False, "message": "Passwords do not match"}), 400

    if len(new_password) < 8:
        return jsonify({"success": False, "message": "Password must be at least 8 characters"}), 400

    token_data = reset_tokens.get(token)

    if not token_data:
        return jsonify({"success": False, "message": "Invalid or expired link"}), 400

    # Check expiry
    if datetime.utcnow() > token_data["expires"]:
        reset_tokens.pop(token, None)
        return jsonify({"success": False, "message": "Link expired"}), 400

    user = User.query.get(token_data["user_id"])

    if not user:
        return jsonify({"success": False, "message": "User not found"}), 404

    # Update password
    user.password = new_password
    db.session.commit()

    # Invalidate token after use
    reset_tokens.pop(token, None)

    return jsonify({"success": True, "message": "Password reset successful"})

# ================= LOGIN =================
@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json()

    email = data.get('email')
    password = data.get('password')

    user = User.query.filter_by(email=email).first()

    if user and user.password == password:
        remember = data.get('remember', False)
        session['user_id'] = user.id
        session.permanent = remember
        return jsonify({"success": True})
    else:
        return jsonify({"success": False, "message": "Invalid email or password"}), 401


# ================= LOGOUT =================
@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({"success": True})


# ================= CREATE OPPORTUNITY =================
@app.route('/api/opportunities', methods=['POST'])
def create_opportunity():

    if 'user_id' not in session:
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    data = request.get_json()

    required_fields = ['name', 'duration', 'startDate', 'description', 'category']

    if not all(data.get(field) for field in required_fields):
        return jsonify({"success": False, "message": "Missing required fields"}), 400

    valid_categories = ["Technology", "Business", "Design", "Marketing", "Data Science", "Other"]

    if data.get('category') not in valid_categories:
        return jsonify({"success": False, "message": "Invalid category"}), 400

    try:
        opp = Opportunity(
            user_id=session['user_id'],   # 🔥 LINK TO USER
            name=data.get('name'),
            duration=data.get('duration'),
            startDate=data.get('startDate'),
            description=data.get('description'),
            skills=','.join(data.get('skills', [])),
            category=data.get('category'),
            futureOpportunities=data.get('futureOpportunities'),
            maxApplicants=int(data.get('maxApplicants')) if data.get('maxApplicants') else 0
        )

        db.session.add(opp)
        db.session.commit()

        return jsonify({"success": True})

    except Exception as e:
        print("ERROR:", e)
        return jsonify({"success": False, "message": "Server error"}), 500


# ================= GET OPPORTUNITIES =================
@app.route('/api/opportunities', methods=['GET'])
def get_opportunities():

    if 'user_id' not in session:
        return jsonify([])

    opps = Opportunity.query.filter_by(user_id=session['user_id']).all()

    return jsonify([
        {
            "id": o.id,
            "name": o.name,
            "duration": o.duration,
            "startDate": o.startDate,
            "description": o.description,
            "skills": o.skills.split(',') if o.skills else [],
            "category": o.category,
            "futureOpportunities": o.futureOpportunities,
            "maxApplicants": o.maxApplicants
        }
        for o in opps
    ])


# ================= DELETE =================
@app.route('/api/opportunities/<int:id>', methods=['DELETE'])
def delete_opportunity(id):

    if 'user_id' not in session:
        return jsonify({"success": False}), 401

    opp = Opportunity.query.filter_by(id=id, user_id=session['user_id']).first()

    if not opp:
        return jsonify({"success": False}), 404

    db.session.delete(opp)
    db.session.commit()

    return jsonify({"success": True})


# ================= UPDATE =================
@app.route('/api/opportunities/<int:id>', methods=['PUT'])
def update_opportunity(id):

    if 'user_id' not in session:
        return jsonify({"success": False}), 401

    data = request.get_json()

    opp = Opportunity.query.filter_by(id=id, user_id=session['user_id']).first()

    if not opp:
        return jsonify({"success": False}), 404

    opp.name = data.get('name')
    opp.duration = data.get('duration')
    opp.startDate = data.get('startDate')
    opp.description = data.get('description')
    opp.skills = ','.join(data.get('skills', []))
    opp.category = data.get('category')
    opp.futureOpportunities = data.get('futureOpportunities')
    opp.maxApplicants = int(data.get('maxApplicants')) if data.get('maxApplicants') else 0

    db.session.commit()

    return jsonify({"success": True})


# ================= RUN =================
if __name__ == '__main__':
    app.run(debug=True)