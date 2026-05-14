(() => {
  const stateNode = document.getElementById("slotgame-showcase-data");
  if (!stateNode) {
    return;
  }

  const showcase = JSON.parse(stateNode.textContent);
  const body = document.body;
  const cabinet = document.querySelector(".cabinet-shell");
  const reelsContainer = document.querySelector(".reels");
  const winLinesContainer = document.querySelector(".win-lines");
  const spinButton = document.querySelector('[data-action="demo-spin"]');
  const muteButton = document.querySelector('[data-action="toggle-mute"]');
  const motionButton = document.querySelector('[data-action="toggle-motion"]');
  const payoutFigure = document.querySelector('[data-role="payout-figure"]');
  const roundIdNode = document.querySelector('[data-role="round-id"]');
  const celebrationLabel = document.querySelector('[data-role="celebration-label"]');
  const celebrationLines = document.querySelector('[data-role="celebration-lines"]');
  const celebrationExposure = document.querySelector('[data-role="celebration-exposure"]');
  const jackpotFill = document.querySelector('[data-role="jackpot-fill"]');
  const jackpotValue = document.querySelector('[data-role="jackpot-value"]');
  const proofCommitment = document.querySelector('[data-role="proof-commitment"]');
  const proofNonce = document.querySelector('[data-role="proof-nonce"]');
  const proofRng = document.querySelector('[data-role="proof-rng"]');
  const proofMathHash = document.querySelector('[data-role="proof-math-hash"]');
  const proofJson = document.querySelector('[data-role="proof-json"]');
  const telemetryPhase = document.querySelector('[data-role="telemetry-phase"]');
  const telemetryAudio = document.querySelector('[data-role="telemetry-audio"]');
  const telemetryCount = document.querySelector('[data-role="telemetry-count"]');
  const telemetryLast = document.querySelector('[data-role="telemetry-last"]');
  const telemetryLog = document.querySelector('[data-role="telemetry-log"]');

  const resultSequence = Array.isArray(showcase.result_sequence) && showcase.result_sequence.length ? showcase.result_sequence : [showcase];
  const cueTimeline = Array.isArray(showcase.telemetry_timeline) ? showcase.telemetry_timeline : [];
  const telemetryReferenceText = cueTimeline.map((cue) => `${cue.phase}@${cue.at_ms}ms`).join(", ");
  const stopSchedule = Array.isArray(showcase.stop_schedule_ms) ? showcase.stop_schedule_ms : [720, 1020, 1320];
  const reelDepth = Number(showcase.reel_depth || 9);
  const animationProfile = showcase.animation_profile || {};
  const reducedMotionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");

  let audioContext = null;
  let ambience = null;
  let muted = Boolean(showcase.muted);
  let reducedMotion = Boolean(showcase.reduced_motion) || reducedMotionQuery.matches;
  let spinLocked = false;
  let motionOverride = false;
  let spinTimers = [];
  let telemetryTimers = [];
  let telemetryEvents = [];
  let spinClock = 0;
  let activeResultIndex = Math.max(0, Math.min(resultSequence.length - 1, Number(showcase.current_result_index || 0)));
  let activeResult = resultSequence[activeResultIndex];

  function escapeHtml(value) {
    return String(value)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll("\"", "&quot;")
      .replaceAll("'", "&#39;");
  }

  function ensureAudioContext() {
    if (audioContext) {
      return audioContext;
    }
    const Context = window.AudioContext || window.webkitAudioContext;
    if (!Context) {
      return null;
    }
    audioContext = new Context();
    return audioContext;
  }

  function formatEvent(event) {
    return `${event.phase}@${event.at_ms}ms`;
  }

  function syncTelemetryPanel() {
    if (telemetryPhase) {
      telemetryPhase.textContent = body.dataset.phase || "idle";
    }
    if (telemetryAudio) {
      telemetryAudio.textContent = body.dataset.audioCue || (muted ? "muted" : "ready");
    }
    if (telemetryCount) {
      telemetryCount.textContent = String(telemetryEvents.length);
    }
    if (telemetryLast) {
      telemetryLast.textContent = telemetryEvents.length ? telemetryEvents[telemetryEvents.length - 1].phase : "ui-ready";
    }
    if (telemetryLog) {
      telemetryLog.textContent = telemetryEvents.length ? telemetryEvents.slice(-8).map(formatEvent).join(", ") : telemetryReferenceText;
    }
  }

  function emitTelemetry(phase, detail = {}) {
    const event = {
      phase,
      at_ms: Math.max(0, Math.round(performance.now() - spinClock)),
      ...detail,
    };
    telemetryEvents = telemetryEvents.concat(event);
    if (detail.audioCue) {
      body.dataset.audioCue = detail.audioCue;
    }
    syncTelemetryPanel();
    return event;
  }

  function scheduleTelemetryCue(phase, atMs, callback, detail = {}) {
    if (reducedMotion) {
      emitTelemetry(phase, detail);
      callback?.();
      return;
    }
    telemetryTimers.push(
      window.setTimeout(() => {
        emitTelemetry(phase, detail);
        callback?.();
      }, Math.max(0, atMs))
    );
  }

  function clearTelemetryTimers() {
    telemetryTimers.forEach((timer) => window.clearTimeout(timer));
    telemetryTimers = [];
  }

  function syncMute() {
    body.dataset.muted = String(muted);
    muteButton.setAttribute("aria-pressed", String(muted));
    muteButton.textContent = muted ? "Muted" : "Sound on";
    if (muted) {
      stopAmbience();
    } else {
      startAmbience();
    }
    syncTelemetryPanel();
  }

  function syncMotion() {
    body.dataset.reducedMotion = String(reducedMotion);
    motionButton.setAttribute("aria-pressed", String(reducedMotion));
    motionButton.textContent = reducedMotion ? "Reduced motion on" : "Reduced motion off";
    syncTelemetryPanel();
  }

  function unlockAudio() {
    if (muted) {
      return;
    }
    const ctx = ensureAudioContext();
    if (ctx && ctx.state === "suspended") {
      ctx.resume().catch(() => {});
    }
    startAmbience();
  }

  function playTone(kind, options = {}) {
    if (muted) {
      return;
    }
    const ctx = ensureAudioContext();
    if (!ctx) {
      return;
    }
    if (ctx.state === "suspended") {
      ctx.resume().catch(() => {});
    }

    const now = ctx.currentTime;
    const master = ctx.createGain();
    const limiter = ctx.createDynamicsCompressor();
    const reverb = ctx.createGain();
    const tones = kind === "win"
      ? [523.25, 659.25, 783.99, 1046.5]
      : kind === "spin"
        ? [116.54, 146.83, 196, 246.94, 293.66, 392]
        : kind === "ambient"
          ? [110, 138.59, 174.61]
          : [1320, 988];
    const peak = kind === "win"
      ? 0.18 * (options.intensity || 1)
      : kind === "spin"
        ? 0.09 * (options.intensity || 1)
        : kind === "ambient"
          ? 0.032 * (options.intensity || 1)
          : 0.045;
    master.gain.value = 0.0001;
    limiter.threshold.value = -18;
    limiter.knee.value = 20;
    limiter.ratio.value = 12;
    limiter.attack.value = 0.004;
    limiter.release.value = 0.14;
    reverb.gain.value = kind === "win" ? 0.84 : kind === "ambient" ? 0.48 : 0.42;
    master.connect(limiter);
    limiter.connect(reverb);
    reverb.connect(ctx.destination);
    master.gain.exponentialRampToValueAtTime(peak, now + 0.02);

    tones.forEach((frequency, index) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      const filter = ctx.createBiquadFilter();
      const panner = ctx.createStereoPanner ? ctx.createStereoPanner() : null;
      filter.type = kind === "win" ? "highpass" : kind === "ambient" ? "lowpass" : "bandpass";
      filter.frequency.value = kind === "win" ? 280 : kind === "ambient" ? 620 : 130 + index * 24;
      filter.Q.value = kind === "win" ? 0.7 : kind === "ambient" ? 0.9 : 7;
      osc.type = kind === "win" ? "triangle" : kind === "spin" ? "sawtooth" : kind === "ambient" ? "sine" : "square";
      if (kind === "ambient") {
        osc.detune.value = index % 2 === 0 ? -7 : 7;
      }
      osc.frequency.setValueAtTime(frequency, now + index * 0.03);
      osc.connect(filter);
      if (panner) {
        filter.connect(panner);
        panner.pan.value = kind === "win" ? (index % 2 === 0 ? -0.18 : 0.18) : kind === "ambient" ? (index % 2 === 0 ? -0.08 : 0.08) : (index % 2 === 0 ? -0.12 : 0.12);
        panner.connect(gain);
      } else {
        filter.connect(gain);
      }
      gain.connect(master);
      gain.gain.setValueAtTime(0.0001, now + index * 0.03);
      gain.gain.exponentialRampToValueAtTime(kind === "win" ? 0.12 : kind === "ambient" ? 0.03 : 0.05, now + index * 0.03 + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + index * 0.03 + (kind === "ambient" ? 1.2 : 0.28));
      osc.start(now + index * 0.03);
      osc.stop(now + index * 0.03 + (kind === "ambient" ? 1.3 : 0.32));
    });
  }

  function symbolIconMarkup(symbol, suffix) {
    const id = (part) => `${part}-${suffix}`;
    if (symbol === "CHERRY") {
      return `
        <svg class="symbol__icon" viewBox="0 0 120 120" aria-hidden="true">
          <defs>
            <radialGradient id="${id("cherry-g")}" cx="35%" cy="30%" r="70%">
              <stop offset="0%" stop-color="#ffd6dc" />
              <stop offset="35%" stop-color="#ff5f87" />
              <stop offset="100%" stop-color="#9e123d" />
            </radialGradient>
            <linearGradient id="${id("cherry-stem")}" x1="0%" y1="0%" x2="0%" y2="100%">
              <stop offset="0%" stop-color="#c6ff7a" />
              <stop offset="100%" stop-color="#2d8f3a" />
            </linearGradient>
          </defs>
          <path d="M60 20c-5 10-13 17-26 18" fill="none" stroke="url(#${id("cherry-stem")})" stroke-width="6" stroke-linecap="round" />
          <path d="M60 20c8 11 15 16 28 18" fill="none" stroke="url(#${id("cherry-stem")})" stroke-width="6" stroke-linecap="round" />
          <circle cx="44" cy="78" r="23" fill="url(#${id("cherry-g")})" />
          <circle cx="75" cy="80" r="25" fill="url(#${id("cherry-g")})" />
          <path d="M69 38c10-10 20-13 33-8-8 13-18 18-31 18z" fill="#3aa34b" />
          <circle cx="38" cy="70" r="6" fill="rgba(255,255,255,0.55)" />
          <circle cx="69" cy="73" r="7" fill="rgba(255,255,255,0.5)" />
        </svg>`;
    }
    if (symbol === "LEMON") {
      return `
        <svg class="symbol__icon" viewBox="0 0 120 120" aria-hidden="true">
          <defs>
            <radialGradient id="${id("lemon-g")}" cx="34%" cy="28%" r="70%">
              <stop offset="0%" stop-color="#fff7c7" />
              <stop offset="48%" stop-color="#ffe459" />
              <stop offset="100%" stop-color="#d7a900" />
            </radialGradient>
          </defs>
          <path d="M27 70c10-27 33-41 57-30 19 9 22 33 13 51-10 18-31 28-53 21-16-5-25-24-17-42z" fill="url(#${id("lemon-g")})" stroke="#fff4a3" stroke-width="4" />
          <path d="M62 31c7-9 15-14 27-15-4 11-9 18-20 23" fill="#5fc95b" />
          <path d="M43 50c14-12 31-13 49-5" fill="none" stroke="rgba(255,255,255,0.42)" stroke-width="7" stroke-linecap="round" />
        </svg>`;
    }
    if (symbol === "PLUM") {
      return `
        <svg class="symbol__icon" viewBox="0 0 120 120" aria-hidden="true">
          <defs>
            <radialGradient id="${id("plum-g")}" cx="35%" cy="25%" r="72%">
              <stop offset="0%" stop-color="#f0dbff" />
              <stop offset="40%" stop-color="#b861ff" />
              <stop offset="100%" stop-color="#4b167b" />
            </radialGradient>
          </defs>
          <path d="M62 18c6 7 14 11 24 12-5 10-10 15-18 19" fill="none" stroke="#6bdc77" stroke-width="6" stroke-linecap="round" />
          <path d="M53 26c14 3 24 11 30 23 8 17 6 39-9 53-15 14-39 15-55 2-15-12-18-35-9-53 7-14 18-22 31-25 4 0 8 0 12 0z" fill="url(#${id("plum-g")})" stroke="#d8b2ff" stroke-width="4" />
          <path d="M43 46c13-8 30-7 44 4" fill="none" stroke="rgba(255,255,255,0.4)" stroke-width="7" stroke-linecap="round" />
        </svg>`;
    }
    if (symbol === "BELL") {
      return `
        <svg class="symbol__icon" viewBox="0 0 120 120" aria-hidden="true">
          <defs>
            <radialGradient id="${id("bell-g")}" cx="35%" cy="30%" r="72%">
              <stop offset="0%" stop-color="#fff0bb" />
              <stop offset="55%" stop-color="#f7c84b" />
              <stop offset="100%" stop-color="#ac7a08" />
            </radialGradient>
          </defs>
          <path d="M60 18c15 0 27 14 27 30 0 22 6 29 11 37H22c5-8 11-15 11-37 0-16 12-30 27-30z" fill="url(#${id("bell-g")})" stroke="#ffe49b" stroke-width="4" />
          <path d="M43 85c5 10 9 15 17 15s12-5 17-15" fill="none" stroke="#8d5c06" stroke-width="6" stroke-linecap="round" />
          <circle cx="60" cy="74" r="8" fill="#7d4d00" />
          <path d="M46 43c8-8 18-11 29-10" fill="none" stroke="rgba(255,255,255,0.5)" stroke-width="7" stroke-linecap="round" />
        </svg>`;
    }
    if (symbol === "SEVEN") {
      return `
        <svg class="symbol__icon" viewBox="0 0 120 120" aria-hidden="true">
          <defs>
            <linearGradient id="${id("seven-g")}" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stop-color="#fff2b0" />
              <stop offset="35%" stop-color="#ff8080" />
              <stop offset="100%" stop-color="#9c0b22" />
            </linearGradient>
          </defs>
          <path d="M28 28h68l-36 64h18l-6 18H34l35-64H28z" fill="url(#${id("seven-g")})" stroke="#ffe3b8" stroke-width="4" stroke-linejoin="round" />
          <path d="M40 42c14-8 30-11 48-10" fill="none" stroke="rgba(255,255,255,0.55)" stroke-width="7" stroke-linecap="round" />
        </svg>`;
    }
    return `
      <svg class="symbol__icon" viewBox="0 0 120 120" aria-hidden="true">
        <circle cx="60" cy="60" r="44" fill="#1b2140" stroke="#7dd3ff" stroke-width="4" />
        <text x="60" y="68" text-anchor="middle" font-size="42" font-family="Trebuchet MS, sans-serif" fill="#f5f7ff">${escapeHtml(symbol)}</text>
      </svg>`;
  }

  function symbolMarkup(symbol, rowIndex, columnIndex, suffix, winning = false, spinning = false) {
    const classes = [
      "symbol",
      "symbol-card",
      `symbol-card--${symbol.toLowerCase()}`,
    ];
    if (winning) {
      classes.push("symbol-card--winning");
    }
    if (spinning) {
      classes.push("symbol-card--spinning");
    }
    return `
      <div class="${classes.join(" ")}" data-row="${rowIndex}" data-column="${columnIndex}" data-symbol="${escapeHtml(symbol)}">
        <div class="symbol__frame">
          <div class="symbol__plate"></div>
          <div class="symbol__art">${symbolIconMarkup(symbol, suffix)}</div>
          <div class="symbol__label">${escapeHtml(symbol)}</div>
        </div>
      </div>`;
  }

  function winningLineSet(result) {
    return new Set((result && result.winning_lines) || []);
  }

  function columnMarkup(result, columnIndex, spinning = false, suffix = "settled") {
    const symbols = result.columns[columnIndex] || [];
    const winningLines = winningLineSet(result);
    const cells = symbols.map((symbol, rowIndex) => {
      const lineId = rowIndex === 0 ? "top" : rowIndex === 1 ? "middle" : "bottom";
      return symbolMarkup(symbol, rowIndex, columnIndex, `${suffix}-${columnIndex}-${rowIndex}`, winningLines.has(lineId), spinning);
    }).join("");
    return `<div class="reel-column ${spinning ? "is-spinning" : "reel-column--settled"}" data-column="${columnIndex}" data-column-symbols='${JSON.stringify(symbols)}'><div class="reel-window"><div class="reel-track">${cells}</div></div></div>`;
  }

  function renderGrid(result, { spinning = false } = {}) {
    reelsContainer.innerHTML = Array.from({ length: result.columns.length }, (_, index) => columnMarkup(result, index, spinning, `${result.round_id}`)).join("");
    winLinesContainer.innerHTML = ["top", "middle", "bottom"]
      .map((lineId) => `<div class="win-line${winningLineSet(result).has(lineId) ? " is-active" : ""}" data-line-id="${lineId}"></div>`)
      .join("");
  }

  function renderResultDetails(result) {
    if (roundIdNode) {
      roundIdNode.textContent = result.round_id;
    }
    if (payoutFigure) {
      payoutFigure.textContent = result.payout;
    }
    if (celebrationLabel) {
      celebrationLabel.textContent = result.payout === "0.00" ? "No win" : Number(result.payout) < 5 ? "Small win" : Number(result.payout) < 25 ? "Medium win" : Number(result.payout) < 100 ? "Large win" : "Jackpot celebration";
    }
    if (celebrationLines) {
      const lineSummary = (result.paylines || []).filter((line) => Number(line.win_amount || 0) > 0).map((line) => `${line.line_id}: ${line.symbols.join(", ")} -> ${line.win_amount}`).join("; ");
      celebrationLines.textContent = lineSummary || "No winning paylines this round.";
    }
    if (proofCommitment) {
      proofCommitment.textContent = result.proof.commitment || "";
    }
    if (proofNonce) {
      proofNonce.textContent = String(result.proof.nonce ?? "");
    }
    if (proofRng) {
      proofRng.textContent = String(result.proof.rng_hash || "").slice(0, 24);
    }
    if (proofMathHash) {
      proofMathHash.textContent = result.proof.math_hash || showcase.math_hash || "";
    }
    if (proofJson) {
      proofJson.textContent = JSON.stringify(result.proof, null, 2);
    }
    if (jackpotValue) {
      jackpotValue.textContent = showcase.jackpot_value || jackpotValue.textContent;
    }
  }

  function winIntensity(payoutValue) {
    const payout = Number(payoutValue || 0);
    if (payout >= 100) {
      return "jackpot";
    }
    if (payout >= 25) {
      return "large";
    }
    if (payout >= 5) {
      return "medium";
    }
    return "small";
  }

  function applyResult(result, { preserveTelemetry = false } = {}) {
    activeResult = result;
    renderGrid(result, { spinning: false });
    renderResultDetails(result);
    setWinningDecorations(result, true);
    animateJackpotMeter();
    if (!preserveTelemetry) {
      syncTelemetryPanel();
    }
  }

  function setWinningDecorations(result, active) {
    const activeLines = winningLineSet(result);
    winLinesContainer.querySelectorAll(".win-line").forEach((line) => {
      line.classList.toggle("is-active", active && activeLines.has(line.dataset.lineId));
    });
    reelsContainer.querySelectorAll(".symbol").forEach((symbol) => {
      symbol.classList.remove("is-winning", "is-bouncing");
      if (!active) {
        return;
      }
      const rowIndex = symbol.dataset.row;
      const lineId = rowIndex === "0" ? "top" : rowIndex === "1" ? "middle" : "bottom";
      if (activeLines.has(lineId)) {
        symbol.classList.add("is-winning");
      }
    });
  }

  function animateJackpotMeter() {
    if (!jackpotFill) {
      return;
    }
    const width = Number(showcase.jackpot_percent || 0);
    jackpotFill.classList.add("is-animating");
    jackpotFill.style.setProperty("--meter-width", "0%");
    requestAnimationFrame(() => {
      jackpotFill.style.setProperty("--meter-width", `${width}%`);
    });
  }

  function pulsePayout() {
    if (!payoutFigure || reducedMotion) {
      return;
    }
    payoutFigure.classList.remove("is-pulsing");
    void payoutFigure.offsetWidth;
    payoutFigure.classList.add("is-pulsing");
  }

  function clearSpinTimers() {
    spinTimers.forEach((timer) => window.clearTimeout(timer));
    spinTimers = [];
  }

  function resetTelemetryToTimeline() {
    telemetryEvents = [];
    body.dataset.audioCue = muted ? "muted" : "ready";
    syncTelemetryPanel();
  }

  function startAmbience() {
    if (muted || reducedMotion || ambience) {
      return;
    }
    const ctx = ensureAudioContext();
    if (!ctx) {
      return;
    }

    const master = ctx.createGain();
    const limiter = ctx.createDynamicsCompressor();
    const bassOsc = ctx.createOscillator();
    const bassGain = ctx.createGain();
    const bassFilter = ctx.createBiquadFilter();
    const padOscA = ctx.createOscillator();
    const padOscB = ctx.createOscillator();
    const padGain = ctx.createGain();
    const padFilter = ctx.createBiquadFilter();
    const shimmerOsc = ctx.createOscillator();
    const shimmerGain = ctx.createGain();
    const shimmerFilter = ctx.createBiquadFilter();
    const lfo = ctx.createOscillator();
    const lfoGain = ctx.createGain();

    master.gain.value = 0.15;
    limiter.threshold.value = -20;
    limiter.knee.value = 18;
    limiter.ratio.value = 10;
    limiter.attack.value = 0.005;
    limiter.release.value = 0.18;
    bassOsc.type = "sine";
    bassOsc.frequency.value = 43.65;
    bassGain.gain.value = 0.015;
    bassFilter.type = "lowpass";
    bassFilter.frequency.value = 120;
    padOscA.type = "sawtooth";
    padOscB.type = "sawtooth";
    padOscA.frequency.value = 110;
    padOscB.frequency.value = 138.59;
    padOscA.detune.value = -8;
    padOscB.detune.value = 8;
    padGain.gain.value = 0.008;
    padFilter.type = "lowpass";
    padFilter.frequency.value = 450;
    shimmerOsc.type = "triangle";
    shimmerOsc.frequency.value = 1760;
    shimmerGain.gain.value = 0.0012;
    shimmerFilter.type = "highpass";
    shimmerFilter.frequency.value = 1200;
    lfo.type = "sine";
    lfo.frequency.value = 0.09;
    lfoGain.gain.value = 110;

    bassOsc.connect(bassGain);
    bassGain.connect(bassFilter);
    bassFilter.connect(master);
    padOscA.connect(padGain);
    padOscB.connect(padGain);
    padGain.connect(padFilter);
    padFilter.connect(master);
    shimmerOsc.connect(shimmerGain);
    shimmerGain.connect(shimmerFilter);
    shimmerFilter.connect(master);
    master.connect(limiter);
    limiter.connect(ctx.destination);
    lfo.connect(lfoGain);
    lfoGain.connect(padFilter.frequency);

    bassOsc.start();
    padOscA.start();
    padOscB.start();
    shimmerOsc.start();
    lfo.start();

    const musicInterval = window.setInterval(() => {
      if (!muted && audioContext && audioContext.state === "running") {
        playTone("ambient", { intensity: 0.7 });
      }
    }, 2200);

    ambience = {
      bassOsc,
      bassGain,
      bassFilter,
      padOscA,
      padOscB,
      padGain,
      padFilter,
      shimmerOsc,
      shimmerGain,
      shimmerFilter,
      lfo,
      lfoGain,
      musicInterval,
    };
    emitTelemetry("audio-ambience-start", { audioCue: "music-bed" });
  }

  function stopAmbience() {
    if (!ambience) {
      return;
    }
    if (ambience.musicInterval) {
      window.clearInterval(ambience.musicInterval);
    }
    try {
      ambience.bassOsc.stop();
    } catch (_) {}
    try {
      ambience.padOscA.stop();
      ambience.padOscB.stop();
      ambience.shimmerOsc.stop();
      ambience.lfo.stop();
    } catch (_) {}
    ambience = null;
    emitTelemetry("audio-ambience-stop", { audioCue: "silent" });
  }

  function buildVisualStrip(sourceResult, targetResult, columnIndex) {
    const sourceColumns = resultSequence.map((result) => result.columns[columnIndex] || []);
    const targetColumn = targetResult.columns[columnIndex] || [];
    const sourceColumn = sourceResult.columns[columnIndex] || [];
    const pool = [];
    const layeredSources = [sourceColumn, ...sourceColumns, targetColumn, ...sourceColumns.slice().reverse(), sourceColumn, targetColumn];
    layeredSources.forEach((column) => {
      column.forEach((symbol) => pool.push(symbol));
    });
    const strip = [];
    const desiredLength = Math.max(24, reelDepth * 4);
    for (let index = 0; index < desiredLength; index += 1) {
      strip.push(pool[index % pool.length]);
    }
    return strip;
  }

  function spinColumn(column, index, sourceResult) {
    const track = column.querySelector(".reel-track");
    const windowEl = column.querySelector(".reel-window");
    const cellHeight = Math.max(1, Math.round(windowEl.getBoundingClientRect().height / 3));
    const targetResult = resultSequence[(activeResultIndex + 1) % resultSequence.length];
    const strip = buildVisualStrip(sourceResult, targetResult, index);
    const travel = cellHeight * (12 + index * 2);

    track.innerHTML = strip.map((symbol, rowIndex) => {
      return symbolMarkup(symbol, rowIndex % 3, index, `${sourceResult.round_id}-spin-${index}-${rowIndex}`, false, true);
    }).join("");
    track.style.transitionDuration = `${Math.max(980, Number(animationProfile.spin_duration_ms || 820) + index * 180)}ms`;
    track.style.transitionTimingFunction = "cubic-bezier(0.12, 0.8, 0.08, 1)";
    track.style.filter = "blur(1.18px) saturate(1.42) brightness(1.14)";
    track.style.transform = "translate3d(0, 0, 0)";
    column.classList.add("is-spinning");
    column.classList.remove("is-settled");
    emitTelemetry(`reel-${index + 1}-start`, { reel: index + 1, audioCue: "spin" });

    requestAnimationFrame(() => {
      track.style.transform = `translate3d(0, -${travel}px, 0)`;
    });
  }

  function playWinSound(result) {
    const intensity = winIntensity(result.payout);
    if (intensity === "jackpot") {
      playTone("win");
      scheduleTelemetryCue("audio-win-burst", 190, () => playTone("win"), { audioCue: "win-burst" });
      scheduleTelemetryCue("audio-win-burst-2", 360, () => playTone("win"), { audioCue: "win-burst" });
      return;
    }
    if (intensity === "large") {
      playTone("win");
      scheduleTelemetryCue("audio-win-echo", 180, () => playTone("win"), { audioCue: "win-echo" });
      return;
    }
    if (intensity === "medium") {
      playTone("win");
      return;
    }
    playTone("win");
  }

  function settleColumn(column, index, targetResult, finalColumn = false) {
    const track = column.querySelector(".reel-track");
    const windowEl = column.querySelector(".reel-window");
    const cellHeight = Math.max(1, Math.round(windowEl.getBoundingClientRect().height / 3));
    const overshoot = Math.max(8, Math.round(cellHeight * 0.2));
    const symbols = targetResult.columns[index] || [];

    column.classList.remove("is-spinning", "is-stopping");
    column.classList.add("is-settled");
    track.style.transitionDuration = `${Math.max(240, Number(animationProfile.reel_bounce_ms || 560) * 0.55)}ms`;
    track.style.transitionTimingFunction = "cubic-bezier(0.16, 1.28, 0.26, 1)";
    track.innerHTML = symbols.map((symbol, rowIndex) => {
      const lineId = rowIndex === 0 ? "top" : rowIndex === 1 ? "middle" : "bottom";
      return symbolMarkup(symbol, rowIndex, index, `${targetResult.round_id}-settle-${index}-${rowIndex}`, winningLineSet(targetResult).has(lineId), false);
    }).join("");
    track.style.transform = `translate3d(0, -${overshoot}px, 0) scale(0.992)`;
    emitTelemetry(`reel-${index + 1}-stop`, { reel: index + 1, audioCue: "tick" });

    requestAnimationFrame(() => {
      track.style.transform = "translate3d(0, 0, 0) scale(1)";
    });

    if (finalColumn) {
      Array.from(track.querySelectorAll(".symbol")).forEach((symbol) => {
        symbol.classList.add("is-bouncing");
      });
    }
  }

  function revealResult(targetResult) {
    renderGrid(targetResult, { spinning: false });
    renderResultDetails(targetResult);
    setWinningDecorations(targetResult, true);
    activeResult = targetResult;
  }

  function replaySpin() {
    if (spinLocked) {
      return;
    }
    unlockAudio();
    const nextIndex = (activeResultIndex + 1) % resultSequence.length;
    const nextResult = resultSequence[nextIndex];
    const sourceResult = activeResult;

    spinLocked = true;
    spinButton.disabled = true;
    spinButton.textContent = "Spinning...";
    spinClock = performance.now();
    clearSpinTimers();
    clearTelemetryTimers();
    telemetryEvents = [];
    emitTelemetry("ui-ready", { audioCue: muted ? "muted" : "ready" });
    emitTelemetry("spin-start", { audioCue: "spin-prep" });
    setPhase("spinning");
    setWinningDecorations(sourceResult, false);
    pulsePayout();
    emitTelemetry("audio-click", { audioCue: "click" });
    playTone("click");

    scheduleTelemetryCue("audio-spin", 84, () => {
      playTone("spin", { intensity: 1.12 });
    }, { audioCue: "spin" });
    scheduleTelemetryCue("audio-spin-bed", 260, () => {
      playTone("spin", { intensity: 0.65 });
    }, { audioCue: "spin-bed" });

    if (reducedMotion) {
      revealResult(nextResult);
      animateJackpotMeter();
      pulsePayout();
      emitTelemetry("settled", { audioCue: Number(nextResult.payout) > 0 ? "win" : "settled" });
      setPhase("settled");
      if (Number(nextResult.payout) > 0) {
        scheduleTelemetryCue("audio-win", 120, () => {
          playWinSound(nextResult);
        }, { audioCue: "win" });
      }
      spinButton.disabled = false;
      spinButton.textContent = "Spin";
      spinLocked = false;
      activeResultIndex = nextIndex;
      syncTelemetryPanel();
      return;
    }

    reelsContainer.querySelectorAll(".reel-column").forEach((column, index) => {
      spinTimers.push(
        window.setTimeout(() => {
          spinColumn(column, index, sourceResult);
        }, 24 + index * 54)
      );
    });

    stopSchedule.forEach((delay, index) => {
      spinTimers.push(
        window.setTimeout(() => {
          const column = reelsContainer.querySelectorAll(".reel-column")[index];
          if (!column) {
            return;
          }
          column.classList.add("is-stopping");
          settleColumn(column, index, nextResult, index === reelsContainer.querySelectorAll(".reel-column").length - 1);
          playTone("click");
          if (index === reelsContainer.querySelectorAll(".reel-column").length - 1) {
            revealResult(nextResult);
            animateJackpotMeter();
            pulsePayout();
            emitTelemetry("settled", { audioCue: Number(nextResult.payout) > 0 ? "win" : "settled" });
            setPhase("settled");
            spinButton.disabled = false;
            spinButton.textContent = "Spin";
            spinLocked = false;
            activeResultIndex = nextIndex;
            if (Number(nextResult.payout) > 0) {
              scheduleTelemetryCue("audio-win", 120, () => {
                playWinSound(nextResult);
              }, { audioCue: "win" });
            }
            if (!muted) {
              startAmbience();
            }
          }
        }, Number(delay))
      );
    });
  }

  function setPhase(phase) {
    body.dataset.phase = phase;
    syncTelemetryPanel();
  }

  function initialise() {
    body.dataset.uiMode = "showcase";
    body.dataset.demoMode = String(showcase.demo_mode);
    setPhase("idle");
    syncMute();
    syncMotion();
    renderGrid(activeResult, { spinning: false });
    renderResultDetails(activeResult);
    animateJackpotMeter();
    setWinningDecorations(activeResult, true);
    resetTelemetryToTimeline();

    spinButton.addEventListener("click", replaySpin);
    muteButton.addEventListener("click", () => {
      muted = !muted;
      syncMute();
      if (!muted) {
        unlockAudio();
      }
    });
    motionButton.addEventListener("click", () => {
      motionOverride = true;
      reducedMotion = !reducedMotion;
      syncMotion();
      if (reducedMotion) {
        stopAmbience();
      } else {
        unlockAudio();
      }
    });

    document.addEventListener("pointerdown", () => {
      if (!muted) {
        unlockAudio();
      }
    }, { once: true });

    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        muted = true;
        syncMute();
      }
    });

    reducedMotionQuery.addEventListener?.("change", () => {
      if (motionOverride) {
        return;
      }
      reducedMotion = reducedMotionQuery.matches;
      syncMotion();
      if (reducedMotion) {
        clearSpinTimers();
        clearTelemetryTimers();
      }
    });

    if (cabinet) {
      cabinet.addEventListener("transitionend", () => {
        cabinet.classList.remove("is-bursting");
      });
    }

    syncTelemetryPanel();
  }

  initialise();
})();
