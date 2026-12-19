// Theme Switcher + Boot skip helper
(function() {
  const THEMES = {
    sunshine: {
      name: '☀️ Sunshine',
      bg: '#1C1D20',
      bgDeep: '#121316',
      white: '#F2F4F1',
      accent: '#FFC928',
      accentGlow: 'rgba(255, 201, 40, 0.45)'
    },
    cyberpunk: {
      name: '🌆 Cyberpunk',
      bg: '#1a0b2e',
      bgDeep: '#0f0620',
      white: '#f1f0ff',
      accent: '#00f0ff',
      accentGlow: 'rgba(0, 240, 255, 0.45)'
    },
    forest: {
      name: '🌲 Forest',
      bg: '#0f1e17',
      bgDeep: '#07120d',
      white: '#e8f5e9',
      accent: '#4ade80',
      accentGlow: 'rgba(74, 222, 128, 0.45)'
    },
    crimson: {
      name: '🔥 Crimson',
      bg: '#1f0a0a',
      bgDeep: '#120505',
      white: '#fef2f2',
      accent: '#ff5757',
      accentGlow: 'rgba(255, 87, 87, 0.45)'
    }
  };

  function applyTheme(themeKey) {
    if (!THEMES[themeKey]) themeKey = 'sunshine';
    const t = THEMES[themeKey];

    const root = document.documentElement;
    root.style.setProperty('--bg', t.bg);
    root.style.setProperty('--bg-deep', t.bgDeep);
    root.style.setProperty('--white', t.white);
    root.style.setProperty('--pearl', t.white);
    root.style.setProperty('--yellow', t.accent);
    root.style.setProperty('--yellow-glow', t.accentGlow);
    root.style.setProperty('--lime', t.accent);
    root.style.setProperty('--lime-glow', t.accentGlow);

    document.body.style.backgroundImage = `
      radial-gradient(circle at 10% 15%, ${t.accentGlow.replace('0.45', '0.10')} 0%, transparent 35%),
      radial-gradient(circle at 90% 85%, rgba(242,244,241,0.04) 0%, transparent 40%),
      linear-gradient(180deg, ${t.bg} 0%, ${t.bgDeep} 100%)
    `;

    localStorage.setItem('quizTheme', themeKey);

    document.querySelectorAll('.theme-dot').forEach(dot => {
      dot.classList.toggle('active', dot.dataset.theme === themeKey);
    });
  }

  window.ThemeSwitcher = {
    THEMES,
    apply(themeKey) { applyTheme(themeKey); },
    current() { return localStorage.getItem('quizTheme') || 'sunshine'; },
    init() {
      const saved = localStorage.getItem('quizTheme') || 'sunshine';
      applyTheme(saved);
    }
  };

  // Boot screen skip — agar pehle dekh liya toh skip
  window.BootHelper = {
    hasSeenBoot() { return localStorage.getItem('quizBootSeen') === '1'; },
    markBootSeen() { localStorage.setItem('quizBootSeen', '1'); },
    skipBootIfNeeded() {
      if (localStorage.getItem('quizBootSeen') === '1') {
        const boot = document.getElementById('boot-screen');
        if (boot) {
          boot.classList.add('hidden');
          boot.style.display = 'none';
        }
        return true;
      }
      return false;
    }
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
      applyTheme(localStorage.getItem('quizTheme') || 'sunshine');
      window.BootHelper.skipBootIfNeeded();
    });
  } else {
    applyTheme(localStorage.getItem('quizTheme') || 'sunshine');
    window.BootHelper.skipBootIfNeeded();
  }
})();