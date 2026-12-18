/* Pantalla gigante, caras navideñas y aplausos. Se carga después del script principal. */
(() => {
  const CARAS = ['🎅', '🤶', '🧑‍🎄', '⛄', '🦌', '🧝', '👼', '🐧'];
  const cara = name => CARAS[[...name].reduce((a, c) => (a * 31 + c.codePointAt(0)) >>> 0, 7) % CARAS.length];

  const css = document.createElement('style');
  css.textContent = `
    .cara{font-size:1.5em;margin-right:8px;vertical-align:middle}
    .step .cara{display:block;margin:0;font-size:clamp(2.5rem,9vw,5rem)}
    .sala{display:flex;flex-wrap:wrap;gap:16px;justify-content:center;margin:16px 0}
    .sala div{text-align:center;min-width:90px;overflow-wrap:anywhere}
    .sala span{display:block;font-size:3.5rem}
    body.tv main{max-width:1600px;padding:12px 3vw}
    body.tv .top, body.tv #pin, body.tv #qrPanel, body.tv .lights{display:none}
    body.tv .qtext{font-size:clamp(2rem,4vw,4.5rem);text-align:center}
    body.tv .opt{min-height:16vh;font-size:clamp(1.3rem,2.4vw,2.6rem)}
    body.tv .win{font-size:clamp(2rem,5vw,4rem);text-align:center}
    body.tv #board{font-size:1.4rem}
    .aplauso{position:fixed;bottom:-80px;font-size:3.5rem;z-index:8;pointer-events:none;animation:sube 3s ease-out forwards}
    @keyframes sube{to{transform:translateY(-90vh);opacity:0}}`;
  document.head.append(css);

  const audio = () => {
    S.ctx = S.ctx || new (window.AudioContext || window.webkitAudioContext)();
    if (S.ctx.state === 'suspended') S.ctx.resume();
    return S.ctx;
  };
  // Los navegadores solo permiten sonido después de un toque o clic
  addEventListener('pointerdown', () => { try { audio(); } catch {} });

  function aplaudir(segundos = 3) {
    try {
      const ctx = audio(), n = Math.floor(ctx.sampleRate * 0.03);
      const buf = ctx.createBuffer(1, n, ctx.sampleRate), d = buf.getChannelData(0);
      for (let i = 0; i < n; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / n, 3);
      for (let i = 0; i < segundos * 90; i++) {
        const t = Math.random() * segundos;
        const src = ctx.createBufferSource(), f = ctx.createBiquadFilter(), g = ctx.createGain();
        src.buffer = buf;
        f.type = 'bandpass'; f.frequency.value = 900 + Math.random() * 1800;
        g.gain.value = 0.25 * (1 - t / segundos);
        src.connect(f).connect(g).connect(ctx.destination);
        src.start(ctx.currentTime + t);
      }
    } catch {}
    for (let i = 0; i < 18; i++) {
      const e = document.createElement('div');
      e.className = 'aplauso'; e.textContent = '👏';
      e.style.left = Math.random() * 92 + 'vw';
      e.style.animationDelay = Math.random() * 1.2 + 's';
      document.body.append(e);
      setTimeout(() => e.remove(), 4500);
    }
  }
  window.aplaudir = aplaudir;

  const conCara = (el, name) => el.insertAdjacentHTML('afterbegin', `<span class="cara" aria-hidden="true">${cara(name)}</span>`);

  const renderBase = render;
  render = s => {
    const cambio = S.phase !== '' && S.phase !== s.phase;
    renderBase(s);
    document.body.classList.toggle('tv', S.host && s.phase !== 'lobby');
    document.querySelectorAll('#board .line').forEach((el, i) => conCara(el.firstElementChild, s.board[i].name));
    document.querySelectorAll('.step b').forEach(el => conCara(el, el.textContent));
    if (s.phase === 'lobby') {
      $('stage').insertAdjacentHTML('beforeend', '<div class="sala">' +
        s.board.map(p => `<div><span>${cara(p.name)}</span>${esc(p.name)}</div>`).join('') + '</div>');
    }
    const gane = s.me && s.winner === s.me.name;
    if (cambio && ((s.phase === 'result' && s.winner && (S.host || gane)) || s.phase === 'finished')) aplaudir();
  };

  const nextBase = next;
  next = () => {
    // La pantalla completa debe pedirse dentro del clic
    if (S.host && !document.fullscreenElement) document.documentElement.requestFullscreen?.()?.catch(() => {});
    return nextBase();
  };

  const leaveBase = leave;
  leave = msg => {
    document.body.classList.remove('tv');
    if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
    leaveBase(msg);
  };
})();
