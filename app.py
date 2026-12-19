import os

# Eventlet only in production (Render pe PORT set hota hai)
if os.environ.get('PORT'):
    import eventlet
    eventlet.monkey_patch()

import json
import random
from functools import wraps
from flask import Flask, render_template, request, jsonify, session, redirect, send_from_directory
from werkzeug.middleware.proxy_fix import ProxyFix
from dotenv import load_dotenv
from groq import Groq
from flask_socketio import SocketIO, join_room, leave_room, emit
from models import db, Question, Score, CustomQuiz, User, StoryProgress, QuestionStat

load_dotenv()

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///quiz.db'
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-change-me')

# Render reverse proxy ke liye — HTTPS origin detect karne ke liye
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

# Session cookie settings — Render (HTTPS) vs local (HTTP)
if os.environ.get('RENDER') or os.environ.get('PORT'):
    app.config['SESSION_COOKIE_SECURE'] = True
    app.config['SESSION_COOKIE_SAMESITE'] = 'None'
else:
    app.config['SESSION_COOKIE_SECURE'] = False
    app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_HTTPONLY'] = True

db.init_app(app)

socketio = SocketIO(app, cors_allowed_origins="*",
                    async_mode='eventlet' if os.environ.get('PORT') else None)

groq_client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

rooms = {}

DIFFICULTY_CONFIG = {
    'easy':    {'timer': 20, 'multiplier': 1.0, 'label': 'EASY'},
    'medium':  {'timer': 15, 'multiplier': 1.5, 'label': 'MEDIUM'},
    'hard':    {'timer': 10, 'multiplier': 2.0, 'label': 'HARD'},
    'extreme': {'timer': 7,  'multiplier': 3.0, 'label': 'EXTREME'},
}

AVATARS = ['🦊', '🐯', '🚀', '🧠', '👾', '🐉', '🦁', '🐼', '🦄', '⚡', '🔥', '🎯', '🐺', '🦉']

BOSS_TEMPLATES = [
    {"name": "Shadow Wraith", "emoji": "👤", "base_hp": 800,
     "taunt": "Tumhari knowledge chhoti hai!", "theme": "dark fantasy & mythology"},
    {"name": "Code Demon", "emoji": "👹", "base_hp": 1100,
     "taunt": "Bugs ke saath khelna band karo!", "theme": "coding & computer science"},
    {"name": "Neon Reaper", "emoji": "💀", "base_hp": 1400,
     "taunt": "Main tumhare sapno me bhi aata hun!", "theme": "sci-fi & space science"},
    {"name": "Quantum Titan", "emoji": "🌌", "base_hp": 1700,
     "taunt": "Matter, energy, time — sab mere control me hai!", "theme": "physics & space"},
    {"name": "Void Emperor", "emoji": "👑", "base_hp": 2000,
     "taunt": "Main sabka aakhri boss hun. Tumhara end yahan hai!", "theme": "world history & general knowledge"},
]

STORY_CHAPTERS = [
    {
        "id": 1, "title": "The Lost Signal", "emoji": "📡",
        "theme": "Space & Science", "questions_count": 10,
        "scenes": [
            {"position": "intro", "text": "Year 2089. Earth ke radio telescope ne ek signal pakda hai — 400 saal purani space ship se. Signal me ek pattern hai jo kisi ne deliberately bheja tha. Tumhe usse decode karna hai..."},
            {"position": "mid", "text": "Tumne pehla code decode kar liya — signal me ek naam chhupa tha: 'ELARA'. Woh ship ki captain thi. Signal abhi bhi zinda hai... Aur ab tumhe aur deep jana hai — ship ke core system me."},
            {"position": "end", "text": "Tumne poora signal decode kar liya! Elara ka message: 'Humne Earth ko bachaya tha, 400 saal pehle. Ab tumhari baari hai.' Chapter 2 me tum Neptune station ke andar jaaoge."}
        ]
    },
    {
        "id": 2, "title": "The Forgotten Code", "emoji": "💾",
        "theme": "Computer & Coding History", "questions_count": 10,
        "scenes": [
            {"position": "intro", "text": "Neptune station ke andar tumhe ek ancient server room mila. Wahan ek machine hai jo 200 saal se chal rahi hai — aur usme ek encrypted file hai: 'PROTOCOL-ZERO'."},
            {"position": "mid", "text": "Tumne aadha password crack kar liya — 'ALAN'. Alan Turing ka naam. Ab aakhri 5 questions bache hain — jinme hidden hai final key."},
            {"position": "end", "text": "Password poora crack ho gaya! File me ek map tha — Earth ke sabse purane library ki taraf. Chapter 3 — final chapter."}
        ]
    },
    {
        "id": 3, "title": "The Final Protocol", "emoji": "🔮",
        "theme": "General Knowledge & World History", "questions_count": 10,
        "scenes": [
            {"position": "intro", "text": "Earth ke sabse purane library ke andar. Hidden chamber me Final Protocol activate karna hai — lekin pehle uske questions ke answers dhundhne hain."},
            {"position": "mid", "text": "Tumne aadha final protocol activate kar liya — system boot ho raha hai. Achanak lights blink hone lagi. Koi aur bhi yahan hai — ek shadow!"},
            {"position": "end", "text": "Tumne final protocol activate kar diya! 400 saal purani ship se message aaya: 'Thank you. Ab tum safe ho.' Elara ka mission poora hua. THE END. 🏆"}
        ]
    },
]


def get_badge(score):
    if score >= 1800:
        return "🏆 LEGEND"
    elif score >= 1200:
        return "⚡ PRO"
    elif score >= 600:
        return "🎯 CHALLENGER"
    else:
        return "🌱 ROOKIE"


def get_boss_for_level(level):
    if level <= len(BOSS_TEMPLATES):
        tpl = BOSS_TEMPLATES[level - 1]
    else:
        tpl = random.choice(BOSS_TEMPLATES)
        extra = (level - len(BOSS_TEMPLATES)) * 500
        return {
            **tpl,
            "name": f"{tpl['name']} ×L{level}",
            "hp": tpl['base_hp'] + extra,
            "level": level
        }
    return {
        **tpl,
        "hp": tpl['base_hp'],
        "level": level
    }


def login_required_page(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get('user_id'):
            return redirect('/login')
        return f(*args, **kwargs)
    return wrapper


def current_user_info():
    return {
        'logged_in': bool(session.get('user_id')),
        'username': session.get('username', ''),
        'avatar': session.get('avatar', '🦊')
    }


def auto_seed_if_empty():
    if Question.query.count() == 0:
        seed_questions = [
            {"category": "GK", "difficulty": "easy", "question": "What is the capital of France?",
             "options": ["Berlin", "Madrid", "Paris", "Rome"], "correct": 2},
            {"category": "GK", "difficulty": "easy", "question": "Which planet is known as the Red Planet?",
             "options": ["Venus", "Mars", "Jupiter", "Saturn"], "correct": 1},
            {"category": "GK", "difficulty": "medium", "question": "Who wrote the Indian national anthem?",
             "options": ["Bankim Chandra Chatterjee", "Rabindranath Tagore", "Sarojini Naidu", "Mahatma Gandhi"], "correct": 1},
            {"category": "GK", "difficulty": "easy", "question": "How many continents are there on Earth?",
             "options": ["5", "6", "7", "8"], "correct": 2},
            {"category": "GK", "difficulty": "medium", "question": "Which is the largest ocean on Earth?",
             "options": ["Atlantic", "Indian", "Arctic", "Pacific"], "correct": 3},
            {"category": "Coding", "difficulty": "easy", "question": "What does HTML stand for?",
             "options": ["Hyper Text Markup Language", "High Text Machine Language", "Hyperlink Text Mark Language", "Home Tool Markup Language"], "correct": 0},
            {"category": "Coding", "difficulty": "easy", "question": "Which language is used for styling web pages?",
             "options": ["HTML", "JavaScript", "CSS", "Python"], "correct": 2},
            {"category": "Coding", "difficulty": "medium", "question": "What does 'JS' stand for?",
             "options": ["Java Source", "JavaScript", "JSON Script", "Just Script"], "correct": 1},
            {"category": "Coding", "difficulty": "medium", "question": "Which of these is NOT a Python data type?",
             "options": ["list", "tuple", "array", "dict"], "correct": 2},
            {"category": "Coding", "difficulty": "easy", "question": "Which tag is used to create a hyperlink in HTML?",
             "options": ["<link>", "<a>", "<href>", "<url>"], "correct": 1},
        ]
        for q in seed_questions:
            db.session.add(Question(
                category=q['category'], difficulty=q['difficulty'],
                question=q['question'], options=q['options'], correct=q['correct']
            ))
        db.session.commit()


# =========================================
# PWA ROUTES
# =========================================
@app.route('/manifest.json')
def manifest():
    return send_from_directory('static', 'manifest.json')


@app.route('/sw.js')
def service_worker():
    return send_from_directory('static', 'sw.js', mimetype='application/javascript')


# =========================================
# AUTH
# =========================================
@app.route('/login')
def login_page():
    if session.get('user_id'):
        return redirect('/')
    return render_template('auth.html')


@app.route('/api/auth/register', methods=['POST'])
def auth_register():
    data = request.get_json()
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    avatar = data.get('avatar') or '🦊'

    if len(username) < 3:
        return jsonify({'ok': False, 'error': 'Username kam se kam 3 chars ka ho!'}), 400
    if len(password) < 4:
        return jsonify({'ok': False, 'error': 'Password kam se kam 4 chars ka ho!'}), 400
    if User.query.filter_by(username=username).first():
        return jsonify({'ok': False, 'error': 'Yeh username already taken hai!'}), 400

    u = User(username=username, avatar=avatar)
    u.set_password(password)
    db.session.add(u)
    db.session.commit()

    session['user_id'] = u.id
    session['username'] = u.username
    session['avatar'] = u.avatar
    return jsonify({'ok': True, 'username': u.username, 'avatar': u.avatar})


@app.route('/api/auth/login', methods=['POST'])
def auth_login():
    data = request.get_json()
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''

    u = User.query.filter_by(username=username).first()
    if not u or not u.check_password(password):
        return jsonify({'ok': False, 'error': 'Username ya password galat hai!'}), 401

    session['user_id'] = u.id
    session['username'] = u.username
    session['avatar'] = u.avatar
    return jsonify({'ok': True, 'username': u.username, 'avatar': u.avatar})


@app.route('/api/auth/logout', methods=['POST'])
def auth_logout():
    session.clear()
    return jsonify({'ok': True})


@app.route('/api/auth/me')
def auth_me():
    return jsonify(current_user_info())


@app.route('/api/auth/avatars')
def auth_avatars():
    return jsonify(AVATARS)


# =========================================
# PAGES
# =========================================
@app.route('/')
@login_required_page
def index():
    return render_template('index.html', user=current_user_info())


@app.route('/quiz')
@login_required_page
def quiz():
    category = request.args.get('category', 'GK')
    difficulty = request.args.get('difficulty', 'medium')
    blind = request.args.get('blind', '0') == '1'
    if difficulty not in DIFFICULTY_CONFIG:
        difficulty = 'medium'
    return render_template('quiz.html', category=category, difficulty=difficulty, blind=blind)


@app.route('/multiplayer')
@login_required_page
def multiplayer():
    return render_template('multiplayer.html')


@app.route('/creator')
@login_required_page
def creator():
    return render_template('creator.html')


@app.route('/custom/<code>')
@login_required_page
def custom_quiz(code):
    cq = CustomQuiz.query.filter_by(code=code.upper()).first()
    if not cq:
        return render_template('index.html', user=current_user_info(), error="Custom quiz nahi mila!")
    return render_template('quiz.html', category=f"CUSTOM_{cq.code}", difficulty=cq.difficulty, blind=False)


@app.route('/boss')
@login_required_page
def boss_page():
    return render_template('boss.html', user=current_user_info())


@app.route('/story')
@login_required_page
def story_page():
    return render_template('story.html', user=current_user_info())


@app.route('/stats')
@login_required_page
def stats_page():
    return render_template('stats.html', user=current_user_info())


# =========================================
# QUESTIONS / SUBMIT / POWERUPS + STATS
# =========================================
@app.route('/api/questions')
@login_required_page
def get_questions():
    category = request.args.get('category', 'GK')
    difficulty = request.args.get('difficulty', 'medium')
    if difficulty not in DIFFICULTY_CONFIG:
        difficulty = 'medium'

    if category.startswith('CUSTOM_'):
        code = category.replace('CUSTOM_', '')
        cq = CustomQuiz.query.filter_by(code=code).first()
        if not cq:
            return jsonify({'questions': [], 'difficulty': DIFFICULTY_CONFIG[difficulty]})
        qlist = cq.questions[:10]
        session['answers'] = {str(i): q['correct'] for i, q in enumerate(qlist)}
        session['review'] = [
            {'id': i, 'question': q['question'], 'options': q['options'], 'correct': q['correct']}
            for i, q in enumerate(qlist)
        ]
        session['difficulty'] = difficulty
        session['current_category'] = category
        return jsonify({
            'questions': [
                {
                    'id': i, 'question': q['question'], 'options': q['options'],
                    'qtype': q.get('qtype', 'text'), 'image_url': q.get('image_url', '')
                } for i, q in enumerate(qlist)
            ],
            'difficulty': DIFFICULTY_CONFIG[difficulty]
        })

    if category == 'AI':
        qs = Question.query.filter_by(category='AI').order_by(Question.id.desc()).limit(10).all()
    else:
        qs = Question.query.filter_by(category=category).all()
        random.shuffle(qs)
        qs = qs[:10]

    if not qs:
        return jsonify({'questions': [], 'difficulty': DIFFICULTY_CONFIG[difficulty]})

    session['answers'] = {str(q.id): q.correct for q in qs}
    session['review'] = [
        {'id': q.id, 'question': q.question, 'options': q.options, 'correct': q.correct}
        for q in qs
    ]
    session['difficulty'] = difficulty
    session['current_category'] = category

    return jsonify({
        'questions': [
            {
                'id': q.id, 'question': q.question, 'options': q.options,
                'qtype': q.qtype or 'text', 'image_url': q.image_url or ''
            } for q in qs
        ],
        'difficulty': DIFFICULTY_CONFIG[difficulty]
    })


@app.route('/api/submit', methods=['POST'])
def submit():
    data = request.get_json()
    qid = str(data['question_id'])
    chosen = data['answer']
    time_left = data.get('time_left', 0)
    difficulty = data.get('difficulty', session.get('difficulty', 'medium'))
    if difficulty not in DIFFICULTY_CONFIG:
        difficulty = 'medium'

    answers = session.get('answers', {})
    if qid not in answers:
        return jsonify({'correct': False, 'error': 'invalid'}), 400

    correct_index = answers[qid]
    is_correct = (chosen == correct_index)

    if session.get('user_id'):
        cat = session.get('current_category', 'GK')
        stat = QuestionStat.query.filter_by(user_id=session['user_id'], category=cat).first()
        if not stat:
            stat = QuestionStat(user_id=session['user_id'], category=cat)
            db.session.add(stat)
        stat.total_count = (stat.total_count or 0) + 1
        if is_correct:
            stat.correct_count = (stat.correct_count or 0) + 1
        db.session.commit()

    max_timer = DIFFICULTY_CONFIG[difficulty]['timer']
    mult = DIFFICULTY_CONFIG[difficulty]['multiplier']

    points = 0
    if is_correct:
        base = 100 + int((time_left / max_timer) * 100)
        points = int(base * mult)

    return jsonify({
        'correct': is_correct,
        'correct_index': correct_index,
        'points': points
    })


@app.route('/api/powerup/5050', methods=['POST'])
def powerup_5050():
    data = request.get_json()
    qid = str(data.get('question_id'))
    answers = session.get('answers', {})
    if qid not in answers:
        return jsonify({'error': 'invalid'}), 400

    correct = answers[qid]
    wrong_indices = [i for i in range(4) if i != correct]
    random.shuffle(wrong_indices)
    return jsonify({'remove': wrong_indices[:2]})


@app.route('/api/score', methods=['POST'])
def save_score():
    if not session.get('user_id'):
        return jsonify({'ok': False, 'error': 'Login required'}), 401
    data = request.get_json()
    score_val = data['score']
    badge = get_badge(score_val)
    db.session.add(Score(
        username=session['username'],
        avatar=session.get('avatar', '🦊'),
        score=score_val,
        category=data.get('category', 'GK'),
        badge=badge
    ))
    db.session.commit()
    return jsonify({'ok': True, 'badge': badge})


@app.route('/api/leaderboard')
def leaderboard():
    top = Score.query.order_by(Score.score.desc()).limit(10).all()
    return jsonify([
        {
            'username': s.username, 'avatar': s.avatar or '🦊',
            'score': s.score, 'category': s.category, 'badge': s.badge
        }
        for s in top
    ])


@app.route('/api/review')
def review():
    return jsonify(session.get('review', []))


# =========================================
# STATS
# =========================================
@app.route('/api/stats')
@login_required_page
def get_stats():
    user_id = session['user_id']
    stats = QuestionStat.query.filter_by(user_id=user_id).all()

    categories = []
    total_correct = 0
    total_attempts = 0

    for s in stats:
        acc = round((s.correct_count / s.total_count) * 100, 1) if s.total_count else 0
        categories.append({
            'category': s.category,
            'correct': s.correct_count,
            'total': s.total_count,
            'accuracy': acc
        })
        total_correct += s.correct_count
        total_attempts += s.total_count

    categories.sort(key=lambda x: x['accuracy'])

    weakest = None
    strongest = None
    if categories:
        if categories[0]['total'] >= 3:
            weakest = categories[0]
        if categories[-1]['total'] >= 3:
            strongest = categories[-1]

    overall = round((total_correct / total_attempts) * 100, 1) if total_attempts else 0

    return jsonify({
        'overall_accuracy': overall,
        'total_attempts': total_attempts,
        'total_correct': total_correct,
        'categories': categories,
        'weakest': weakest,
        'strongest': strongest
    })


# =========================================
# AI GENERATE
# =========================================
@app.route('/api/generate', methods=['POST'])
def generate_questions():
    data = request.get_json()
    topic = data.get('topic', 'General Knowledge').strip()
    count = data.get('count', 10)
    category = data.get('category', 'AI')
    difficulty = data.get('difficulty', 'medium')
    language = data.get('language', 'en')
    if difficulty not in DIFFICULTY_CONFIG:
        difficulty = 'medium'

    diff_instructions = {
        'easy': "Questions MUST be VERY EASY — basic school-level or general knowledge.",
        'medium': "Questions MUST be EASY to MEDIUM — casual trivia level.",
        'hard': "Questions MUST be HARD — solid knowledge required, not PhD level.",
        'extreme': "Questions MUST be EXTREME — challenging expert trivia, fair and unambiguous.",
    }

    lang_instruction = "Write all questions and options in ENGLISH."
    if language == 'hi':
        lang_instruction = "Write all questions and options in HINDI (Devanagari script). Keep it natural conversational Hindi."

    existing = Question.query.filter_by(category='AI', topic=topic).all()
    existing_texts = [q.question for q in existing][-30:]
    avoid_block = ""
    if existing_texts:
        avoid_list = "\n".join(f"- {t}" for t in existing_texts)
        avoid_block = f"""
DO NOT repeat or rephrase any of these already-asked questions:
{avoid_list}
Generate completely FRESH, NEW questions on this topic.
"""

    prompt = f"""You are generating quiz questions for a fun online quiz game.

Topic: "{topic}"
Difficulty: {difficulty.upper()}
LANGUAGE: {lang_instruction}

STRICT RULES:
1. Generate exactly {count} multiple choice questions.
2. {diff_instructions[difficulty]}
3. MIX UP question types! About 70% "text", 15% "truefalse", 15% "image".
4. For "image" type questions: provide "image_query" (short 2-4 word ENGLISH search term), NOT URL.
5. Keep questions short (max 18 words) and options short (max 6 words each).
6. All 4 options should be plausible but only 1 clearly correct.
7. No trick questions.
{avoid_block}
Return ONLY valid JSON array, no explanation, no markdown, no code fences.
Each item:
{{
  "question": "short question text",
  "qtype": "text",
  "image_query": "",
  "options": ["option A", "option B", "option C", "option D"],
  "correct": 0
}}
For truefalse: options MUST be ["True", "False"] in English (or ["सही", "गलत"] if language is Hindi), correct is 0 or 1.
Return only JSON array starting with [ and ending with ]."""

    try:
        completion = groq_client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model="openai/gpt-oss-120b",
            temperature=0.85 if difficulty in ('easy', 'medium') else 0.7,
        )
        raw = completion.choices[0].message.content.strip()
        if raw.startswith("```"):
            raw = raw.strip("`")
            if raw.lower().startswith("json"):
                raw = raw[4:].strip()

        questions_data = json.loads(raw)

        saved = []
        seen = set(existing_texts)
        for q in questions_data[:count]:
            qtype = q.get('qtype', 'text')
            opts = q.get('options')
            correct = q.get('correct')
            if qtype == 'truefalse':
                if not isinstance(opts, list) or len(opts) != 2:
                    opts = ["True", "False"] if language == 'en' else ["सही", "गलत"]
                if correct not in (0, 1):
                    continue
            else:
                if not isinstance(opts, list) or len(opts) != 4:
                    continue
                if not isinstance(correct, int) or not (0 <= correct <= 3):
                    continue
            qtext = q.get('question', '').strip()
            if not qtext or qtext in seen:
                continue
            seen.add(qtext)
            img_query = (q.get('image_query') or '').strip() if qtype == 'image' else ''
            item = Question(
                category=category, topic=topic, difficulty=difficulty,
                qtype=qtype, image_url=img_query,
                question=qtext, options=opts, correct=correct
            )
            db.session.add(item)
            saved.append(item)
        db.session.commit()

        session['answers'] = {str(q.id): q.correct for q in saved}
        session['review'] = [
            {'id': q.id, 'question': q.question, 'options': q.options, 'correct': q.correct}
            for q in saved
        ]
        session['difficulty'] = difficulty
        session['current_category'] = 'AI'

        return jsonify({
            'ok': True, 'count': len(saved), 'cached': False,
            'difficulty': DIFFICULTY_CONFIG[difficulty],
            'questions': [
                {
                    'id': q.id, 'question': q.question, 'options': q.options,
                    'qtype': q.qtype, 'image_url': q.image_url
                } for q in saved
            ]
        })
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


# =========================================
# CUSTOM QUIZ
# =========================================
@app.route('/api/custom/create', methods=['POST'])
def custom_create():
    data = request.get_json()
    title = data.get('title', 'My Custom Quiz').strip()[:100]
    creator = session.get('username') or data.get('creator', 'Anonymous').strip()[:50] or 'Anonymous'
    difficulty = data.get('difficulty', 'medium')
    if difficulty not in DIFFICULTY_CONFIG:
        difficulty = 'medium'
    questions = data.get('questions', [])

    valid_qs = []
    for q in questions:
        qtext = (q.get('question') or '').strip()
        opts = q.get('options', [])
        correct = q.get('correct')
        if not qtext or not isinstance(opts, list) or len(opts) != 4:
            continue
        if not isinstance(correct, int) or not (0 <= correct <= 3):
            continue
        valid_qs.append({
            'question': qtext,
            'options': [str(o).strip() for o in opts],
            'correct': correct,
            'qtype': q.get('qtype', 'text'),
            'image_url': q.get('image_url', '') or ''
        })

    if len(valid_qs) < 3:
        return jsonify({'ok': False, 'error': 'Kam se kam 3 valid questions chahiye!'}), 400

    code = ''.join(random.choices('ABCDEFGHJKLMNPQRSTUVWXYZ23456789', k=6))
    while CustomQuiz.query.filter_by(code=code).first():
        code = ''.join(random.choices('ABCDEFGHJKLMNPQRSTUVWXYZ23456789', k=6))

    cq = CustomQuiz(code=code, title=title, creator=creator, difficulty=difficulty, questions=valid_qs)
    db.session.add(cq)
    db.session.commit()
    return jsonify({'ok': True, 'code': code, 'count': len(valid_qs)})


@app.route('/api/custom/<code>')
def custom_get(code):
    cq = CustomQuiz.query.filter_by(code=code.upper()).first()
    if not cq:
        return jsonify({'ok': False, 'error': 'Quiz nahi mila'}), 404
    return jsonify({
        'ok': True, 'title': cq.title, 'creator': cq.creator,
        'difficulty': cq.difficulty, 'count': len(cq.questions)
    })


# =========================================
# BOSS BATTLE
# =========================================
@app.route('/api/boss/start')
@login_required_page
def boss_start():
    user = User.query.get(session['user_id'])
    level = user.boss_level or 1
    boss = get_boss_for_level(level)

    prompt = f"""Generate exactly 10 multiple choice questions on the theme "{boss['theme']}".
Difficulty: MEDIUM — suitable for casual audience.

MIX question types:
- 60% "text" questions
- 20% "truefalse" questions (options MUST be ["True", "False"])
- 20% "image" questions (provide "image_query" — short 2-4 word English search term, NOT URL)

STRICT RULES:
- Each question short (max 18 words), options short (max 6 words)
- Only 1 clearly correct option
- No trick questions

Return ONLY valid JSON array:
[
  {{
    "question": "short question",
    "qtype": "text",
    "image_query": "",
    "options": ["A", "B", "C", "D"],
    "correct": 0
  }}
]
For truefalse: options MUST be ["True", "False"], correct 0 or 1.
For image: image_query like "Eiffel Tower", "Tiger", etc.
Only JSON array starting with [ and ending with ]."""

    try:
        completion = groq_client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model="openai/gpt-oss-120b",
            temperature=0.85,
        )
        raw = completion.choices[0].message.content.strip()
        if raw.startswith("```"):
            raw = raw.strip("`")
            if raw.lower().startswith("json"):
                raw = raw[4:].strip()

        data = json.loads(raw)

        qs = []
        for q in data[:10]:
            qtype = q.get('qtype', 'text')
            opts = q.get('options')
            correct = q.get('correct')
            if qtype == 'truefalse':
                opts = ["True", "False"]
                if correct not in (0, 1):
                    continue
            else:
                if not isinstance(opts, list) or len(opts) != 4:
                    continue
                if not isinstance(correct, int) or not (0 <= correct <= 3):
                    continue
            qs.append({
                'id': random.randint(100000, 999999),
                'question': q['question'],
                'options': opts,
                'correct': correct,
                'qtype': qtype,
                'image_query': (q.get('image_query') or '') if qtype == 'image' else ''
            })
    except Exception as e:
        return jsonify({'ok': False, 'error': f'AI error: {str(e)}'}), 500

    if not qs:
        return jsonify({'ok': False, 'error': 'Questions generate nahi hue'}), 500

    session['boss_questions'] = qs
    session['boss_data'] = {
        'boss': boss,
        'player_hp': 100,
        'boss_hp': boss['hp'],
        'max_boss_hp': boss['hp'],
        'level': level
    }

    return jsonify({
        'ok': True,
        'boss': boss,
        'level': level,
        'total_questions': len(qs),
        'player_hp': 100,
        'boss_hp': boss['hp'],
        'max_boss_hp': boss['hp']
    })


@app.route('/api/boss/question/<int:idx>')
def boss_question(idx):
    qs = session.get('boss_questions', [])
    if idx < 0 or idx >= len(qs):
        return jsonify({'ok': False, 'error': 'Invalid index'}), 400
    q = qs[idx]
    return jsonify({
        'ok': True,
        'question': q['question'],
        'options': q['options'],
        'qtype': q.get('qtype', 'text'),
        'image_query': q.get('image_query', '')
    })


@app.route('/api/boss/answer', methods=['POST'])
def boss_answer():
    data = request.get_json()
    idx = data.get('idx', 0)
    chosen = data.get('answer', -1)
    qs = session.get('boss_questions', [])
    if idx < 0 or idx >= len(qs):
        return jsonify({'ok': False, 'error': 'Invalid index'}), 400
    q = qs[idx]
    bd = session.get('boss_data', {})
    boss_hp = bd.get('boss_hp', 1000)
    player_hp = bd.get('player_hp', 100)
    level = bd.get('level', 1)

    is_correct = (chosen == q['correct'])
    damage_to_boss = 0
    damage_to_player = 0

    if is_correct:
        damage_to_boss = random.randint(90 + level * 15, 130 + level * 20)
        boss_hp = max(0, boss_hp - damage_to_boss)
    else:
        damage_to_player = random.randint(15 + level * 3, 25 + level * 5)
        player_hp = max(0, player_hp - damage_to_player)

    bd['boss_hp'] = boss_hp
    bd['player_hp'] = player_hp
    session['boss_data'] = bd

    return jsonify({
        'ok': True, 'correct': is_correct, 'correct_index': q['correct'],
        'damage_to_boss': damage_to_boss, 'damage_to_player': damage_to_player,
        'boss_hp': boss_hp, 'player_hp': player_hp,
        'victory': boss_hp <= 0, 'defeat': player_hp <= 0
    })


@app.route('/api/boss/complete', methods=['POST'])
@login_required_page
def boss_complete():
    data = request.get_json()
    won = data.get('won', False)
    user = User.query.get(session['user_id'])
    old_level = user.boss_level or 1
    new_level = old_level

    if won:
        bonus_points = 2500 * old_level
        db.session.add(Score(
            username=session['username'], avatar=session.get('avatar', '🦊'),
            score=bonus_points, category=f'BOSS_L{old_level}', badge='🏆 LEGEND'
        ))
        new_level = old_level + 1
        user.boss_level = new_level
        db.session.commit()
    return jsonify({
        'ok': True,
        'new_level': new_level,
        'next_boss': get_boss_for_level(new_level) if won else None
    })


# =========================================
# STORY MODE
# =========================================
@app.route('/api/story/chapters')
@login_required_page
def story_chapters():
    user_id = session['user_id']
    progress = StoryProgress.query.filter_by(user_id=user_id).all()
    prog_map = {p.chapter_id: p for p in progress}
    result = []
    for ch in STORY_CHAPTERS:
        p = prog_map.get(ch['id'])
        unlocked = (ch['id'] == 1) or (prog_map.get(ch['id'] - 1) and prog_map[ch['id'] - 1].completed)
        result.append({
            'id': ch['id'], 'title': ch['title'], 'emoji': ch['emoji'],
            'theme': ch['theme'], 'questions_count': ch['questions_count'],
            'unlocked': unlocked,
            'completed': p.completed if p else False,
            'best_score': p.best_score if p else 0
        })
    return jsonify(result)


@app.route('/api/story/chapter/<int:cid>/start')
@login_required_page
def story_chapter_start(cid):
    ch = next((c for c in STORY_CHAPTERS if c['id'] == cid), None)
    if not ch:
        return jsonify({'ok': False, 'error': 'Chapter nahi mila'}), 404
    user_id = session['user_id']
    if cid > 1:
        prev = StoryProgress.query.filter_by(user_id=user_id, chapter_id=cid - 1).first()
        if not prev or not prev.completed:
            return jsonify({'ok': False, 'error': 'Pehle previous chapter complete karo!'}), 400

    cache_key = f"story_ch_{cid}_questions"
    qs = session.get(cache_key, [])
    if len(qs) < ch['questions_count']:
        prompt = f"""Generate exactly {ch['questions_count']} multiple choice questions on the theme "{ch['theme']}".
Difficulty: EASY to MEDIUM — casual audience level.

MIX question types:
- 70% normal "text" questions
- 15% "truefalse" questions (options MUST be ["True", "False"])
- 15% "image" questions (provide short "image_query" 2-4 words, NOT URL)

STRICT RULES:
- Each question short (max 18 words), options short (max 6 words)
- Only 1 clearly correct option
- No trick questions

Return ONLY valid JSON array:
[
  {{
    "question": "short question",
    "qtype": "text",
    "image_query": "",
    "options": ["A", "B", "C", "D"],
    "correct": 0
  }}
]
For truefalse: options MUST be ["True", "False"], correct 0 or 1.
For image: image_query like "Eiffel Tower", "Tiger", etc.
Only JSON array starting with [ and ending with ]."""

        try:
            completion = groq_client.chat.completions.create(
                messages=[{"role": "user", "content": prompt}],
                model="openai/gpt-oss-120b",
                temperature=0.8,
            )
            raw = completion.choices[0].message.content.strip()
            if raw.startswith("```"):
                raw = raw.strip("`")
                if raw.lower().startswith("json"):
                    raw = raw[4:].strip()
            data = json.loads(raw)
            qs = []
            for q in data[:ch['questions_count']]:
                qtype = q.get('qtype', 'text')
                opts = q.get('options')
                correct = q.get('correct')
                if qtype == 'truefalse':
                    opts = ["True", "False"]
                    if correct not in (0, 1):
                        continue
                else:
                    if not isinstance(opts, list) or len(opts) != 4:
                        continue
                    if not isinstance(correct, int) or not (0 <= correct <= 3):
                        continue
                qs.append({
                    'id': random.randint(100000, 999999),
                    'question': q['question'], 'options': opts, 'correct': correct,
                    'qtype': qtype,
                    'image_url': (q.get('image_query') or '') if qtype == 'image' else ''
                })
        except Exception as e:
            return jsonify({'ok': False, 'error': f'AI error: {str(e)}'}), 500
        session[cache_key] = qs

    session['story_current_chapter'] = cid
    return jsonify({
        'ok': True, 'chapter': ch, 'scenes': ch['scenes'],
        'questions': [
            {
                'id': q['id'], 'question': q['question'], 'options': q['options'],
                'qtype': q['qtype'], 'image_url': q['image_url']
            } for q in qs
        ]
    })


@app.route('/api/story/submit', methods=['POST'])
def story_submit():
    data = request.get_json()
    cid = data.get('chapter_id')
    qid = data.get('question_id')
    chosen = data.get('answer', -1)
    qs = session.get(f"story_ch_{cid}_questions", [])
    q = next((x for x in qs if x['id'] == qid), None)
    if not q:
        return jsonify({'ok': False, 'error': 'Question not found'}), 400
    return jsonify({'ok': True, 'correct': (chosen == q['correct']), 'correct_index': q['correct']})


@app.route('/api/story/complete', methods=['POST'])
@login_required_page
def story_complete():
    data = request.get_json()
    cid = data.get('chapter_id')
    score = data.get('score', 0)
    user_id = session['user_id']
    prog = StoryProgress.query.filter_by(user_id=user_id, chapter_id=cid).first()
    if not prog:
        prog = StoryProgress(user_id=user_id, chapter_id=cid)
        db.session.add(prog)
    prog.completed = True
    if score > (prog.best_score or 0):
        prog.best_score = score
    db.session.commit()
    return jsonify({'ok': True})


# =========================================
# MULTIPLAYER SOCKETIO
# =========================================
def generate_room_code():
    return ''.join(random.choices('ABCDEFGHJKLMNPQRSTUVWXYZ23456789', k=6))


@socketio.on('create_room')
def handle_create_room(data):
    username = session.get('username') or data.get('username', 'Player')
    avatar = session.get('avatar', '🦊')
    code = generate_room_code()
    while code in rooms:
        code = generate_room_code()
    rooms[code] = {
        'players': {request.sid: {'name': username, 'avatar': avatar, 'score': 0}},
        'host': request.sid,
        'questions': [], 'current_q': 0, 'answers': {},
        'started': False, 'category': 'GK', 'difficulty': 'medium'
    }
    join_room(code)
    emit('room_created', {'room': code, 'players': list(rooms[code]['players'].values())})


@socketio.on('join_room_event')
def handle_join_room(data):
    username = session.get('username') or data.get('username', 'Player')
    avatar = session.get('avatar', '🦊')
    code = data.get('room', '').upper()
    if code not in rooms:
        emit('error_msg', {'msg': 'Room nahi mila bhai! Code check karo.'})
        return
    if rooms[code]['started']:
        emit('error_msg', {'msg': 'Game already start ho gaya!'})
        return
    rooms[code]['players'][request.sid] = {'name': username, 'avatar': avatar, 'score': 0}
    join_room(code)
    emit('room_joined', {'room': code, 'players': list(rooms[code]['players'].values())})
    emit('player_list_update', {'players': list(rooms[code]['players'].values())}, to=code)


@socketio.on('start_multiplayer_game')
def handle_start_game(data):
    code = data.get('room', '').upper()
    if code not in rooms:
        return
    if rooms[code]['host'] != request.sid:
        emit('error_msg', {'msg': 'Sirf host start kar sakta hai!'})
        return
    category = data.get('category', 'GK')
    difficulty = data.get('difficulty', 'medium')
    if difficulty not in DIFFICULTY_CONFIG:
        difficulty = 'medium'
    qs = Question.query.filter_by(category=category).all()
    random.shuffle(qs)
    qs = qs[:10]
    if not qs:
        emit('error_msg', {'msg': 'Is category me questions nahi hain!'})
        return
    rooms[code]['questions'] = [
        {'id': q.id, 'question': q.question, 'options': q.options, 'correct': q.correct}
        for q in qs
    ]
    rooms[code]['started'] = True
    rooms[code]['current_q'] = 0
    rooms[code]['answers'] = {}
    rooms[code]['difficulty'] = difficulty
    first_q = rooms[code]['questions'][0]
    emit('game_started', {
        'total': len(rooms[code]['questions']),
        'question': first_q['question'], 'options': first_q['options'],
        'qnum': 1, 'difficulty': DIFFICULTY_CONFIG[difficulty]
    }, to=code)


@socketio.on('submit_multiplayer_answer')
def handle_submit_answer(data):
    code = data.get('room', '').upper()
    if code not in rooms:
        return
    room = rooms[code]
    if not room['started']:
        return
    qnum = room['current_q']
    q = room['questions'][qnum]
    sid = request.sid
    if sid in room['answers']:
        return
    chosen = data.get('answer')
    time_left = data.get('time_left', 0)
    is_correct = (chosen == q['correct'])
    diff = room.get('difficulty', 'medium')
    max_timer = DIFFICULTY_CONFIG[diff]['timer']
    mult = DIFFICULTY_CONFIG[diff]['multiplier']
    points = 0
    if is_correct:
        base = 100 + int((time_left / max_timer) * 100)
        points = int(base * mult)
    room['players'][sid]['score'] += points
    room['answers'][sid] = {'chosen': chosen, 'correct': is_correct, 'points': points}
    emit('answer_result', {
        'correct': is_correct, 'correct_index': q['correct'], 'points': points
    }, to=sid)
    if len(room['answers']) == len(room['players']):
        socketio.sleep(2)
        room['current_q'] += 1
        room['answers'] = {}
        if room['current_q'] >= len(room['questions']):
            sorted_players = sorted(room['players'].values(), key=lambda p: p['score'], reverse=True)
            emit('game_over', {'podium': sorted_players}, to=code)
            del rooms[code]
        else:
            nq = room['questions'][room['current_q']]
            emit('next_question', {
                'question': nq['question'], 'options': nq['options'],
                'qnum': room['current_q'] + 1, 'total': len(room['questions']),
                'difficulty': DIFFICULTY_CONFIG[diff]
            }, to=code)


@socketio.on('leave_multiplayer')
def handle_leave(data):
    code = data.get('room', '').upper()
    if code in rooms:
        rooms[code]['players'].pop(request.sid, None)
        if not rooms[code]['players']:
            del rooms[code]
        else:
            emit('player_list_update', {'players': list(rooms[code]['players'].values())}, to=code)
    leave_room(code)


@socketio.on('disconnect')
def handle_disconnect():
    for code, room in list(rooms.items()):
        if request.sid in room['players']:
            room['players'].pop(request.sid, None)
            if not room['players']:
                del rooms[code]
            else:
                emit('player_list_update', {'players': list(room['players'].values())}, to=code)


# Auto-seed + DB create (gunicorn workers ke liye bhi)
with app.app_context():
    db.create_all()
    auto_seed_if_empty()


if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))