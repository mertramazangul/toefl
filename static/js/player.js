(function () {
  const Q = window.QUESTION, C = Q.content, root = document.getElementById('player');
  const synth = window.speechSynthesis;
  let startedAt = 0, timerId = null, submitted = false, remaining = null, mod = null;

  const h = (tag, attrs, ...kids) => {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (k === 'class') e.className = v; else if (k === 'html') e.innerHTML = v;
      else if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else e.setAttribute(k, v);
    }
    kids.flat().forEach(c => e.append(c && c.nodeType ? c : document.createTextNode(c ?? '')));
    return e;
  };
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const fmt = s => String(Math.floor(s / 60)).padStart(2, '0') + ':' + String(s % 60).padStart(2, '0');

  const INTRO = {
    fill_blanks: ['Kısa bir akademik paragraf göreceksin.', 'Eksik harfleri tamamlayarak kelimeleri yaz.', 'Her doğru kelime 1 puan, kısmi puan yok.'],
    daily_life: ['Günlük hayattan kısa bir metin (duyuru, e-posta vb.) okuyacaksın.', 'Sorulara metne bakarak cevap ver.'],
    passage: ['Akademik bir metin okuyacaksın.', 'Metne bakarak soruları cevapla.'],
    choose_response: ['Bir cümle dinleyeceksin.', 'En uygun cevabı seç.'],
    conversation: ['Kısa bir konuşma dinleyeceksin.', 'Sorulara cevap ver. İstediğin kadar tekrar dinleyebilirsin.'],
    announcement: ['Kampüs duyurusu dinleyeceksin.', 'Sorulara cevap ver.'],
    academic_talk: ['Kısa bir ders dinleyeceksin.', 'Sorulara cevap ver.'],
    build_sentence: ['Karışık kelimelerden doğru cümleyi kur.', 'Kelimeye tıklayınca cümleye eklenir, tekrar tıklayınca geri döner.'],
    email: ['Verilen duruma göre bir e-posta yaz.', 'Süre dolunca yazın otomatik kaydedilir.'],
    discussion: ['Profesörün sorusuna ve öğrencilerin görüşlerine cevap yaz.', 'Kendi fikrini gerekçeleriyle belirt.'],
    listen_repeat: ['Bir cümle dinleyeceksin.', 'Mikrofona cümleyi aynen tekrar et.', 'Mikrofon izni gerekir (tarayıcı sorarsa izin ver).'],
    interview: ['Bir görüşmeci sana sorular soracak.', 'Her soruya süre dolmadan cevap ver.', 'Mikrofon izni gerekir.'],
  };

  // ------------------------------------------------------------ audio / TTS
  function voices() {
    const v = synth ? synth.getVoices().filter(x => /^en/i.test(x.lang)) : [];
    return v.length ? v : (synth ? synth.getVoices() : []);
  }
  function speak(lines, onend) {
    if (!synth) { onend && onend(); return; }
    synth.cancel();
    const list = typeof lines === 'string' ? [{ s: 'A', t: lines }] : lines;
    const vs = voices(), spk = {};
    let i = 0;
    const next = () => {
      if (i >= list.length) { onend && onend(); return; }
      const l = list[i++];
      if (!(l.s in spk)) spk[l.s] = Object.keys(spk).length;
      const u = new SpeechSynthesisUtterance(l.t);
      u.lang = 'en-US'; u.rate = 0.95;
      if (vs.length) u.voice = vs[spk[l.s] % vs.length];
      if (Object.keys(spk).length > 1 && vs.length < 2) u.pitch = spk[l.s] ? 1.4 : 0.8;
      u.onend = next; u.onerror = next;
      synth.speak(u);
    };
    next();
  }
  function audioBox(lines, label) {
    const box = h('div', { class: 'audio' });
    const btn = h('button', { class: 'btn' }, '▶ ' + (label || 'Dinle'));
    const wave = h('div', { class: 'wave' }, h('i'), h('i'), h('i'), h('i'), h('i'), h('i'));
    let n = 0;
    btn.onclick = () => {
      if (box.classList.contains('playing')) { synth.cancel(); box.classList.remove('playing'); btn.textContent = '▶ Tekrar dinle'; return; }
      box.classList.add('playing'); btn.textContent = '■ Durdur'; n++;
      speak(lines, () => { box.classList.remove('playing'); btn.textContent = '▶ Tekrar dinle'; });
    };
    box.append(btn, wave, h('span', { class: 'small' }, synth ? 'Ses tarayıcının sesli okuyucusuyla çalınır.' : 'Tarayıcın sesli okumayı desteklemiyor.'));
    return box;
  }

  // ----------------------------------------------------------- recording
  async function getMic() {
    if (!navigator.mediaDevices) throw new Error('Mikrofon için HTTPS gerekir.');
    return navigator.mediaDevices.getUserMedia({ audio: true });
  }
  function recordOnce(stream, maxSec, onTick) {
    return new Promise(resolve => {
      const chunks = [], mr = new MediaRecorder(stream);
      let text = '', rec = null, t = 0, stopped = false;
      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (SR) {
        try {
          rec = new SR(); rec.lang = 'en-US'; rec.continuous = true; rec.interimResults = false;
          rec.onresult = e => { for (let i = e.resultIndex; i < e.results.length; i++) if (e.results[i].isFinal) text += e.results[i][0].transcript + ' '; };
          rec.onerror = () => { }; rec.start();
        } catch (e) { rec = null; }
      }
      mr.ondataavailable = e => e.data.size && chunks.push(e.data);
      mr.onstop = () => {
        clearInterval(iv);
        const finish = () => resolve({ blob: new Blob(chunks, { type: mr.mimeType }), text: text.trim() });
        rec ? setTimeout(finish, 700) : finish();
      };
      const stop = () => { if (stopped) return; stopped = true; try { rec && rec.stop(); } catch (e) { } if (mr.state !== 'inactive') mr.stop(); };
      const iv = setInterval(() => { t++; onTick && onTick(t); if (maxSec && t >= maxSec) stop(); }, 1000);
      mr.start();
      resolve.stop = stop; recordOnce.stop = stop;
    });
  }

  // --------------------------------------------------------------- shell
  function setTimer(sec, onZero) {
    const el = document.getElementById('timer');
    if (!sec) { el.style.display = 'none'; return; }
    remaining = sec; el.textContent = fmt(remaining);
    timerId = setInterval(() => {
      remaining--; el.textContent = fmt(Math.max(remaining, 0));
      el.classList.toggle('low', remaining <= 30);
      if (remaining <= 0) { clearInterval(timerId); onZero && onZero(); }
    }, 1000);
  }
  function shell() {
    root.innerHTML = '';
    const head = h('div', { class: 'phead' },
      h('a', { class: 'btn sec', href: Q.back }, '← Back'),
      h('b', { class: 'sp' }, Q.taskName + ' · Q' + Q.n),
      h('span', { class: 'timer', id: 'timer' }, '--:--'));
    const body = h('div', { class: 'card', id: 'body' });
    const foot = h('div', { id: 'foot', style: 'margin-top:16px' });
    root.append(head, body, foot);
    return { body, foot };
  }
  function intro() {
    root.innerHTML = '';
    const lines = INTRO[Q.task] || [];
    const extra = C.time ? ['Süre: ' + (C.time >= 60 ? Math.round(C.time / 60) + ' dakika' : C.time + ' saniye') + '.'] : [];
    root.append(h('div', { class: 'card intro' },
      h('a', { class: 'small', href: Q.back }, '← Back'),
      h('h2', { style: 'margin:14px 0 0' }, Q.taskName),
      h('ul', {}, [...lines, ...extra].map(l => h('li', {}, l))),
      h('button', { class: 'btn big', onclick: start }, '▶ Start Exercise')));
  }
  function start() {
    if (synth) synth.getVoices();
    const { body, foot } = shell();
    mod = MODS[Q.task] || MODS.mcq;
    startedAt = Date.now();
    const sub = h('button', { class: 'btn big', onclick: () => submit(false) }, 'Submit');
    mod.render(body, foot, sub, () => submit(false));
    if (!mod.noSubmit) foot.append(sub);
    if (mod.timed !== false) setTimer(C.time, () => submit(true));
    else document.getElementById('timer').style.display = 'none';
  }
  async function submit(auto) {
    if (submitted) return; submitted = true;
    clearInterval(timerId); synth && synth.cancel();
    const secs = Math.round((Date.now() - startedAt) / 1000);
    const ans = await mod.collect();
    const foot = document.getElementById('foot'); foot.innerHTML = '<div class="small">Kaydediliyor…</div>';
    let res;
    try {
      const r = await fetch('/api/attempt', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question_id: Q.id, answer: ans, seconds: secs, mock: Q.mock })
      });
      res = await r.json();
      if (res.error) throw new Error(res.error);
    } catch (e) { foot.innerHTML = '<div class="err">Kaydedilemedi: ' + esc(e.message) + ' (oturum süresi dolmuş olabilir, sayfayı yenile)</div>'; submitted = false; return; }
    if (mod.afterSave) await mod.afterSave(res);
    const body = document.getElementById('body');
    document.getElementById('timer').style.display = 'none';
    const sec = h('div'); body.prepend(sec);
    mod.result(body, res, sec);
    foot.innerHTML = '';
    foot.append(h('div', { class: 'row' },
      h('a', { class: 'btn sec', href: Q.back }, Q.mock ? 'Mock ana sayfa' : 'Liste'),
      h('span', { class: 'sp' }),
      Q.next ? h('a', { class: 'btn', href: Q.next }, Q.mock ? 'Sonraki görev →' : 'Sonraki soru →') :
        (Q.mock ? h('a', { class: 'btn', href: '/mock/result' }, 'Sonucu gör') : '')));
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }
  function banner(res, label) {
    if (res.score == null) return h('div');
    return h('div', { class: 'scoreban' }, h('b', {}, (Math.round(res.score * 10) / 10) + ' / ' + res.max), label || 'puan');
  }
  function rating(res, parent, text) {
    const wrap = h('div', { class: 'card', style: 'margin-top:16px' }, h('h4', { style: 'margin:0' }, text || 'Kendini değerlendir (0–5)'));
    const st = h('div', { class: 'stars' });
    for (let i = 0; i <= 5; i++) st.append(h('button', {
      onclick: async e => {
        await fetch('/api/attempt/' + res.attempt_id + '/rating', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ rating: i }) });
        [...st.children].forEach((b, j) => b.classList.toggle('on', j === i));
        msg.textContent = 'Kaydedildi: ' + i + '/5';
      }
    }, String(i)));
    const msg = h('div', { class: 'small' }, 'Puanın istatistiklerine işlenir.');
    wrap.append(st, msg); parent.append(wrap);
  }

  // -------------------------------------------------------------- modules
  const MODS = {};

  MODS.fill_blanks = {
    render(body) {
      const p = h('div', { class: 'passage' });
      C.segments.forEach(s => {
        if (s.t != null) p.append(s.t); else {
          const b = s.b, inp = h('input', { maxlength: b.len, autocomplete: 'off', autocapitalize: 'off', spellcheck: 'false', style: '--n:' + b.len });
          inp.addEventListener('input', () => { if (inp.value.length >= b.len) { const n = [...body.querySelectorAll('input')]; const i = n.indexOf(inp); n[i + 1] && n[i + 1].focus(); } });
          p.append(h('span', { class: 'blank' }, b.prefix, inp));
        }
      });
      body.append(p);
    },
    collect: () => [...document.querySelectorAll('.blank input')].map(i => i.value),
    result(body, res) {
      body.prepend(banner(res));
      document.querySelectorAll('.blank').forEach((el, i) => {
        const d = res.details[i], inp = el.querySelector('input'); inp.disabled = true;
        el.classList.add(d.ok ? 'ok' : 'bad');
        if (!d.ok) el.append(h('small', {}, d.word));
      });
    }
  };

  function mcqBlock(q, i, body) {
    const wrap = h('div', { class: 'qblock', 'data-i': i }, h('h4', {}, (C.questions.length > 1 ? (i + 1) + '. ' : '') + q.q));
    q.options.forEach((o, j) => {
      const el = h('div', { class: 'opt' }, h('span', { class: 'k' }, 'ABCD'[j]), h('span', {}, o));
      el.onclick = () => { if (submitted) return; wrap.querySelectorAll('.opt').forEach(x => x.classList.remove('sel')); el.classList.add('sel'); };
      wrap.append(el);
    });
    return wrap;
  }
  MODS.mcq = {
    render(body) {
      const listening = C.audio != null;
      if (C.text) { if (C.title) body.append(h('h3', { style: 'margin-top:0' }, C.title)); body.append(h('div', { class: 'passage', id: 'passage' }, C.text)); }
      if (listening) body.append(audioBox(C.audio, Q.task === 'choose_response' ? 'Dinle' : 'Dinle (başlat)'));
      C.questions.forEach((q, i) => body.append(mcqBlock(q, i, body)));
      if (Q.task === 'choose_response' && !Q.review) { /* otomatik oynat */ setTimeout(() => body.querySelector('.audio .btn')?.click(), 400); }
    },
    collect: () => [...document.querySelectorAll('.qblock')].map(b => { const o = [...b.querySelectorAll('.opt')]; const i = o.findIndex(x => x.classList.contains('sel')); return i < 0 ? null : i; }),
    result(body, res) {
      body.prepend(banner(res, 'doğru'));
      document.querySelectorAll('.qblock').forEach((b, i) => {
        const d = res.details[i], o = b.querySelectorAll('.opt');
        o[d.correct].classList.add('ok');
        if (d.given != null && !d.ok) o[d.given].classList.add('bad');
        if (d.first != null) b.append(h('div', { class: 'explain' }, 'İlk denemedeki cevabın: ' + 'ABCDEF'[d.first] + (d.first === d.correct ? ' ✓' : ' ✗')));
        if (d.explain) b.append(h('div', { class: 'explain' }, d.explain));
      });
      if (C.notes) body.append(h('div', { class: 'small', style: 'margin-top:14px' }, '📝 ' + C.notes));
      // kelime / cümle analizi: metin, soru kökleri ve şıklar tıklanabilir olur
      const ps = document.getElementById('passage');
      if (ps && C.text) makeInteractive(ps, C.text);
      document.querySelectorAll('.qblock').forEach((b, i) => {
        const q = C.questions[i], h4 = b.querySelector('h4');
        if (h4 && q) { const pre = C.questions.length > 1 ? (i + 1) + '. ' : ''; h4.innerHTML = ''; h4.append(pre); const sp = h('span'); h4.append(sp); makeInteractive(sp, q.q); }
        b.querySelectorAll('.opt').forEach((o, j) => { const t = o.querySelector('span:last-child'); if (t && q) makeInteractive(t, q.options[j], { sent: false }); });
      });
      if (C.audio != null) {
        const t = typeof C.audio === 'string' ? C.audio : C.audio.map(l => l.s + ': ' + l.t).join('\n');
        const tr = h('div', { class: 'passage small', style: 'margin-top:8px' });
        makeInteractive(tr, t);
        body.append(h('details', { class: 'qblock', open: '' }, h('summary', { class: 'small' }, 'Transkript'), tr));
      }
    }
  };
  ['daily_life', 'passage', 'choose_response', 'conversation', 'announcement', 'academic_talk'].forEach(t => MODS[t] = MODS.mcq);

  MODS.build_sentence = {
    render(body) {
      C.items.forEach((it, idx) => {
        const ans = h('div', { class: 'chips ans' }), pool = h('div', { class: 'chips' });
        const mk = w => { const c = h('span', { class: 'chip' }, w); c.onclick = () => { if (submitted) return; (c.parentNode === pool ? ans : pool).append(c); }; return c; };
        it.words.forEach(w => pool.append(mk(w)));
        body.append(h('div', { class: 'qblock', 'data-i': idx }, h('div', { class: 'small' }, it.prompt), ans, pool));
      });
    },
    collect: () => [...document.querySelectorAll('.qblock')].map(b => [...b.querySelector('.ans').children].map(c => c.textContent)),
    result(body, res) {
      body.prepend(banner(res, 'doğru cümle'));
      document.querySelectorAll('.qblock').forEach((b, i) => {
        const d = res.details[i];
        b.append(h('div', { class: 'sentres ' + (d.ok ? 'ok' : 'bad') }, d.ok ? '✓ ' + d.correct : 'Doğrusu: ' + d.correct));
      });
    }
  };

  function writingModule(kind) {
    return {
      render(body) {
        if (kind === 'email') {
          body.append(h('div', { class: 'disc' }, h('b', {}, 'Durum'), C.scenario), h('p', {}, C.instructions));
        } else {
          body.append(h('div', { class: 'disc' }, h('b', {}, 'Professor'), C.professor));
          C.students.forEach(s => body.append(h('div', { class: 'disc' }, h('b', {}, s.name), s.text)));
        }
        const ta = h('textarea', { id: 'ta', placeholder: 'Buraya yaz…' }), wc = h('div', { class: 'wc', id: 'wc' }, '0 / ' + (C.min_words || 0) + ' kelime');
        ta.addEventListener('input', () => { const n = (ta.value.trim().match(/\S+/g) || []).length; wc.textContent = n + ' / ' + (C.min_words || 0) + ' kelime'; });
        body.append(ta, wc);
      },
      collect: () => ({ text: document.getElementById('ta').value }),
      result(body, res, sec) {
        document.getElementById('ta').readOnly = true;
        const wrap = h('div', { class: 'card', style: 'margin-top:16px' }, h('h4', { style: 'margin-top:0' }, 'Kontrol listesi'));
        (C.checklist || []).forEach(c => wrap.append(h('label', { class: 'chk' }, h('input', { type: 'checkbox' }), ' ' + c)));
        body.append(wrap);
        if (res.details && res.details.model) body.append(h('details', { class: 'qblock' }, h('summary', {}, 'Örnek cevabı göster'), h('div', { class: 'model', style: 'margin-top:8px' }, res.details.model)));
        rating(res, body);
      }
    };
  }
  MODS.email = writingModule('email');
  MODS.discussion = writingModule('discussion');

  // Listen & Repeat + Interview share a recording flow
  function speakingModule(isRepeat) {
    const items = isRepeat ? C.sentences : C.questions;
    const maxSec = isRepeat ? 12 : (C.time || 45);
    const blobs = [], texts = [];
    let stream = null, idx = 0, finishCb = null;
    return {
      noSubmit: true, timed: false,
      render(body, foot, sub, done) {
        if (!isRepeat) body.append(h('p', { class: 'small' }, C.intro));
        const box = h('div', { class: 'recbox' });
        body.append(box);
        const show = async () => {
          if (idx >= items.length) { done(); return; }
          box.innerHTML = '';
          box.append(h('div', { class: 'small' }, (idx + 1) + ' / ' + items.length));
          const big = h('div', { class: 'big' });
          const btn = h('button', { class: 'btn rec' }, '● Kaydı başlat'), listen = h('button', { class: 'btn sec', style: 'margin-right:8px' }, '▶ Tekrar dinle');
          if (isRepeat) big.textContent = 'Cümleyi dinle…'; else big.textContent = items[idx];
          box.append(big, listen, btn);
          const say = () => speak(items[idx], () => { if (isRepeat) big.textContent = 'Şimdi kaydet ve cümleyi tekrar et.'; });
          listen.onclick = say; setTimeout(say, 300);
          btn.onclick = async () => {
            if (btn.dataset.rec) { recordOnce.stop && recordOnce.stop(); return; }
            try { stream = stream || await getMic(); } catch (e) { big.innerHTML = '<span class="err">Mikrofon açılamadı: ' + esc(e.message) + '</span>'; return; }
            synth && synth.cancel(); listen.disabled = true;
            btn.dataset.rec = 1; btn.textContent = '■ Bitir';
            big.innerHTML = '<span class="dot"></span><span id="rt">0</span> sn / ' + maxSec;
            if (isRepeat) big.insertAdjacentText('beforeend', '  — ' + items[idx]);
            const r = await recordOnce(stream, maxSec, t => { const e = document.getElementById('rt'); if (e) e.textContent = t; });
            blobs[idx] = r.blob; texts[idx] = r.text; idx++; show();
          };
          if (!isRepeat) { /* sorular önce okunur */ }
        };
        show();
      },
      collect: () => (isRepeat ? texts.map(t => t || '') : { transcripts: texts.map(t => t || ''), n: items.length }),
      async afterSave(res) {
        stream && stream.getTracks().forEach(t => t.stop());
        for (let i = 0; i < blobs.length; i++) {
          if (!blobs[i]) continue;
          const fd = new FormData(); fd.append('attempt_id', res.attempt_id); fd.append('index', i); fd.append('audio', blobs[i], 'a.webm');
          try { await fetch('/api/upload', { method: 'POST', body: fd }); } catch (e) { }
        }
      },
      result(body, res) {
        body.innerHTML = '';
        const sec = h('div');
        if (isRepeat) {
          sec.append(banner(res, 'benzerlik (otomatik tahmin)'));
          res.details.forEach((d, i) => {
            const wrap = h('div', { class: 'qblock' }, h('div', {}, h('b', {}, d.target)),
              h('div', { class: 'small' }, 'Anlaşılan: ' + (d.heard || '(tanınmadı — tarayıcı konuşma tanımayı desteklemiyor olabilir)')));
            if (blobs[i]) wrap.append(h('audio', { controls: '', src: URL.createObjectURL(blobs[i]), style: 'margin-top:6px;width:100%' }));
            sec.append(wrap);
          });
        } else {
          items.forEach((q, i) => {
            const wrap = h('div', { class: 'qblock' }, h('b', {}, q));
            if (texts[i]) wrap.append(h('div', { class: 'small' }, 'Metin: ' + texts[i]));
            if (blobs[i]) wrap.append(h('audio', { controls: '', src: URL.createObjectURL(blobs[i]), style: 'margin-top:6px;width:100%' }));
            sec.append(wrap);
          });
        }
        body.append(sec);
        rating(res, body, 'Konuşmanı dinle ve kendini değerlendir (0–5)');
      }
    };
  }
  // modüller her soru için taze durum ister
  Object.defineProperty(MODS, 'listen_repeat', { get: () => (MODS._lr = MODS._lr || speakingModule(true)) });
  Object.defineProperty(MODS, 'interview', { get: () => (MODS._iv = MODS._iv || speakingModule(false)) });

  // ------------------------------------------------ kelime / cümle analizi
  const SAVED = new Set();
  fetch('/api/words').then(r => r.json()).then(a => a.forEach(w => SAVED.add(w.word.toLowerCase()))).catch(() => { });
  const SENT_RE = /[^.!?\n]+(?:[.!?]+["')\]]*)?|\n+|[.!?]+/g;
  function makeInteractive(el, text, opts) {
    el.innerHTML = ''; el.classList.add('inter');
    (String(text).match(SENT_RE) || [String(text)]).forEach(p => {
      if (/^\n+$/.test(p)) { el.append(document.createTextNode(p)); return; }
      const sent = h('span', { class: 'sent' }), full = p.trim();
      p.split(/([A-Za-z][A-Za-z'’-]*)/).forEach(tok => {
        if (/^[A-Za-z]/.test(tok)) {
          const w = h('span', { class: 'w' + (SAVED.has(tok.toLowerCase()) ? ' saved' : '') }, tok);
          w.dataset.s = full; sent.append(w);
        } else sent.append(document.createTextNode(tok));
      });
      if ((!opts || opts.sent !== false) && full.split(/\s+/).length >= 3) {
        const b = h('button', { class: 'sa', type: 'button', title: 'Cümleyi analiz et' }, '🔍'); b.dataset.s = full; sent.append(b);
      }
      el.append(sent);
    });
  }
  function refreshSaved() { document.querySelectorAll('.w').forEach(w => w.classList.toggle('saved', SAVED.has(w.textContent.toLowerCase()))); }
  const pop = () => { let p = document.getElementById('ai-pop'); if (!p) { p = h('div', { id: 'ai-pop', class: 'aipop' }); document.body.append(p); } return p; };
  const closePop = () => pop().classList.remove('open');
  async function post(url, body) {
    const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    let d = {}; try { d = await r.json(); } catch (e) { }
    return { ok: r.ok, d };
  }
  function errBox(d) {
    const e = h('div', {}, h('div', { class: 'err' }, d.error || 'Bir hata oluştu'));
    if (d.no_key) e.append(h('div', { class: 'small', style: 'margin-top:6px' }, h('a', { href: '/settings', style: 'text-decoration:underline' }, 'Ayarlar → Gemini API anahtarı ekle')));
    return e;
  }
  function openPop(title) {
    const p = pop(); p.innerHTML = ''; p.classList.add('open');
    p.append(h('div', { class: 'row' }, h('b', { style: 'font-size:19px' }, title), h('span', { class: 'sp' }), h('button', { class: 'xbtn', type: 'button', onclick: closePop }, 'Kapat')));
    const body = h('div', { style: 'margin-top:10px' }, h('span', { class: 'small' }, 'Yükleniyor…')); p.append(body);
    return body;
  }
  async function addWord(word, d, ctx, btn) {
    const { ok } = await post('/api/words', { word, pos: d.pos, meaning_tr: d.meaning_tr, meaning_en: d.meaning_en, context: ctx, question_id: Q.id });
    if (ok) { SAVED.add(word.toLowerCase()); if (d.word) SAVED.add(String(d.word).toLowerCase()); refreshSaved(); if (btn) { btn.textContent = '✓ Defterde'; btn.disabled = true; } }
  }
  async function showWord(word, sent) {
    const body = openPop(word);
    const { ok, d } = await post('/api/ai/word', { word, sentence: sent });
    body.innerHTML = '';
    if (!ok) { body.append(errBox(d)); return; }
    const lemma = (d.lemma || word).toLowerCase();
    body.append(
      h('div', { class: 'small' }, [d.pos, lemma !== word.toLowerCase() ? 'kök: ' + lemma : ''].filter(Boolean).join(' · ')),
      d.meaning_tr ? h('div', { style: 'font-size:20px;font-weight:700;margin:6px 0' }, d.meaning_tr) : '',
      h('div', {}, d.meaning_en || ''),
      (d.synonyms && d.synonyms.length) ? h('div', { class: 'small', style: 'margin-top:6px' }, 'Eş anlamlı: ' + d.synonyms.join(', ')) : '',
      d.note ? h('div', { class: 'explain' }, '💡 ' + d.note) : '',
      d.warning ? h('div', { class: 'small err', style: 'margin-top:6px' }, d.warning + ' (sözlük sonucu gösteriliyor)') : '',
      d.source === 'dictionary' ? h('div', { class: 'small', style: 'margin-top:6px' }, 'İngilizce sözlük sonucu. Türkçe ve bağlama göre açıklama için ', h('a', { href: '/settings', style: 'text-decoration:underline' }, 'Gemini anahtarı ekle'), '.') : '',
      h('div', { class: 'small', style: 'margin:10px 0 4px' }, '“' + sent + '”'));
    const b = h('button', { class: 'btn', type: 'button' }, SAVED.has(lemma) ? '✓ Defterde' : '⭐ Kelime defterime ekle');
    if (SAVED.has(lemma)) b.disabled = true; else b.onclick = () => addWord(lemma, { ...d, word }, sent, b);
    body.append(b);
  }
  async function showSentence(sent) {
    const body = openPop('Cümle analizi');
    const { ok, d } = await post('/api/ai/sentence', { sentence: sent, context: C.title || '' });
    body.innerHTML = '';
    if (!ok) { body.append(errBox(d)); return; }
    body.append(h('div', { class: 'small', style: 'margin-bottom:8px' }, '“' + sent + '”'),
      h('div', { style: 'font-size:17px;font-weight:700' }, d.translation_tr || ''),
      d.simple_en ? h('div', { style: 'margin:8px 0' }, h('span', { class: 'small' }, 'Daha basit: '), d.simple_en) : '');
    if (d.structure && d.structure.length) body.append(h('ul', { style: 'margin:8px 0;padding-left:20px' }, d.structure.map(x => h('li', {}, x))));
    if (d.hard_words && d.hard_words.length) {
      const box = h('div', { style: 'margin:8px 0' }, h('div', { class: 'small' }, 'Zor kelimeler:'));
      d.hard_words.forEach(w => {
        const add = h('button', { class: 'xbtn', type: 'button', style: 'margin-left:8px;background:var(--brand-l);color:var(--brand)' }, '⭐ ekle');
        add.onclick = () => addWord(String(w.word).toLowerCase(), { meaning_tr: w.meaning_tr, word: w.word }, sent, add);
        box.append(h('div', {}, h('b', {}, w.word), ' — ' + (w.meaning_tr || ''), add));
      });
      body.append(box);
    }
    if (d.tip) body.append(h('div', { class: 'explain' }, '💡 ' + d.tip));
    const save = h('button', { class: 'btn', type: 'button', style: 'margin-top:10px' }, '📓 Cümle defterime kaydet');
    save.onclick = async () => { const r = await post('/api/sentences', { question_id: Q.id, sentence: sent, analysis: d }); if (r.ok) { save.textContent = '✓ Kaydedildi'; save.disabled = true; } };
    body.append(save);
  }
  document.addEventListener('click', e => {
    const w = e.target.closest('.w');
    if (w && w.closest('.inter')) { showWord(w.textContent, w.dataset.s); return; }
    const b = e.target.closest('.sa');
    if (b) showSentence(b.dataset.s);
  });

  // ------------------------------------------------ inceleme modu (çözülmüş soruya geri dön)
  function startReview() {
    const { body, foot } = shell(); mod = MODS.mcq; submitted = true;
    document.getElementById('timer').style.display = 'none';
    mod.render(body);
    mod.result(body, { score: null, max: 0, details: Q.review });
    body.prepend(h('div', { class: 'small', style: 'margin-bottom:12px' }, '🔍 İnceleme modu: bir kelimeye tıkla, cümlenin sonundaki 🔍 ile cümleyi analiz et.'));
    foot.append(h('a', { class: 'btn sec', href: Q.back }, '← Liste'));
  }

  window.addEventListener('beforeunload', () => synth && synth.cancel());
  Q.review ? startReview() : intro();
})();
