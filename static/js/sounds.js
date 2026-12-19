// Web Audio API Sound Engine
let audioCtx = null;

function getCtx() {
  if (!audioCtx) {
    audioCtx = new (window.AudioContext || window.webkitAudioContext)();
  }
  return audioCtx;
}

function playTone(freq, duration, type = 'sine', volume = 0.15, delay = 0) {
  try {
    const ctx = getCtx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = type;
    osc.frequency.value = freq;
    gain.gain.setValueAtTime(0.0001, ctx.currentTime + delay);
    gain.gain.exponentialRampToValueAtTime(volume, ctx.currentTime + delay + 0.01);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + delay + duration);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(ctx.currentTime + delay);
    osc.stop(ctx.currentTime + delay + duration);
  } catch (e) { /* silent fail */ }
}

function playSweep(startFreq, endFreq, duration, type = 'sine', volume = 0.12, delay = 0) {
  try {
    const ctx = getCtx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(startFreq, ctx.currentTime + delay);
    osc.frequency.exponentialRampToValueAtTime(endFreq, ctx.currentTime + delay + duration);
    gain.gain.setValueAtTime(0.0001, ctx.currentTime + delay);
    gain.gain.exponentialRampToValueAtTime(volume, ctx.currentTime + delay + duration * 0.3);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + delay + duration);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(ctx.currentTime + delay);
    osc.stop(ctx.currentTime + delay + duration);
  } catch (e) { /* silent fail */ }
}

function playDrum(freq = 65, duration = 0.4, volume = 0.3, delay = 0) {
  try {
    const ctx = getCtx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(freq * 1.8, ctx.currentTime + delay);
    osc.frequency.exponentialRampToValueAtTime(freq, ctx.currentTime + delay + 0.08);
    gain.gain.setValueAtTime(volume, ctx.currentTime + delay);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + delay + duration);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(ctx.currentTime + delay);
    osc.stop(ctx.currentTime + delay + duration);
  } catch (e) { /* silent fail */ }
}

function playMetallic(freq = 1400, duration = 0.12, volume = 0.08, delay = 0) {
  try {
    const ctx = getCtx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'square';
    osc.frequency.value = freq;
    gain.gain.setValueAtTime(volume, ctx.currentTime + delay);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + delay + duration);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(ctx.currentTime + delay);
    osc.stop(ctx.currentTime + delay + duration);
  } catch (e) { /* silent fail */ }
}

const Sounds = {
  intro() {
    playSweep(80, 280, 0.8, 'sawtooth', 0.1, 0);
    playDrum(55, 0.5, 0.35, 0.3);
    playDrum(70, 0.4, 0.3, 0.7);
    playMetallic(1200, 0.15, 0.08, 1.1);
    playTone(261.63, 0.4, 'triangle', 0.15, 1.15);
    playTone(329.63, 0.35, 'sine', 0.13, 1.35);
    playDrum(50, 0.6, 0.4, 1.6);
  },
  correct() {
    playTone(660, 0.12, 'sine', 0.18, 0);
    playTone(880, 0.18, 'sine', 0.18, 0.1);
    playTone(1100, 0.25, 'sine', 0.15, 0.22);
  },
  wrong() {
    playTone(300, 0.15, 'sawtooth', 0.15, 0);
    playTone(200, 0.25, 'sawtooth', 0.15, 0.12);
  },
  tick() { playTone(900, 0.04, 'square', 0.06, 0); },
  dangerTick() { playTone(1200, 0.06, 'square', 0.12, 0); },
  countdown() {
    playDrum(70, 0.25, 0.25, 0);
    playTone(500, 0.12, 'triangle', 0.12, 0);
  },
  go() {
    playDrum(50, 0.4, 0.35, 0);
    playTone(880, 0.15, 'sine', 0.2, 0);
    playTone(1320, 0.3, 'sine', 0.2, 0.13);
  },
  win() {
    [523, 659, 784, 1046].forEach((f, i) => {
      playTone(f, 0.25, 'sine', 0.18, i * 0.13);
    });
    playDrum(55, 0.6, 0.4, 0.55);
  },
  click() { playTone(600, 0.05, 'sine', 0.08, 0); },
  powerup() {
    playTone(400, 0.08, 'triangle', 0.15, 0);
    playTone(800, 0.15, 'triangle', 0.15, 0.08);
  }
};