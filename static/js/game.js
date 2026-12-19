let questions = [];
let current = 0;
let score = 0;
let streak = 0;
let timeLeft = 15;
let maxTimer = 15;
let multiplier = 1.5;
let difficultyLabel = 'MEDIUM';
let timerInterval = null;
let answered = false;
let userAnswers = [];
let lastTickSec = -1;

let currentUser = { username: 'Player', avatar: '🦊' };

let powerups = { '5050': 1, freeze: 1, double: 1 };
let isFrozen = false;
let isDouble = false;

const funnySahi = [
  "✅ Certified Genius! 🧠🔥",
  "✅ Bhai tu toh pro nikla! 🚀",
  "✅ Ekdum sahi, Google ko sharam aa gayi! 😎",
  "✅ Sahi jawab! 💯",
  "✅ Kya baat hai, dimaag tej hai! ⚡"
];

const funnyGalat = [
  "❌ Galat! Google kar le bhai 😭",
  "❌ Aisa bhi hota hai kabhi kabhi 🤡",
  "❌ Arre nahi bhai, yeh toh galat hai 🙈",
  "❌ Dimag ka dahi mat banao, sahi jawab socho 🤯",
  "❌ Better luck next time! 💀"
];

function getBadge(s) {
  if (s >= 1800) return "🏆 LEGEND";
  if (s >= 1200) return "⚡ PRO";
  if (s >= 600) return "🎯 CHALLENGER";
  return "🌱 ROOKIE";
}

function startCountdown(callback) {
  const overlay = document.getElementById('ready-overlay');
  const countEl = document.getElementById('ready-count');
  overlay.classList.add('active');
  let n = 3;
  countEl.textContent = n;
  Sounds.countdown();

  const iv = setInterval(() => {
    n--;
    if (n > 0) {
      countEl.textContent = n;
      Sounds.countdown();
      countEl.style.animation = 'none';
      void countEl.offsetWidth;
      countEl.style.animation = 'pulseCount 0.8s ease';
    } else if (n === 0) {
      countEl.textContent = 'GO!';
      countEl.style.color = 'var(--yellow)';
      Sounds.go();
    } else {
      clearInterval(iv);
      overlay.classList.remove('active');
      callback();
    }
  }, 700);
}

async function fetchUserInfo() {
  try {
    const r = await fetch('/api/auth/me');
    const d = await r.json();
    if (d.logged_in) {
      currentUser = { username: d.username, avatar: d.avatar || '🦊' };
    }
  } catch (e) {}
}

async function init() {
  await fetchUserInfo();

  const res = await fetch(`/api/questions?category=${CATEGORY}&difficulty=${DIFFICULTY}`);
  const data = await res.json();
  questions = data.questions || [];
  if (data.difficulty) {
    maxTimer = data.difficulty.timer;
    multiplier = data.difficulty.multiplier;
    difficultyLabel = data.difficulty.label;
  }

  if (!questions.length) {
    document.getElementById('question').textContent = 'Is category me questions nahi hain 😴';
    document.getElementById('options').innerHTML = '<a href="/">Back Home</a>';
    return;
  }

  startCountdown(() => showQuestion());
}

function showQuestion() {
  if (current >= questions.length) return endGame();
  answered = false;
  isFrozen = false;
  isDouble = false;
  lastTickSec = -1;

  const q = questions[current];
  document.getElementById('qnum').textContent = `Q${current+1}/${questions.length} • ${difficultyLabel}`;
  document.getElementById('question').textContent = q.question;
  document.getElementById('feedback').textContent = '';

  const badge = document.getElementById('qtype-badge');
  const imgBox = document.getElementById('image-box');
  const img = document.getElementById('question-image');

  if (q.qtype === 'truefalse') {
    badge.style.display = 'block';
    badge.textContent = '⚡ RAPID FIRE — TRUE / FALSE';
    imgBox.style.display = 'none';
  } else if (q.qtype === 'image' && q.image_url) {
    badge.style.display = 'block';
    badge.textContent = '🖼️ VISUAL QUESTION';
    imgBox.style.display = 'block';
    img.alt = 'Loading image...';
    img.src = '';
    imgBox.style.opacity = '0.5';

    const searchTerm = q.image_url;
    const apiUrl = `https://en.wikipedia.org/w/api.php?action=query&generator=search&gsrsearch=${encodeURIComponent(searchTerm)}&gsrlimit=1&prop=pageimages&piprop=thumbnail&pithumbsize=400&format=json&origin=*`;

    const timeoutId = setTimeout(() => {
      imgBox.style.display = 'none';
      badge.style.display = 'none';
    }, 5000);

    fetch(apiUrl)
      .then(r => r.json())
      .then(data => {
        clearTimeout(timeoutId);
        const pages = data && data.query && data.query.pages;
        if (pages) {
          const firstPage = Object.values(pages)[0];
          if (firstPage && firstPage.thumbnail && firstPage.thumbnail.source) {
            img.src = firstPage.thumbnail.source;
            imgBox.style.opacity = '1';
            return;
          }
        }
        imgBox.style.display = 'none';
        badge.style.display = 'none';
      })
      .catch(() => {
        clearTimeout(timeoutId);
        imgBox.style.display = 'none';
        badge.style.display = 'none';
      });
  } else {
    badge.style.display = 'none';
    imgBox.style.display = 'none';
    img.src = '';
  }

  const opts = document.getElementById('options');
  opts.innerHTML = '';
  q.options.forEach((opt, i) => {
    const btn = document.createElement('button');
    btn.className = 'option';
    if (q.qtype === 'truefalse') {
      btn.textContent = opt;
      btn.style.textAlign = 'center';
      btn.style.fontWeight = '800';
    } else {
      btn.textContent = `${String.fromCharCode(65+i)}) ${opt}`;
    }
    btn.onclick = () => selectAnswer(i);
    opts.appendChild(btn);
  });

  // Blind Mode — options hide after 3 sec
  if (typeof BLIND !== 'undefined' && BLIND && q.qtype !== 'truefalse') {
    if (badge.style.display !== 'block') {
      badge.style.display = 'block';
      badge.textContent = '🙈 BLIND MODE — 3 sec me options hide honge!';
    }
    setTimeout(() => {
      if (answered) return;
      const allOpts = document.querySelectorAll('.option');
      allOpts.forEach(b => {
        b.style.filter = 'blur(8px)';
        b.style.transition = 'filter 0.5s, opacity 0.5s';
        b.style.opacity = '0.35';
      });
    }, 3000);
  }

  startTimer();
}

function startTimer() {
  timeLeft = maxTimer;
  lastTickSec = -1;
  updateTimerUI();
  clearInterval(timerInterval);
  timerInterval = setInterval(() => {
    if (!isFrozen) {
      timeLeft -= 0.1;
      if (timeLeft <= 0) {
        timeLeft = 0;
        clearInterval(timerInterval);
        selectAnswer(-1);
      }
      updateTimerUI();

      const sec = Math.ceil(timeLeft);
      if (sec !== lastTickSec && sec <= 5 && sec > 0) {
        lastTickSec = sec;
        if (sec <= 3) Sounds.dangerTick();
        else Sounds.tick();
      }
    }
  }, 100);
}

function updateTimerUI() {
  const timerEl = document.getElementById('timer');
  const sec = Math.ceil(timeLeft);
  timerEl.textContent = `⏱ ${sec}s`;
  document.getElementById('progress-bar').style.width = `${(timeLeft/maxTimer)*100}%`;

  if (sec <= 5 && sec > 0) {
    timerEl.classList.add('danger');
    document.body.classList.add('danger-mode');
  } else {
    timerEl.classList.remove('danger');
    document.body.classList.remove('danger-mode');
  }
}

async function selectAnswer(index) {
  if (answered) return;
  answered = true;
  clearInterval(timerInterval);

  const q = questions[current];
  const res = await fetch('/api/submit', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      question_id: q.id,
      answer: index,
      time_left: timeLeft,
      difficulty: DIFFICULTY
    })
  });
  const data = await res.json();

  userAnswers.push({
    question: q.question,
    options: q.options,
    correct: data.correct_index,
    chosen: index
  });

  const btns = document.querySelectorAll('.option');
  btns.forEach((b, i) => {
    b.disabled = true;
    b.style.filter = 'none';
    b.style.opacity = '1';
    if (i === data.correct_index) b.classList.add('correct');
    if (i === index && !data.correct) b.classList.add('wrong');
  });

  const streakBadge = document.getElementById('streak-badge');
  document.getElementById('timer').classList.remove('danger');
  document.body.classList.remove('danger-mode');

  if (data.correct) {
    Sounds.correct();
    streak++;
    if (streak >= 2) {
      streakBadge.style.display = 'inline-block';
      streakBadge.textContent = `🔥 STREAK x${streak}`;
    }
    let earned = data.points;
    if (streak >= 3) earned += 50;

    if (isDouble) {
      earned *= 2;
      document.getElementById('feedback').textContent = '💰 2x Bonus Applied! ';
    }
    score += earned;
    const msg = funnySahi[Math.floor(Math.random() * funnySahi.length)];
    document.getElementById('feedback').textContent += `${msg} +${earned} pts`;
  } else {
    Sounds.wrong();
    streak = 0;
    streakBadge.style.display = 'none';
    if (index === -1) {
      document.getElementById('feedback').textContent = '⏰ Time up! Neend aa rahi thi kya? 😴';
    } else {
      const msg = funnyGalat[Math.floor(Math.random() * funnyGalat.length)];
      document.getElementById('feedback').textContent = msg;
    }
  }

  setTimeout(() => { current++; showQuestion(); }, 1600);
}

async function usePowerup(type) {
  if (powerups[type] <= 0 || answered) return;
  powerups[type]--;
  Sounds.powerup();

  const btnId = type === '5050' ? 'pu-5050' : type === 'freeze' ? 'pu-freeze' : 'pu-double';
  const btn = document.getElementById(btnId);
  if (btn) {
    btn.disabled = true;
    btn.textContent = btn.textContent.replace('(1)', '(0)');
  }

  if (type === '5050') {
    const q = questions[current];
    const res = await fetch('/api/powerup/5050', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({question_id: q.id})
    });
    const data = await res.json();
    if (data.remove) {
      const btns = document.querySelectorAll('.option');
      data.remove.forEach(i => {
        if (btns[i]) {
          btns[i].style.opacity = '0.2';
          btns[i].disabled = true;
        }
      });
    }
  } else if (type === 'freeze') {
    isFrozen = true;
    document.getElementById('feedback').textContent = '❄️ Timer 5 sec ke liye freeze!';
    setTimeout(() => { isFrozen = false; }, 5000);
  } else if (type === 'double') {
    isDouble = true;
    document.getElementById('feedback').textContent = '💰 Agle sahi answer pe 2x points!';
  }
}

function confirmExit() {
  clearInterval(timerInterval);
  document.getElementById('timer').classList.remove('danger');
  document.body.classList.remove('danger-mode');
  const modal = document.getElementById('exit-modal');
  const msg = document.getElementById('exit-msg');
  msg.textContent = score > 0
    ? `Pakka exit karna hai? Tumhare ${score} points save nahi honge. 😢`
    : 'Pakka bahar nikalna hai?';
  modal.style.display = 'flex';
}

function closeExitModal() {
  document.getElementById('exit-modal').style.display = 'none';
  if (!answered && current < questions.length) startTimerFrom(timeLeft);
}

function startTimerFrom(t) {
  timeLeft = t;
  updateTimerUI();
  clearInterval(timerInterval);
  timerInterval = setInterval(() => {
    if (!isFrozen) {
      timeLeft -= 0.1;
      if (timeLeft <= 0) {
        timeLeft = 0;
        clearInterval(timerInterval);
        selectAnswer(-1);
      }
      updateTimerUI();
      const sec = Math.ceil(timeLeft);
      if (sec !== lastTickSec && sec <= 5 && sec > 0) {
        lastTickSec = sec;
        if (sec <= 3) Sounds.dangerTick();
        else Sounds.tick();
      }
    }
  }, 100);
}

function doExit() {
  clearInterval(timerInterval);
  window.location.href = '/';
}

function endGame() {
  clearInterval(timerInterval);
  document.getElementById('quiz-card').style.display = 'none';
  document.getElementById('result-card').style.display = 'block';
  document.getElementById('final-score').textContent = score;
  document.getElementById('result-badge').textContent = getBadge(score);

  if (score >= 600) {
    launchConfetti();
    Sounds.win();
  }
}

function launchConfetti() {
  const canvas = document.getElementById('confetti-canvas');
  canvas.style.display = 'block';
  const ctx = canvas.getContext('2d');
  canvas.width = window.innerWidth;
  canvas.height = window.innerHeight;

  const colors = ['#FFC928', '#F2F4F1', '#22c55e', '#ff4d4d', '#2de2e6'];
  const pieces = [];
  for (let i = 0; i < 140; i++) {
    pieces.push({
      x: Math.random() * canvas.width,
      y: Math.random() * -canvas.height,
      w: 8 + Math.random() * 8,
      h: 6 + Math.random() * 6,
      color: colors[Math.floor(Math.random() * colors.length)],
      vy: 2 + Math.random() * 4,
      vx: -2 + Math.random() * 4,
      rot: Math.random() * 360,
      vr: -10 + Math.random() * 20
    });
  }

  let frames = 0;
  function draw() {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    pieces.forEach(p => {
      p.x += p.vx; p.y += p.vy; p.rot += p.vr;
      ctx.save();
      ctx.translate(p.x, p.y);
      ctx.rotate(p.rot * Math.PI / 180);
      ctx.fillStyle = p.color;
      ctx.fillRect(-p.w/2, -p.h/2, p.w, p.h);
      ctx.restore();
    });
    frames++;
    if (frames < 320) requestAnimationFrame(draw);
    else { ctx.clearRect(0, 0, canvas.width, canvas.height); canvas.style.display = 'none'; }
  }
  draw();
}

function showReview() {
  document.getElementById('result-card').style.display = 'none';
  document.getElementById('review-card').style.display = 'block';
  const list = document.getElementById('review-list');
  list.innerHTML = '';

  userAnswers.forEach((ua, idx) => {
    const correctText = ua.options[ua.correct];
    const chosenText = ua.chosen >= 0 ? ua.options[ua.chosen] : '⏰ Time up';
    const isRight = ua.chosen === ua.correct;

    list.innerHTML += `
      <div class="review-item">
        <div class="review-q">Q${idx+1}. ${ua.question}</div>
        <div class="review-ans ${isRight ? 'correct' : 'wrong'}">
          <span>${isRight ? '✅' : '❌'} Tumhara: ${chosenText}</span>
        </div>
        ${!isRight ? `<div class="review-ans correct"><span>✅ Sahi: ${correctText}</span></div>` : ''}
      </div>
    `;
  });
}

function hideReview() {
  document.getElementById('review-card').style.display = 'none';
  document.getElementById('result-card').style.display = 'block';
}

function generateShareCard() {
  const username = currentUser.username;
  const avatar = currentUser.avatar;
  const canvas = document.getElementById('share-canvas');
  const ctx = canvas.getContext('2d');
  const size = 1080;
  canvas.width = size;
  canvas.height = size;

  const grad = ctx.createLinearGradient(0, 0, size, size);
  grad.addColorStop(0, '#1C1D20');
  grad.addColorStop(1, '#121316');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, size, size);

  ctx.strokeStyle = 'rgba(242,244,241,0.05)';
  ctx.lineWidth = 2;
  for (let x = 0; x < size; x += 60) {
    ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, size); ctx.stroke();
  }
  for (let y = 0; y < size; y += 60) {
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(size, y); ctx.stroke();
  }

  ctx.strokeStyle = '#FFC928';
  ctx.lineWidth = 6;
  ctx.strokeRect(40, 40, size - 80, size - 80);

  ctx.strokeStyle = '#FFC928';
  ctx.lineWidth = 12;
  const b = 90;
  ctx.beginPath(); ctx.moveTo(40, 40+b); ctx.lineTo(40, 40); ctx.lineTo(40+b, 40); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(size-40-b, size-40); ctx.lineTo(size-40, size-40); ctx.lineTo(size-40, size-40-b); ctx.stroke();

  ctx.fillStyle = '#FFC928';
  ctx.font = 'bold 46px sans-serif';
  ctx.textAlign = 'center';
  ctx.fillText('🧠 QUIZ ARENA', size/2, 180);

  ctx.fillStyle = '#F2F4F1';
  ctx.font = 'bold 64px sans-serif';
  ctx.fillText(getBadge(score), size/2, 320);

  ctx.fillStyle = 'rgba(242,244,241,0.6)';
  ctx.font = 'bold 32px sans-serif';
  ctx.fillText('FINAL SCORE', size/2, 450);

  ctx.fillStyle = '#FFC928';
  ctx.font = 'bold 220px sans-serif';
  ctx.fillText(String(score), size/2, 690);

  ctx.fillStyle = '#F2F4F1';
  ctx.font = 'bold 54px sans-serif';
  ctx.fillText(`${avatar} ${username}`, size/2, 800);

  ctx.fillStyle = 'rgba(242,244,241,0.7)';
  ctx.font = 'bold 32px sans-serif';
  ctx.fillText(`${CATEGORY}  •  ${difficultyLabel} MODE`, size/2, 880);

  ctx.fillStyle = 'rgba(242,244,241,0.4)';
  ctx.font = '26px sans-serif';
  ctx.fillText('Challenge me at Quiz Arena', size/2, 970);

  document.getElementById('share-card-box').style.display = 'block';
  canvas.scrollIntoView({behavior: 'smooth', block: 'center'});
}

function downloadShareCard() {
  const canvas = document.getElementById('share-canvas');
  const link = document.createElement('a');
  link.download = `quiz-result-${score}.png`;
  link.href = canvas.toDataURL('image/png');
  link.click();
  Sounds.powerup();
}

async function nativeShareCard() {
  const canvas = document.getElementById('share-canvas');
  canvas.toBlob(async (blob) => {
    const file = new File([blob], 'quiz-result.png', {type: 'image/png'});
    const text = `I scored ${score} points (${getBadge(score)}) in Quiz Arena! Beat me! 🧠🔥`;

    if (navigator.canShare && navigator.canShare({files: [file]})) {
      try {
        await navigator.share({files: [file], title: 'Quiz Arena Result', text});
      } catch (e) {}
    } else if (navigator.share) {
      try { await navigator.share({title: 'Quiz Arena Result', text}); }
      catch (e) {}
    } else {
      const url = `https://wa.me/?text=${encodeURIComponent(text)}`;
      window.open(url, '_blank');
    }
  });
}

async function saveScore() {
  await fetch('/api/score', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({score, category: CATEGORY})
  });
  window.location.href = '/';
}

init();