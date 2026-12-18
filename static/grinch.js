/* Ruleta del Grinch, reto con cuenta regresiva, reloj de pregunta y valores especiales. */
(() => {
  const fmt = n => Number(n).toLocaleString('es-CO');
  let cuentaT;

  const css = document.createElement('style');
  css.textContent = `
    .grinch{font-size:clamp(1.4rem,4vw,2.6rem);font-weight:800;color:#7cff6b;text-align:center;margin:4px 0}
    .rueda-box{max-width:min(86vw,460px);margin:8px auto}
    .rueda-box svg{width:100%;height:auto;display:block}
    body.tv .rueda-box{max-width:min(75vh,620px)}
    @keyframes lat{50%{transform:scale(1.08)}}
    .pulso{animation:lat .6s 3}
    .cuenta{font-size:clamp(2.5rem,8vw,5rem);font-weight:900;text-align:center;color:#f4c95d;margin:0}
    .tag{display:inline-block;background:#f4c95d;color:#2a1a00;font-weight:800;padding:4px 14px;border-radius:999px;margin:0 0 8px}`;
  document.head.append(css);

  window.retoResp = async i => {
    try { await post('reto', {code: S.room, token: S.token, choice: i}); } catch (e) { toast(e.message); }
    poll();
  };
  window.pasarReto = async () => {
    try { await post('pass', {code: S.room, token: S.token}); } catch (e) { toast(e.message); }
    poll();
  };

  /* ---------- la rueda del Grinch ---------- */
  const COL = ['#c81d31', '#1c8a5a', '#2a56c8', '#b06d08', '#7b3fa0'];
  const CX = 150, CY = 170, R = 135;
  const pt = (r, deg) => [CX + r * Math.sin(deg * Math.PI / 180), CY - r * Math.cos(deg * Math.PI / 180)];
  const corto = s => s.length > 11 ? s.slice(0, 10) + '…' : s;

  // Cara del Grinch: gorro de Santa, cejas furiosas y sonrisa pícara
  const CARA = `<circle r='40' fill='#7ed957' stroke='#2d6a1e' stroke-width='3'/>`
    + `<path d='M-34,-18 Q-6,-74 34,-46 Q38,-30 36,-18 Q0,-30 -34,-18Z' fill='#c81d31'/>`
    + `<rect x='-38' y='-22' width='76' height='9' rx='4.5' fill='#fff'/>`
    + `<circle cx='34' cy='-48' r='7' fill='#fff'/>`
    + `<ellipse cx='-14' cy='5' rx='7' ry='5.5' fill='#ffe066' stroke='#1b3d12' stroke-width='1.5'/>`
    + `<ellipse cx='14' cy='5' rx='7' ry='5.5' fill='#ffe066' stroke='#1b3d12' stroke-width='1.5'/>`
    + `<circle cx='-11' cy='5' r='2.4' fill='#111'/><circle cx='17' cy='5' r='2.4' fill='#111'/>`
    + `<path d='M-25,-8 L-6,-1 M25,-8 L6,-1' stroke='#1b3d12' stroke-width='3.5' stroke-linecap='round'/>`
    + `<path d='M-17,20 Q2,35 21,14' stroke='#1b3d12' stroke-width='3' fill='none' stroke-linecap='round'/>`;

  function ruedaSvg(names) {
    const a = 360 / names.length;
    const sectores = names.map((nom, i) => {
      const [x0, y0] = pt(R, i * a), [x1, y1] = pt(R, (i + 1) * a), mid = (i + .5) * a;
      return `<g><path id='sec${i}' d='M${CX},${CY} L${x0},${y0} A${R},${R} 0 0 1 ${x1},${y1} Z' fill='${COL[i % COL.length]}' stroke='#f8fbf7' stroke-width='2'/>`
        + `<text transform='rotate(${mid} ${CX} ${CY})' x='${CX}' y='${CY - 88}' text-anchor='middle' fill='#fff' font-size='15' font-weight='800'>${esc(corto(nom))}</text></g>`;
    }).join('');
    return `<svg viewBox='0 0 300 320' role='img' aria-label='Ruleta del Grinch'>`
      + `<circle cx='${CX}' cy='${CY}' r='${R + 6}' fill='#f4c95d'/>`
      + `<g id='rueda'>${sectores}</g>`
      + `<g transform='translate(${CX} ${CY})'>${CARA}</g>`
      + `<polygon points='136,2 164,2 150,34' fill='#f4c95d' stroke='#2a1a00' stroke-width='2'/></svg>`;
  }

  function girar(r) {
    if (!$('rueda')) return;
    const n = r.candidates.length, a = 360 / n;
    const t = Math.max(0, r.candidates.indexOf(r.target));
    const fin = 360 * 6 - (t + .5) * a + (Math.random() - .5) * a * .6;
    const dur = matchMedia('(prefers-reduced-motion: reduce)').matches ? 1 : 5500;
    const ini = performance.now();
    let ultimo = -1;
    const frame = ahora => {
      const el = $('rueda');
      if (!el) return;
      const p = Math.min(1, (ahora - ini) / dur), deg = fin * (1 - Math.pow(1 - p, 3.2));
      el.setAttribute('transform', `rotate(${deg} ${CX} ${CY})`);
      const idx = Math.floor((((-deg % 360) + 360) % 360) / a);
      if (idx !== ultimo) { ultimo = idx; tone(480 + (idx % 3) * 90, .04, 'square', .04); }
      if (p < 1) { requestAnimationFrame(frame); return; }
      const sec = $('sec' + t);
      if (sec) {
        sec.setAttribute('stroke', '#f4c95d');
        sec.setAttribute('stroke-width', '6');
        el.appendChild(sec.parentNode);
      }
      const msg = $('elegido');
      if (msg) { msg.textContent = '😈 ¡El Grinch eligió a ' + r.target + '!'; msg.classList.add('pulso'); }
      tone(880, .3, 'triangle', .12);
      tone(1175, .4, 'triangle', .12, .2);
      const b = $('btnReto');
      if (b) b.hidden = false;
    };
    requestAnimationFrame(frame);
  }

  function cuenta(n) {
    clearInterval(cuentaT);
    let t = n;
    cuentaT = setInterval(() => {
      const el = $('cuenta');
      if (!el) { clearInterval(cuentaT); return; }
      t = Math.max(0, t - 1);
      el.textContent = t;
      if (t > 0 && t <= 5) tone(520, .08, 'square', .05);
    }, 1000);
  }

  const base = render;
  render = s => {
    const prev = S.phase;
    base(s);
    const st = $('stage');

    if ((s.phase === 'question' || s.phase === 'result') && s.question) {
      const q = s.question;
      if (q.tag) st.insertAdjacentHTML('afterbegin', `<p class="tag">⭐ ${esc(q.tag)} · vale ${fmt(q.points)}</p>`);
      const w = st.querySelector('.win');
      if (w) w.textContent = w.textContent.replace('+1.000', '+' + fmt(q.points));
      if (s.phase === 'question' && s.seconds_left != null) {
        st.insertAdjacentHTML('afterbegin', `<p class="cuenta" id="cuenta">${s.seconds_left}</p>`);
        cuenta(s.seconds_left);
      }
    }

    if (s.phase === 'ruleta') {
      st.innerHTML = `<p class="grinch">¡La ruleta del Grinch!</p><div class="rueda-box">${ruedaSvg(s.reto.candidates)}</div><p id="elegido" class="grinch">&nbsp;</p>`
        + (S.host ? `<button id="btnReto" class="btn go" type="button" hidden onclick="next()">Mostrar el reto</button>` : '');
      girar(s.reto);
    } else if (s.phase === 'reto') {
      const r = s.reto, q = r.question, k = r.passed ? 2 : 1;
      let h = `<p class="grinch">🎯 Reto para ${esc(r.target)}${r.passed ? ' (¡se lo pasaron!)' : ''}</p>`
        + `<p class="cuenta" id="cuenta">${r.seconds_left}</p>`
        + `<p class="muted" style="text-align:center">Si acierta gana ${fmt(r.bonus * k)}. Si falla pierde ${r.passed ? 'tres cuartos' : 'la mitad'} de sus puntos.</p>`
        + `<p class="qtext">${esc(q.question)}</p>`;
      if (r.mine) {
        h += `<div class="opts">` + q.options.map((v, i) => `<button class="opt o${i}" type="button" onclick="retoResp(${i})"><b>${SHAPES[i]}</b><span>${esc(v)}</span></button>`).join('') + '</div>';
        if (!r.passed) h += `<button class="ghost" type="button" onclick="pasarReto()">Pasar el reto a otro (riesgo mayor)</button>`;
      } else {
        h += options(q) + `<p class="muted">Todos miran a ${esc(r.target)}…</p>`;
      }
      if (S.host) h += `<button class="btn" type="button" onclick="closeQ()">Terminar el reto</button>`;
      st.innerHTML = h;
      cuenta(r.seconds_left);
    } else if (s.phase === 'reto_result') {
      const r = s.reto, o = r.out;
      const msg = o.ok
        ? `🎁 ¡${esc(o.name)} acertó y gana ${fmt(o.delta)} puntos!`
        : `😈 El Grinch le robó ${fmt(o.delta)} puntos a ${esc(o.name)}` + (o.to ? ` y se los regaló a ${esc(o.to)}` : '');
      st.innerHTML = `<p class="win">${msg}</p><p class="qtext">${esc(r.question.question)}</p>`
        + options(r.question, {correct: r.correct})
        + (S.host ? `<button class="btn go" type="button" onclick="next()">Continuar</button>` : `<p class="muted">Esperando al anfitrión…</p>`);
      if (prev !== s.phase) {
        if (o.ok) { if (window.aplaudir) window.aplaudir(); }
        else { tone(190, .3, 'sawtooth', .06); tone(150, .4, 'sawtooth', .06, .25); }
      }
    }
  };
})();
