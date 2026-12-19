import json
from app import app
from models import db, Question

with app.app_context():
    db.create_all()
    if Question.query.count() == 0:
        with open('questions.json', 'r', encoding='utf-8') as f:
            data = json.load(f)
        for q in data:
            db.session.add(Question(
                category=q['category'],
                difficulty=q['difficulty'],
                question=q['question'],
                options=q['options'],
                correct=q['correct']
            ))
        db.session.commit()
        print(f"✅ {len(data)} questions seeded!")
    else:
        print(f"⚠️ Already seeded ({Question.query.count()} questions).")