// Cine Universal Tenorio: pantallas de la aplicación. Sin librerías.
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const money = cents => new Intl.NumberFormat('es-US', { style: 'currency', currency: 'USD' }).format(cents / 100);
const cap = s => s.charAt(0).toUpperCase() + s.slice(1);
const asDate = s => new Date(s.length === 10 ? s + 'T00:00:00' : s);
const dayName = s => cap(asDate(s).toLocaleDateString('es', { weekday: 'long', day: 'numeric', month: 'long' }));
const longDate = s => asDate(s).toLocaleDateString('es', { day: 'numeric', month: 'long', year: 'numeric' });
const hour = s => s.slice(11, 16);
const plain = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

const state = { user: null, movies: [], tab: 'now', query: '', genre: '' };
let visit = 0;   // cambia en cada pantalla: descarta respuestas que llegan tarde
let timer = null;

async function api(path, method = 'GET', data) {
  let res;
  try {
    res = await fetch('/api' + path, {
      method,
      ...(method !== 'GET' && { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data ?? {}) }),
    });
  } catch {
    throw { message: 'No hay conexión con el servidor. Revisa que siga encendido.' };
  }
  const out = await res.json().catch(() => ({}));
  if (!res.ok) throw { message: out.error || 'Algo falló. Inténtalo otra vez.', field: out.field, status: res.status };
  return out;
}

let toastTimer;
function toast(message) {
  clearTimeout(toastTimer);
  $('toast').textContent = message;
  $('toast').hidden = false;
  toastTimer = setTimeout(() => { $('toast').hidden = true; }, 4500);
}

const photo = (m, url) => url ? `<img src="${esc(url)}" alt="" data-art="${esc(m.id)}">` : Art.draw(m);
const picture = m => photo(m, m.poster);
// Las imágenes de los tráilers son horizontales; los pósteres de TMDB, verticales.
const wide = m => m.poster.startsWith('https://i.ytimg.com/') ? 'wide' : '';
const heart = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 20.5S3.5 15.4 3.5 9.2A4.7 4.7 0 0 1 12 6.6a4.7 4.7 0 0 1 8.5 2.6c0 6.2-8.5 11.3-8.5 11.3z"/></svg>';
const favButton = m => `<button class="fav" data-fav="${esc(m.id)}" aria-pressed="${m.favorite}" aria-label="Favorita: ${esc(m.title)}">${heart}</button>`;
const facts = m => [m.runtime && `${m.runtime} min`, m.genres, m.score && `${m.score} / 10 en TMDB`].filter(Boolean).join(' · ');
const trailer = m => m.trailer || 'https://www.youtube.com/results?search_query=' + encodeURIComponent(m.original_title + ' tráiler oficial');

function show(html, title) {
  $('main').innerHTML = html;
  document.title = title ? `${title} · Cine Universal Tenorio` : 'Cine Universal Tenorio';
}

function drawNav() {
  const here = location.hash || '#/';
  const link = (href, text) => `<a href="${href}" ${here === href ? 'aria-current="page"' : ''}>${text}</a>`;
  $('nav').innerHTML = link('#/', 'Cartelera') + (state.user
    ? link('#/entradas', 'Mis entradas') + `<button id="logout" title="${esc(state.user.email)}">Salir</button>`
    : link('#/entrar', 'Iniciar sesión'));
}

async function loadMovies() {
  const data = await api('/movies');
  state.movies = data.movies;
  const when = data.updatedAt ? longDate(data.updatedAt) : '';
  $('source').textContent = data.source === 'tmdb'
    ? `Cartelera actualizada el ${when}. Este producto usa la API de TMDB, pero no está avalado ni certificado por TMDB.`
    : 'Cartelera revisada el 30 de diciembre de 2026 con fechas de estreno de Estados Unidos. Las imágenes son de los tráilers publicados en YouTube y pertenecen a sus dueños.';
}

/* ---------- Cartelera ---------- */
const TABS = { now: 'En cartelera', soon: 'Próximamente', series: 'Series', fav: 'Favoritas' };
const inTab = {
  now: m => m.kind === 'movie' && m.status === 'now',
  soon: m => m.kind === 'movie' && m.status === 'soon',
  series: m => m.kind === 'series',
  fav: m => m.favorite,
};

async function home(_, v) {
  await loadMovies();
  if (v !== visit) return;
  const top = state.movies.find(inTab.now);
  const genres = [...new Set(state.movies.flatMap(m => m.genres.split(', ')).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'es'));
  if (!genres.includes(state.genre)) state.genre = '';
  show(`${top ? `<section class="hero"><div><h1>${esc(top.title)}</h1><p class="sub">${esc(facts(top))}</p><p>${esc(top.overview)}</p>
    <div class="row"><a class="btn main" href="#/titulo/${esc(top.id)}">Comprar entradas</a><a class="btn" href="${esc(trailer(top))}" target="_blank" rel="noopener">Ver tráiler</a></div></div>
    <div class="pic">${photo(top, top.backdrop)}</div></section>` : ''}
    <section class="wrap pad stack"><div class="filters"><div class="seg" id="tabs">${Object.entries(TABS).map(([k, n]) => `<button data-tab="${k}">${n}</button>`).join('')}</div>
    <div class="find"><input id="search" type="search" placeholder="Buscar título, actor o director" aria-label="Buscar" value="${esc(state.query)}">
    <select id="genre" aria-label="Género"><option value="">Todos los géneros</option>${genres.map(g => `<option ${g === state.genre ? 'selected' : ''}>${esc(g)}</option>`).join('')}</select></div></div>
    <div class="grid" id="grid" aria-live="polite"></div></section>`);
  drawGrid();
}

function drawGrid() {
  if (!$('grid')) return;
  for (const b of $('tabs').children) b.setAttribute('aria-pressed', b.dataset.tab === state.tab);
  const q = plain(state.query.trim());
  const list = state.movies.filter(m => inTab[state.tab](m)
    && (!state.genre || m.genres.split(', ').includes(state.genre))
    && (!q || plain([m.title, m.original_title, m.director, m.cast_names].join(' ')).includes(q)));
  $('grid').innerHTML = list.map(m => `<article class="card ${wide(m)}"><a href="#/titulo/${esc(m.id)}"><div class="poster">${picture(m)}${m.poster ? '' : `<b>${esc(m.title)}</b>`}</div>
    <div>${m.poster ? `<h3>${esc(m.title)}</h3>` : ''}<span class="sub small">${esc(m.status === 'soon' && m.release_date ? 'Estreno: ' + longDate(m.release_date) : facts(m))}</span></div></a>${favButton(m)}</article>`).join('')
    || `<div class="empty" style="grid-column:1/-1"><p>${q || state.genre ? 'Ningún título coincide con tu búsqueda.' : state.tab === 'fav' ? 'Aún no tienes favoritas. Toca el corazón de un título para guardarlo aquí.' : 'No hay títulos en esta sección.'}</p></div>`;
}

/* ---------- Ficha ---------- */
async function film(id, v) {
  const { movie: m, showtimes } = await api('/movies/' + encodeURIComponent(id));
  if (v !== visit) return;
  const days = [...new Set(showtimes.map(s => s.day))];
  const rows = [['Dirección', m.director], ['Reparto', m.cast_names], ['Estreno', m.release_date && longDate(m.release_date)], ['Título original', m.original_title !== m.title && m.original_title]].filter(r => r[1]);
  show(`<div class="wrap pad stack" style="gap:36px"><div class="film ${wide(m)}"><div class="poster">${picture(m)}</div><div class="stack"><h1>${esc(m.title)}</h1><p class="sub">${esc(facts(m))}</p><p>${esc(m.overview || 'Todavía no hay sinopsis en español.')}</p>
    <dl>${rows.map(([a, b]) => `<dt>${a}</dt><dd>${esc(b)}</dd>`).join('')}</dl><div class="row"><a class="btn" href="${esc(trailer(m))}" target="_blank" rel="noopener">Ver tráiler</a></div></div></div>
    ${m.kind === 'series' ? '<div class="empty"><p>Es una serie de televisión, así que no tiene funciones en el cine.</p><a class="btn" href="#/">Ver la cartelera</a></div>'
      : days.length ? `<section class="stack"><h2>Elige tu función</h2><div class="seg" id="days">${days.map((d, i) => `<button data-day="${d}" aria-pressed="${!i}">${dayName(d)}</button>`).join('')}</div><div class="times" id="times"></div></section>`
      : `<div class="empty"><p>${m.status === 'soon' ? 'Las entradas saldrán a la venta cuando se estrene.' : 'No quedan funciones por ahora.'}</p></div>`}</div>`, m.title);
  if (!days.length) return;
  const draw = day => {
    for (const b of $('days').children) b.setAttribute('aria-pressed', b.dataset.day === day);
    $('times').innerHTML = showtimes.filter(s => s.day === day).map(s => `<a class="time ${s.free ? '' : 'full'}" href="#/funcion/${s.id}"><b>${hour(s.startsAt)}</b><span>${esc(s.format)} · ${esc(s.language)}</span><span class="sub small">Sala ${s.room} · ${money(s.price)}</span><span class="sub small">${s.free ? s.free + ' asientos libres' : 'Agotada'}</span></a>`).join('');
  };
  $('days').onclick = e => { if (e.target.dataset.day) draw(e.target.dataset.day); };
  draw(days[0]);
}

/* ---------- Asientos y pago ---------- */
const savedKey = id => 'asientos-' + id;

async function booking(id, v) {
  const s = await api('/showtimes/' + encodeURIComponent(id));
  if (v !== visit) return;
  if (s.expired) return show('<div class="wrap pad"><div class="empty"><h1>Esta función ya empezó</h1><a class="btn main" href="#/">Ver la cartelera</a></div></div>', s.title);
  let saved = [];
  try { saved = JSON.parse(sessionStorage.getItem(savedKey(id))) || []; } catch { /* selección dañada: se empieza de cero */ }
  const picked = new Set(s.mine.length ? s.mine : saved.filter(x => !s.taken.includes(x)));
  const sort = () => [...picked].sort((a, b) => a[0].localeCompare(b[0]) || a.slice(1) - b.slice(1));
  const head = `<div><h1>${esc(s.title)}</h1><p class="sub">${dayName(s.startsAt)}, ${hour(s.startsAt)} · Sala ${s.room} · ${esc(s.format)} · ${esc(s.language)}</p></div>`;

  function choose() {
    clearInterval(timer);
    show(`<div class="wrap pad stack" style="gap:28px">${head}<div class="buy"><div class="room"><div class="screen">Pantalla</div>
      ${[...s.rows].map(r => `<div class="line"><span>${r}</span>${Array.from({ length: s.cols }, (_, i) => { const n = r + (i + 1), off = s.taken.includes(n); return `<button class="seat" data-seat="${n}" aria-label="Asiento ${n}${off ? ', ocupado' : ''}" aria-pressed="${picked.has(n)}" ${off ? 'disabled' : ''}>${off ? '×' : i + 1}</button>`; }).join('')}</div>`).join('')}
      <div class="row key"><span><i style="background:var(--red)"></i>Libre</span><span><i style="background:var(--gold)"></i>Tu elección</span><span><i style="background:#2c2938"></i>Ocupado (×)</span></div></div>
      <aside class="panel"><h2>Tus asientos</h2><div id="pick" aria-live="polite" class="sum"></div><p class="error" id="err" role="alert"></p><button class="btn main" id="go"></button></aside></div></div>`, s.title);
    const draw = () => {
      const list = sort();
      $('pick').innerHTML = list.length ? `<div><b>${list.join(', ')}</b></div><div><span>${list.length} × ${money(s.price)}</span><span>${money(list.length * s.price)}</span></div>` : `<p class="sub">Toca los asientos que quieras, hasta ${s.maxSeats}.</p>`;
      $('go').textContent = state.user ? 'Continuar al pago' : 'Iniciar sesión y continuar';
      $('go').disabled = !list.length;
      sessionStorage.setItem(savedKey(id), JSON.stringify(list));
    };
    draw();
    document.querySelector('.room').onclick = e => {
      const n = e.target.dataset.seat;
      if (!n) return;
      if (!picked.delete(n)) {
        if (picked.size >= s.maxSeats) return toast(`Puedes elegir hasta ${s.maxSeats} asientos.`);
        picked.add(n);
      }
      e.target.setAttribute('aria-pressed', picked.has(n));
      draw();
    };
    $('go').onclick = async () => {
      if (!state.user) { sessionStorage.setItem('volver', location.hash); location.hash = '#/entrar'; return; }
      $('go').disabled = true;
      try {
        const held = await api(`/showtimes/${id}/hold`, 'POST', { seats: sort() });
        if (v === visit) pay(held.holdSeconds);
      } catch (e) {
        if (v !== visit) return;
        if (e.status === 401) { state.user = null; drawNav(); }
        if (e.status === 409) {
          const fresh = await api('/showtimes/' + id).catch(() => null);
          if (v !== visit) return;
          if (fresh) { s.taken = fresh.taken; s.taken.forEach(x => picked.delete(x)); }
          choose();
        } else draw();
        $('err').textContent = e.message;
      }
    };
  }

  function pay(seconds) {
    const seats = sort(), snacks = {}, requestKey = crypto.randomUUID(), end = Date.now() + seconds * 1000;
    show(`<div class="wrap pad stack" style="gap:28px">${head}<div class="buy"><div class="stack">
      <section class="panel"><h2>¿Algo de la dulcería?</h2><div>${s.snacks.map(x => `<div class="snack"><div><h3>${esc(x.name)}</h3><span class="sub small">${esc(x.detail)} · ${money(x.price)}</span></div><div class="qty"><button data-snack="${x.id}" data-step="-1" aria-label="Quitar ${esc(x.name)}">−</button><output id="q-${x.id}">0</output><button data-snack="${x.id}" data-step="1" aria-label="Agregar ${esc(x.name)}">+</button></div></div>`).join('')}</div></section>
      <section class="panel"><h2>Pago</h2><div class="test"><p><b>Cobro de prueba.</b> No se mueve dinero. No escribas tu tarjeta real: la página solo acepta la de prueba.</p><button type="button" class="btn" id="fill">Usar tarjeta de prueba</button></div>
      <form id="card" novalidate><label>Número de tarjeta de prueba<input name="number" inputmode="numeric" autocomplete="off" maxlength="19" placeholder="4242 4242 4242 4242"></label>
      <div class="two"><label>Vencimiento<input name="expiry" inputmode="numeric" autocomplete="off" maxlength="5" placeholder="MM/AA"></label><label>Código<input name="cvc" inputmode="numeric" autocomplete="off" maxlength="3" placeholder="123"></label></div>
      <p class="error" id="err" role="alert"></p><button class="btn main" id="payBtn"></button></form></section></div>
      <aside class="panel"><h2>Resumen</h2><p>Tus asientos están apartados durante <b id="clock"></b>.</p><div class="sum" id="sum"></div><button class="btn" id="back">Cambiar asientos</button></aside></div></div>`, 'Pago');
    scrollTo(0, 0);
    const draw = () => {
      const food = s.snacks.reduce((t, x) => t + x.price * (snacks[x.id] || 0), 0);
      const total = seats.length * (s.price + s.fee) + food;
      $('sum').innerHTML = `<div><span>Entradas (${seats.join(', ')})</span><span>${money(seats.length * s.price)}</span></div>${food ? `<div><span>Dulcería</span><span>${money(food)}</span></div>` : ''}<div><span>Cargo por servicio</span><span>${money(seats.length * s.fee)}</span></div><div class="total"><span>Total</span><span>${money(total)}</span></div>`;
      $('payBtn').textContent = 'Pagar ' + money(total);
    };
    draw();
    const tick = () => {
      const left = Math.max(0, Math.ceil((end - Date.now()) / 1000));
      $('clock').textContent = `${Math.floor(left / 60)}:${String(left % 60).padStart(2, '0')}`;
      if (!left) { choose(); $('err').textContent = 'Se acabó el tiempo. Confirma tus asientos otra vez.'; }
    };
    clearInterval(timer);
    timer = setInterval(tick, 1000);
    tick();
    document.querySelector('.buy').onclick = e => {
      const k = e.target.dataset.snack;
      if (!k) return;
      snacks[k] = Math.min(10, Math.max(0, (snacks[k] || 0) + Number(e.target.dataset.step)));
      $('q-' + k).textContent = snacks[k];
      draw();
    };
    const form = $('card');
    form.oninput = e => {
      const digits = e.target.value.replace(/\D/g, '');
      if (e.target.name === 'number') e.target.value = digits.slice(0, 16).replace(/(.{4})(?=.)/g, '$1 ');
      if (e.target.name === 'expiry' && e.inputType !== 'deleteContentBackward') e.target.value = digits.length > 2 ? digits.slice(0, 2) + '/' + digits.slice(2, 4) : digits;
      if (e.target.name === 'cvc') e.target.value = digits;
    };
    $('fill').onclick = () => {
      form.number.value = '4242 4242 4242 4242';
      form.expiry.value = '12/' + String(new Date().getFullYear() + 3).slice(2);
      form.cvc.value = '123';
      $('payBtn').focus();
    };
    $('back').onclick = choose;
    form.onsubmit = async e => {
      e.preventDefault();
      const card = Object.fromEntries(new FormData(form));
      $('payBtn').disabled = true;
      $('err').textContent = '';
      for (const i of form.querySelectorAll('input')) i.removeAttribute('aria-invalid');
      try {
        const { code } = await api(`/showtimes/${id}/pay`, 'POST', { seats, snacks, card, requestKey });
        clearInterval(timer);
        sessionStorage.removeItem(savedKey(id));
        toast(`Pago de prueba aprobado. Tu código es ${code}.`);
        if (v === visit) location.hash = '#/entradas';
      } catch (x) {
        if (v !== visit || !$('payBtn')) return;
        $('payBtn').disabled = false;
        $('err').textContent = x.message;
        if (x.field && form[x.field]) { form[x.field].setAttribute('aria-invalid', 'true'); form[x.field].focus(); }
      }
    };
  }

  s.mine.length && state.user ? pay(s.holdSeconds) : choose();
}

/* ---------- Cuenta ---------- */
function account() {
  if (state.user) { location.hash = '#/'; return; }
  let creating = false;
  const draw = () => {
    show(`<div class="auth"><div class="pic">${Art.draw({ id: 'espacio' })}</div><div class="stack"><h1>${creating ? 'Crea tu cuenta' : 'Inicia sesión'}</h1><p class="sub">${creating ? 'Con ella guardas favoritas y compras entradas.' : 'Entra para comprar entradas y ver tus compras.'}</p>
      <form id="auth" novalidate>${creating ? '<label>Nombre<input name="name" autocomplete="name" maxlength="60"></label>' : ''}<label>Correo<input name="email" type="email" autocomplete="email" maxlength="254"></label>
      <label>Contraseña<input name="password" type="password" autocomplete="${creating ? 'new-password' : 'current-password'}" maxlength="128">${creating ? '<span class="sub small">Al menos 8 caracteres. No uses la de otro sitio.</span>' : ''}</label>
      <p class="error" id="err" role="alert"></p><button class="btn main">${creating ? 'Crear cuenta' : 'Entrar'}</button></form>
      <button class="btn" id="swap">${creating ? 'Ya tengo cuenta' : 'Crear una cuenta nueva'}</button></div></div>`, creating ? 'Crear cuenta' : 'Iniciar sesión');
    $('swap').onclick = () => { creating = !creating; draw(); $('auth').querySelector('input').focus(); };
    $('auth').onsubmit = async e => {
      e.preventDefault();
      const form = e.target, button = form.querySelector('button');
      button.disabled = true;
      $('err').textContent = '';
      for (const i of form.querySelectorAll('input')) i.removeAttribute('aria-invalid');
      try {
        state.user = (await api(creating ? '/register' : '/login', 'POST', Object.fromEntries(new FormData(form)))).user;
        const back = sessionStorage.getItem('volver') || '#/';
        sessionStorage.removeItem('volver');
        toast(`Hola, ${state.user.name}.`);
        location.hash = back;
      } catch (x) {
        button.disabled = false;
        $('err').textContent = x.message;
        const input = x.field && form.querySelector(`[name=${x.field}]`);
        if (input) { input.setAttribute('aria-invalid', 'true'); input.focus(); }
      }
    };
  };
  draw();
}

/* ---------- Mis entradas ---------- */
// Código de barras Code 39 real: cualquier lector puede leerlo.
function barcode(text) {
  const chars = '1234567890ABCDEFGHIJKLMNOPQRSTUVWXYZ-. *';
  const bars = ['10001', '01001', '11000', '00101', '10100', '01100', '00011', '10010', '01010', '00110'];
  const gaps = ['0100', '0010', '0001', '1000'];
  let x = 10, out = '';
  for (const c of `*${text}*`) {
    const i = chars.indexOf(c), b = bars[i % 10], g = gaps[Math.floor(i / 10)];
    for (let k = 0; k < 5; k++) {
      const w = b[k] === '1' ? 3 : 1;
      out += `<rect x="${x}" width="${w}" height="40"/>`;
      x += w + (k < 4 && g[k] === '1' ? 3 : 1);
    }
  }
  return `<svg viewBox="0 0 ${x + 9} 40" preserveAspectRatio="none" role="img" aria-label="Código ${esc(text)}" shape-rendering="crispEdges">${out}</svg>`;
}

async function tickets(_, v) {
  if (!state.user) { sessionStorage.setItem('volver', '#/entradas'); location.hash = '#/entrar'; return; }
  const { orders } = await api('/orders');
  if (v !== visit) return;
  show(`<div class="wrap pad stack" style="gap:28px"><div class="row between"><h1>Mis entradas</h1>${orders.length ? '<button class="btn noprint" id="print">Imprimir</button>' : ''}</div><div class="tickets">${orders.map(o => `<article class="ticket ${o.status === 'refunded' || o.past ? 'off' : ''}"><div class="poster">${picture({ id: o.movieId, poster: o.poster })}</div>
    <div class="info"><h2>${esc(o.title)}</h2><p>${dayName(o.startsAt)}, <b>${hour(o.startsAt)}</b></p><p>Sala ${o.room} · ${esc(o.format)} · ${esc(o.language)} · Asientos <b>${o.seats.map(esc).join(', ')}</b></p>${o.snacks.length ? `<p>${o.snacks.map(x => `${x.qty} × ${esc(x.name)}`).join(', ')}</p>` : ''}
    <p class="sub small">${money(o.total)} con ${esc(o.card)} (pago de prueba)</p></div>
    <div class="stub">${o.status === 'refunded' ? '<b>Cancelada y reembolsada</b>' : `${barcode(o.code)}<b>${esc(o.code)}</b>${o.past ? '<span class="sub small">Función pasada</span>' : ''}${o.refundable ? `<button class="btn noprint" data-refund="${esc(o.code)}">Cancelar compra</button>` : ''}`}</div></article>`).join('')
    || '<div class="empty"><p>Todavía no has comprado entradas.</p><a class="btn main" href="#/">Ver la cartelera</a></div>'}</div></div>`, 'Mis entradas');
  if ($('print')) $('print').onclick = () => print();
}

/* ---------- Navegación ---------- */
const ROUTES = { '': home, titulo: film, funcion: booking, entrar: account, entradas: tickets };

async function route() {
  if (location.hash && !location.hash.startsWith('#/')) return;   // enlace «saltar al contenido»
  const v = ++visit;
  clearInterval(timer);
  const [name, arg] = location.hash.slice(2).split('/');
  drawNav();
  try {
    let id = '';
    try { id = decodeURIComponent(arg || ''); } catch { /* dirección mal escrita */ }
    await (ROUTES[name] || home)(id, v);
  } catch (e) {
    if (v !== visit) return;
    show(`<div class="wrap pad"><div class="empty"><h1>No se pudo abrir</h1><p>${esc(e.message)}</p><div class="row"><button class="btn main" id="again">Reintentar</button><a class="btn" href="#/">Ir a la cartelera</a></div></div></div>`);
    $('again').onclick = route;
  }
  if (v === visit) { scrollTo(0, 0); $('main').focus({ preventScroll: true }); }
}

// Si una imagen no carga, se muestra la ilustración propia.
const useArt = img => { img.outerHTML = Art.draw({ id: img.dataset.art }); };
document.addEventListener('error', e => { if (e.target.dataset?.art) useArt(e.target); }, true);
// YouTube no da error si falta una imagen: envía una gris de 120 píxeles.
document.addEventListener('load', e => { if (e.target.dataset?.art && e.target.naturalWidth <= 120) useArt(e.target); }, true);

document.addEventListener('input', e => {
  if (e.target.id === 'search') { state.query = e.target.value; drawGrid(); }
  if (e.target.id === 'genre') { state.genre = e.target.value; drawGrid(); }
});

document.addEventListener('click', async e => {
  const b = e.target.closest('button');
  if (!b) return;
  try {
    if (b.dataset.tab) { state.tab = b.dataset.tab; drawGrid(); }
    if (b.id === 'logout') {
      await api('/logout', 'POST');
      state.user = null;
      sessionStorage.clear();
      if (location.hash === '#/' || !location.hash) route(); else location.hash = '#/';
    }
    if (b.dataset.fav) {
      if (!state.user) { sessionStorage.setItem('volver', location.hash || '#/'); location.hash = '#/entrar'; return; }
      const m = state.movies.find(x => x.id === b.dataset.fav);
      m.favorite = (await api('/favorites/' + encodeURIComponent(m.id), m.favorite ? 'DELETE' : 'PUT')).favorite;
      b.setAttribute('aria-pressed', m.favorite);
      if (state.tab === 'fav') drawGrid();
    }
    if (b.dataset.refund) {
      if (!confirm('¿Cancelar esta compra? Los asientos quedarán libres y el pago de prueba se devolverá.')) return;
      b.disabled = true;
      await api(`/orders/${b.dataset.refund}/refund`, 'POST');
      toast('Compra cancelada y reembolsada.');
      route();
    }
  } catch (x) {
    b.disabled = false;
    toast(x.message);
  }
});

addEventListener('hashchange', route);
(async () => {
  try { state.user = (await api('/me')).user; } catch { /* route() mostrará el problema */ }
  route();
})();
