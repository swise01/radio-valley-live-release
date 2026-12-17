'use strict';
const el = id => document.getElementById(id);
const duration = 16000;
let data, active, paused = false, entered = performance.now(), visit = newValVisit();
let tabsKey = '', viewKey = '';

function select(id) {
  active = id;
  entered = performance.now();
  visit = newValVisit();
  render();
}
function render() {
  const pages = data?.pages ?? [];
  if (!pages.some(page => page.id === active)) {
    active = pages[0]?.id;
    entered = performance.now();
    visit = newValVisit();
  }
  const page = pages.find(item => item.id === active);
  el('brand').textContent = data?.title ?? 'My Wallboard';
  el('sample').textContent = data ? (data.sample ? 'Fictional sample readings' : 'Local readings') : 'Offline';
  el('scene').textContent = page?.title ?? 'Wallboard';
  const nextTabs = JSON.stringify(pages.map(({id, title}) => [id, title]));
  if (tabsKey !== nextTabs) {
    tabsKey = nextTabs;
    el('tabs').replaceChildren(...pages.map(item => {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = item.title;
      button.dataset.page = item.id;
      button.addEventListener('click', () => select(item.id));
      return button;
    }));
  }
  for (const button of el('tabs').children) {
    if (button.dataset.page === active) button.setAttribute('aria-current', 'page');
    else button.removeAttribute('aria-current');
  }
  const elapsed = performance.now() - entered;
  const line = data?.val?.[active];
  const pin = visitCaption(visit, line, Boolean(data), elapsed, paused ? Infinity : duration - elapsed);
  const caption = pin?.text ?? '';
  if (el('line').textContent !== caption) el('line').textContent = caption;
  el('val').hidden = !caption;
  const key = JSON.stringify(page ?? null);
  if (viewKey !== key) {
    viewKey = key;
    el('cards').replaceChildren(...(page?.cards ?? []).map(card => {
      const tile = document.createElement('article');
      if (card.wide) tile.classList.add('wide');
      const title = document.createElement('h3');
      const value = document.createElement('p');
      title.textContent = card.title;
      value.className = 'reading';
      value.textContent = String(card.value) + (card.unit ? ' ' + card.unit : '');
      tile.append(title, value);
      return tile;
    }));
  }
  const status = !data ? 'Local server unavailable. Readings are hidden until it reconnects.'
    : !page?.cards.length ? 'No readings are configured for this page.' : '';
  if (el('status').textContent !== status) el('status').textContent = status;
}
function tick() {
  if (!paused && data?.pages.length && performance.now() - entered >= duration) {
    const i = data.pages.findIndex(page => page.id === active);
    select(data.pages[(i + 1) % data.pages.length].id);
  }
}
el('pause').addEventListener('click', () => {
  paused = !paused;
  el('pause').textContent = paused ? 'Resume rotation' : 'Pause rotation';
  el('pause').setAttribute('aria-pressed', String(paused));
  if (!paused) entered = performance.now();
  render();
});
async function refresh() {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 3000);
  try {
    const response = await fetch('/api/dashboard', {signal: controller.signal});
    if (!response.ok) throw new Error('Reading unavailable');
    data = await response.json();
  } catch {
    data = null;
  } finally {
    clearTimeout(timeout);
    render();
    setTimeout(refresh, 5000);
  }
}
refresh();
setInterval(tick, 500);
