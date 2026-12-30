// Ilustraciones propias para los títulos que no traen póster de TMDB.
const Art = (() => {
  let count = 0;
  const range = (n, f) => Array.from({ length: n }, (_, i) => f(i)).join('');
  const tree = (x, y, h, c) => `<path fill="${c}" d="M${x} ${y - h}l${h * .2} ${h * .4}h-${h * .09}l${h * .16} ${h * .32}h-${h * .11}l${h * .13} ${h * .28}h-${h * .58}l${h * .13}-${h * .28}h-${h * .11}l${h * .16}-${h * .32}h-${h * .09}z"/>`;
  const sun = (x, y, r, c) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${c}"/>`;

  // [color de arriba, color de abajo, dibujo]
  const SCENES = {
    espacio: ['#050507', '#3a148c', () =>
      range(46, i => sun((i * 73) % 200, (i * 127) % 296 + 2, .5 + (i % 4) * .35, i % 5 ? '#fff' : '#ffe332'))
      + '<path fill="none" stroke="#ffe332" stroke-width="7" stroke-linecap="round" d="M32 172a74 19 -18 0 1 136-44"/>'
      + sun(100, 150, 46, '#e0115f') + '<path fill="#a00842" d="M121 109a46 46 0 0 1-55 72 46 46 0 1 0 55-72z"/><path stroke="#ff7fb0" stroke-width="5" stroke-linecap="round" d="M72 134l34-11M68 150l22-7"/>'
      + '<path fill="none" stroke="#ffe332" stroke-width="7" stroke-linecap="round" d="M168 128a74 19 -18 0 1-136 44"/>' + sun(160, 222, 13, '#cfd6ff') + sun(156, 219, 3, '#9aa4e6') + sun(165, 226, 2, '#9aa4e6')],
    doomsday: ['#0f3d2e', '#7fc58b', () =>
      range(7, i => `<ellipse cx="100" cy="135" rx="${150 - i * 20}" ry="${118 - i * 16}" fill="none" stroke="#eaffd8" stroke-opacity="${.15 + i * .12}" stroke-width="${2 + i}" transform="rotate(${i * 13} 100 135)"/>`)
      + sun(100, 135, 17, '#f6ffe6') + '<path fill="#0a2a20" d="M0 232l22-20v-34h20v26l16-10v-46h22v52l22 14v-38h20v-22h18v60l20-16v-30h22v28l18 12v92H0z"/>'],
    jumanji: ['#f3a93b', '#e2572b', () =>
      sun(100, 120, 52, '#ffe7a3') + '<path fill="#8c2f1b" d="M0 210l45-70 30 38 40-62 50 72 35-30v142H0z"/>'
      + range(6, i => `<path fill="${i % 2 ? '#0f5a3a' : '#17794c'}" d="M${i * 40 - 10} 300q-28-70 10-${105 + (i % 3) * 14} q38 40 14 ${110 + (i % 3) * 8}z"/>`)],
    dune3: ['#f2b56b', '#c4622d', () =>
      sun(138, 72, 30, '#fff0cf') + sun(66, 48, 11, '#ffe1ad')
      + '<path fill="#a9491f" d="M0 178q60-50 112-14t88-20v156H0z"/><path fill="#7d3016" d="M0 214q70 24 118-12 40-28 82-10v108H0z"/><path fill="#4d1b10" d="M0 262q80-44 200-8v46H0z"/><path fill="#2a0d08" d="M97 204l5-20q3-6 6 0l5 22z"/>'],
    werwulf: ['#26323f', '#93a3a5', () =>
      sun(100, 98, 56, '#f1ead4') + '<path fill="#1a2128" d="M62 212l16-44 22-14 4-22 12 10 20 6-6 13-18 5 2 46z"/>'
      + '<path fill="#1a2128" d="M0 214q100-24 200 0v86H0z"/>' + range(7, i => tree(i * 34 - 2, 300, 96 + (i * 37) % 44, '#0d1216'))],
    angrybirds3: ['#4fb7e6', '#c9f0f2', () =>
      '<path fill="#6d4433" d="M34 232l44-108h44l44 108z"/><path fill="#ff6a2b" d="M78 124h44l-10 34-10-14-9 26-7-24z"/>'
      + sun(84, 92, 20, '#fff') + sun(108, 76, 25, '#fff') + sun(130, 98, 16, '#fff')
      + '<path fill="#3f9b43" d="M10 236q90-46 180 0l-10 16H20z"/><path fill="#1573a8" d="M0 246q25-10 50 0t50 0 50 0 50 0v54H0z"/>'],
    irrelevant: ['#1b3f8f', '#5f86d6', () =>
      range(4, i => sun(28 + i * 48, 40, 9, '#fffbe2')) + '<path fill="#fffbe2" opacity=".18" d="M28 40L0 200h90zM172 40l-62 160h90z"/>'
      + '<path fill="#2f8a45" d="M0 190h200v110H0z"/>' + range(5, i => `<path stroke="#e9ffe6" stroke-width="3" d="M${i * 50} 190l${(i - 2) * 34} 110"/>`)
      + '<g transform="rotate(-28 100 150)"><ellipse cx="100" cy="150" rx="50" ry="29" fill="#8d4320"/><path stroke="#fff" stroke-width="4" d="M80 150h40M88 143v14M100 143v14M112 143v14"/></g>'],
    sunrise: ['#6d1430', '#ff9d3c', () =>
      range(9, i => `<path fill="#ffd873" opacity=".45" d="M100 190L${i * 38 - 70} -10h18z"/>`) + sun(100, 190, 48, '#fff0b8')
      + '<path fill="#5d1a2b" d="M0 206l40-34 32 26 36-44 42 48 50-30v128H0z"/><path fill="#2e0c17" d="M0 248q100-34 200 0v52H0z"/>'],
    focker: ['#f7c6b4', '#f28a72', () =>
      '<path fill="#fff7e8" d="M44 142h112v96H44z"/><path fill="#1f5f73" d="M30 146l70-62 70 62z"/><path fill="#c4163a" d="M88 184h24v54H88z"/><path fill="#ffd25e" d="M58 162h20v22H58zM122 162h20v22h-20z"/><path fill="#5c8a3c" d="M0 236h200v64H0z"/>'
      + range(9, i => `<path fill="#fff" d="M${i * 23 + 2} 252l7-9 7 9v34h-14z"/>`)],
    bloodbone: ['#5a1e6b', '#ff8a4c', () =>
      sun(100, 150, 62, '#ffd36b') + '<path fill="#2c0f33" d="M0 232q100-22 200 0v68H0zM92 236q8-50-4-84-26-6-40-20 40 10 50 4 8-14 28-20-10 14-14 24 22 0 44-12-16 26-48 28-6 40 4 80z"/>'],
    beekeeper2: ['#ffcf3f', '#f08a1d', () =>
      range(24, i => { const x = (i % 4) * 58 + (Math.floor(i / 4) % 2) * 29 - 4, y = Math.floor(i / 4) * 50 + 24; return `<path fill="${i % 5 === 2 ? '#7c3a05' : i % 3 ? '#ffe08a' : '#dd7612'}" d="M${x} ${y - 30}l26 15v30l-26 15-26-15v-30z"/>`; })],
    lordsofwar: ['#d9cdb0', '#8f7d58', () =>
      sun(100, 130, 64, '#5d6f55') + '<path fill="none" stroke="#d9cdb0" stroke-width="3" d="M36 130h128M100 66v128M100 66q-52 64 0 128M100 66q52 64 0 128M48 96h104M48 164h104"/><path fill="#a01d2c" d="M22 214l66-22 58-58q12-8 14 2l-46 58 10 50-12 6-24-42-28 18-2 14-8-16z"/>'],
    strangerthings: ['#2a0a1c', '#d9303a', () =>
      range(6, i => `<path stroke="#ffb3a0" stroke-width="2" fill="none" d="M${i * 40 + 4} 0l${(i % 2 ? 12 : -10)} 34 ${(i % 2 ? -16 : 14)} 26 6 30"/>`)
      + range(7, i => tree(i * 33, 178, 70 + (i * 29) % 34, '#16050f')) + '<path fill="#16050f" d="M0 174h200v10H0z"/>'
      + `<g transform="matrix(1 0 0 -1 0 358)" opacity=".75">${range(7, i => tree(i * 33, 178, 70 + (i * 29) % 34, '#5c0f20'))}</g>`],
  };
  const PALETTES = [['#c4163a', '#ff9d5c'], ['#1f6f78', '#bfe3c6'], ['#5a2a82', '#f2a0b5'], ['#1f4f9c', '#a8d0f0'], ['#b5541c', '#ffd98a']];

  function draw(movie) {
    const id = 'art' + ++count;
    const seed = [...movie.id].reduce((a, c) => a + c.charCodeAt(0), 0);
    const scene = SCENES[movie.id.replace('local-', '')];
    const [top, bottom] = scene || PALETTES[seed % PALETTES.length];
    const inner = scene ? scene[2]() : sun(100, 128, 58, '#fff4dc') + '<path fill="#2a0a14" d="M84 98l48 30-48 30z"/>';
    return `<svg class="art" viewBox="0 0 200 300" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><defs><linearGradient id="${id}" x2="0" y2="1"><stop stop-color="${top}"/><stop offset="1" stop-color="${bottom}"/></linearGradient></defs><rect width="200" height="300" fill="url(#${id})"/>${inner}</svg>`;
  }
  return { draw };
})();
