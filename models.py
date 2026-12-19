from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    avatar = db.Column(db.String(10), default="🦊")
    boss_level = db.Column(db.Integer, default=1)
    created_at = db.Column(db.DateTime, default=db.func.now())

    def set_password(self, pw):
        self.password_hash = generate_password_hash(pw)

    def check_password(self, pw):
        return check_password_hash(self.password_hash, pw)


class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(50))
    topic = db.Column(db.String(100), default="")
    difficulty = db.Column(db.String(20))
    qtype = db.Column(db.String(20), default="text")
    image_url = db.Column(db.String(500), default="")
    question = db.Column(db.Text)
    options = db.Column(db.JSON)
    correct = db.Column(db.Integer)


class Score(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), default="Guest")
    avatar = db.Column(db.String(10), default="🦊")
    score = db.Column(db.Integer)
    category = db.Column(db.String(50))
    badge = db.Column(db.String(50), default="Rookie")


class CustomQuiz(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(10), unique=True)
    title = db.Column(db.String(100))
    creator = db.Column(db.String(50), default="Anonymous")
    difficulty = db.Column(db.String(20), default="medium")
    questions = db.Column(db.JSON)


class StoryProgress(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    chapter_id = db.Column(db.Integer, nullable=False)
    completed = db.Column(db.Boolean, default=False)
    best_score = db.Column(db.Integer, default=0)


class QuestionStat(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    category = db.Column(db.String(50))
    correct_count = db.Column(db.Integer, default=0)
    total_count = db.Column(db.Integer, default=0)