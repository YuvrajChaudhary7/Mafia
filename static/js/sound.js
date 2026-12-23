// Tiny synthesized sound kit (WebAudio, no asset files).
// Respects a mute toggle persisted in localStorage ("mafia:sound").
const MafiaSound = (() => {
  let ctx = null;
  const enabled = () => localStorage.getItem("mafia:sound") !== "0";

  function ac() {
    if (!ctx) ctx = new (window.AudioContext || window.webkitAudioContext)();
    if (ctx.state === "suspended") ctx.resume();
    return ctx;
  }

  function tone(freq, dur, type = "sine", vol = 0.07, when = 0, slideTo = 0) {
    if (!enabled()) return;
    try {
      const c = ac();
      const t = c.currentTime + when;
      const osc = c.createOscillator();
      const gain = c.createGain();
      osc.type = type;
      osc.frequency.setValueAtTime(freq, t);
      if (slideTo) osc.frequency.exponentialRampToValueAtTime(Math.max(30, slideTo), t + dur);
      gain.gain.setValueAtTime(vol, t);
      gain.gain.exponentialRampToValueAtTime(0.0001, t + dur);
      osc.connect(gain).connect(c.destination);
      osc.start(t);
      osc.stop(t + dur + 0.05);
    } catch {
      /* audio unavailable — stay silent */
    }
  }

  return {
    enabled,
    toggle() {
      localStorage.setItem("mafia:sound", enabled() ? "0" : "1");
      return enabled();
    },
    night() {
      tone(196, 1.4, "sine", 0.05, 0, 98);
      tone(98, 1.8, "triangle", 0.04, 0.1, 60);
    },
    day() {
      tone(523, 0.4, "triangle", 0.06);
      tone(659, 0.5, "triangle", 0.06, 0.16);
    },
    death() {
      tone(180, 0.55, "sawtooth", 0.06, 0, 55);
      tone(90, 0.7, "triangle", 0.05, 0.08, 40);
    },
    vote() {
      tone(880, 0.07, "square", 0.035);
    },
    accuse() {
      tone(330, 0.12, "square", 0.055);
      tone(415, 0.16, "square", 0.055, 0.13);
    },
    role() {
      tone(440, 0.22, "sine", 0.05);
      tone(554, 0.3, "sine", 0.05, 0.16);
    },
    win() {
      [523, 659, 784, 1047].forEach((f, i) => tone(f, 0.38, "triangle", 0.07, i * 0.17));
    },
  };
})();
