const $ = (id) => document.getElementById(id);
const NAMES = { plain: 'Plain', happy: 'Happy', sad: 'Sad', angry: 'Angry', afraid: 'Afraid', confused: 'Confused', whisper: 'Whisper', shout: 'Shout' };
const SOUNDS = { none: 'No sound', laugh: 'Laugh', cry: 'Cry', sigh: 'Sigh', cough: 'Cough' };
const time = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
const show = (id) => ['start', 'wait', 'studio'].forEach((x) => { $(x).hidden = x !== id; });

async function call(path, options) {
  let res;
  try { res = await fetch(path, options); } catch { throw new Error("Couldn't reach the app. Check your connection and try again."); }
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof body.detail === 'string' ? body.detail : 'Something went wrong. Try again.');
  return body;
}
const option = (value, text) => new Option(text, value);

/* ---------- start ---------- */
const SPECIMENS = [
  ['angry', 'hi', 'मैंने कहा था, यहीं रुको!', 'Angry, in Hindi'],
  ['whisper', 'ta', 'சத்தம் போடாதே...', 'Whispered, in Tamil'],
  ['happy', 'bn', 'তুমি ফিরে এসেছ!', 'Happy, in Bengali'],
  ['afraid', 'ml', 'ആരാ അവിടെ?', 'Afraid, in Malayalam'],
  ['shout', 'te', 'ఆగు! అక్కడే ఆగు!', 'Shouted, in Telugu'],
];
let turn = 0;
if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
  setInterval(() => {
    if ($('start').hidden || document.hidden) return;
    const [feeling, lang, text, caption] = SPECIMENS[++turn % SPECIMENS.length];
    Object.assign($('specimen'), { textContent: text, lang });
    $('specimen').dataset.feeling = 'plain';
    requestAnimationFrame(() => requestAnimationFrame(() => { $('specimen').dataset.feeling = feeling; }));
    $('caption').textContent = caption;
  }, 3200);
}

const settings = await call('/api/config');
for (const [k, v] of Object.entries(settings.languages)) $('language').add(option(k, v));
for (const [k, v] of Object.entries(settings.voices)) $('voice').add(option(k, v));
$('practice').hidden = !settings.practice;
$('same').hidden = settings.expressive;

const fail = (message) => { show('start'); $('go').disabled = false; $('error').textContent = message; $('error').hidden = false; };
function picked() {
  const f = $('file').files[0];
  $('picked').textContent = f ? f.name : 'Choose a clip';
  $('hint').textContent = f ? `${(f.size / 1048576).toFixed(1)} MB. Choose again to replace it` : 'Up to 30 seconds, one person speaking clearly';
  $('error').hidden = true;
}
$('file').onchange = picked;
for (const type of ['dragover', 'dragleave', 'drop']) {
  $('drop').addEventListener(type, (e) => {
    e.preventDefault();
    $('drop').classList.toggle('over', type === 'dragover');
    if (type === 'drop' && e.dataTransfer.files.length) { $('file').files = e.dataTransfer.files; picked(); }
  });
}
$('form').onsubmit = async (e) => {
  e.preventDefault();
  $('go').disabled = true;
  $('error').hidden = true;
  try { follow(await call('/api/jobs', { method: 'POST', body: new FormData($('form')) })); } catch (err) { fail(err.message); }
};
$('again').onclick = () => { stop(); history.replaceState(null, '', '/'); location.reload(); };

/* ---------- waiting ---------- */
async function follow(job) {
  history.replaceState(null, '', `#${job.id}`);
  for (;;) {
    if (job.status === 'failed') { history.replaceState(null, '', '/'); return fail(job.error); }
    if (job.status === 'done') return open(job);
    show('wait');
    $('target').textContent = settings.languages[job.language];
    const items = [...$('steps').children];
    const at = items.findIndex((li) => li.dataset.step === job.step);
    items.forEach((li, i) => { li.className = i < at ? 'past' : i === at ? 'now' : ''; });
    await new Promise((r) => setTimeout(r, 700));
    try { job = await call(`/api/jobs/${job.id}`); } catch (err) { return fail(err.message); }
  }
}

/* ---------- studio ----------
   The picture is the clock. All three takes play together through Web Audio and
   only one is audible, so switching takes never loses your place. */
const video = $('video');
let job, ctx, sources = [], buffers = {}, gains = {}, take = 'feeling', startedAt = 0;

async function load() {
  ctx ??= new AudioContext();
  const files = { original: 'original.wav', flat: 'flat.wav', feeling: 'feeling.wav' };
  await Promise.all(Object.entries(files).map(async ([name, file]) => {
    const res = await fetch(`/api/jobs/${job.id}/files/${file}?v=${job.version}`);
    if (!res.ok) throw new Error('The audio could not be loaded. Reload the page.');
    buffers[name] = await ctx.decodeAudioData(await res.arrayBuffer());
    if (!gains[name]) { gains[name] = ctx.createGain(); gains[name].connect(ctx.destination); }
    gains[name].gain.value = name === take ? 1 : 0;
  }));
}
function silence() { sources.forEach((s) => s.stop()); sources = []; }
function sound() {
  silence();
  const at = video.currentTime;
  startedAt = ctx.currentTime - at;
  for (const [name, buffer] of Object.entries(buffers)) {
    if (at >= buffer.duration) continue;
    const s = ctx.createBufferSource();
    s.buffer = buffer; s.connect(gains[name]); s.start(0, at); sources.push(s);
  }
}
function stop() { video.pause(); silence(); }
video.onplaying = () => { sound(); $('play').className = 'play on'; $('play').ariaLabel = 'Pause'; };
video.onwaiting = silence;
video.onpause = () => { silence(); $('play').className = 'play'; $('play').ariaLabel = 'Play'; };
video.onseeked = () => { if (!video.paused) sound(); paint(); };
$('play').onclick = async () => { await ctx.resume(); if (video.paused) video.play(); else video.pause(); };
$('seek').oninput = () => { video.currentTime = +$('seek').value; };
document.querySelectorAll('[name=take]').forEach((r) => {
  r.onchange = () => {
    take = r.value;
    for (const [name, g] of Object.entries(gains)) g.gain.setTargetAtTime(name === take ? 1 : 0, ctx.currentTime, 0.02);
    paint();
  };
});

let shown = '';
function paint() {
  if (!job) return;
  const t = video.currentTime;
  $('seek').value = t;
  $('clock').textContent = time(t);
  const i = job.lines.findIndex((l, n) => t >= l.start && t < (job.lines[n + 1]?.start ?? job.seconds));
  const key = `${i}/${take}/${job.version}`;
  if (key === shown) return;
  shown = key;
  const l = job.lines[i];
  $('sub').textContent = l ? (take === 'original' ? l.text : l.dub) : '';
  $('sub').dataset.feeling = l && take !== 'flat' ? l.feeling : 'plain';
  [...$('lines').children].forEach((row, n) => row.classList.toggle('now', n === i));
}
(function frame() {
  if (job && !video.paused) {
    paint();
    if (sources.length && Math.abs(ctx.currentTime - startedAt - video.currentTime) > 0.15) sound();
  }
  requestAnimationFrame(frame);
}());

function why(l) {
  if (l.fit === 'long') return 'Too long for its gap. Shorten the words.';
  if (l.confidence === null) return 'Your choice';
  if (l.confidence < 0.6) return `${Math.round(l.confidence * 100)}% sure. Check this one`;
  return `${Math.round(l.confidence * 100)}% sure`;
}
function rows() {
  $('lines').replaceChildren(...job.lines.map((l, i) => {
    const row = $('row').content.firstElementChild.cloneNode(true);
    const q = (s) => row.querySelector(s);
    const text = q('.line'), save = q('.save'), note = q('.note');
    q('.time').textContent = time(l.start);
    q('.time').ariaLabel = `Go to ${time(l.start)}`;
    q('.time').onclick = () => { video.currentTime = l.start + 0.01; };
    text.textContent = l.dub; text.dataset.feeling = l.feeling; text.lang = job.language;
    text.ariaLabel = `Line ${i + 1}, ${settings.languages[job.language]}`;
    q('.from').textContent = l.text;
    settings.feelings.forEach((f) => q('.feeling').add(option(f, NAMES[f])));
    settings.sounds.forEach((s) => q('.sound').add(option(s, SOUNDS[s])));
    q('.feeling').value = l.feeling; q('.sound').value = l.sound;
    note.textContent = why(l);
    const now = () => ({ dub: text.textContent.trim(), feeling: q('.feeling').value, sound: q('.sound').value });
    const changed = () => {
      const n = now();
      text.dataset.feeling = n.feeling;
      save.hidden = !n.dub || (n.dub === l.dub && n.feeling === l.feeling && n.sound === l.sound);
    };
    text.oninput = changed; q('.feeling').onchange = changed; q('.sound').onchange = changed;
    text.onkeydown = (e) => { if (e.key === 'Enter') { e.preventDefault(); if (!save.hidden) save.click(); } };
    save.onclick = async () => {
      const n = now();
      const change = Object.fromEntries(Object.entries(n).filter(([k, v]) => v !== l[k]));
      row.classList.add('busy'); save.disabled = true; note.textContent = 'Recording...';
      try {
        const next = await call(`/api/jobs/${job.id}/lines/${i}`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(change) });
        const at = Math.max(0, l.start - 0.2);
        stop(); job = next;
        await load();
        rows(); media(at);
      } catch (err) { row.classList.remove('busy'); save.disabled = false; note.textContent = err.message; }
    };
    return row;
  }));
  shown = '';
  paint();
}
function media(at = 0) {
  const name = job.video ? 'dub.mp4' : 'dub.m4a';
  video.src = `/api/jobs/${job.id}/files/${name}?v=${job.version}`;
  video.onloadedmetadata = () => { video.currentTime = at; };
  $('download').href = `/api/jobs/${job.id}/files/${name}?download=true&v=${job.version}`;
}
async function open(next) {
  job = next;
  try { await load(); } catch (err) { return fail(err.message); }
  $('practice').hidden = !job.practice;
  document.querySelector('.screen').classList.toggle('sound-only', !job.video);
  $('seek').max = job.seconds;
  $('again').hidden = false;
  show('studio');
  rows(); media();
}

if (location.hash.length === 23) {
  call(`/api/jobs/${location.hash.slice(1)}`).then(follow).catch(() => history.replaceState(null, '', '/'));
}
