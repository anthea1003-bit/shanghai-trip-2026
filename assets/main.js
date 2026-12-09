// Shared loader resolves config artwork against the site, including nested pages.
const siteRoot = new URL('../', import.meta.url);
// Static artwork src preserves native lazy loading and works without JavaScript.
// Optional config paths accept local jpg/png/webp only; SVGs remain the fallback.
async function loadPostcards(configURL = new URL('./postcards.json', import.meta.url)) {
  const images = [...document.querySelectorAll('img[data-fallback]')];
  function useFallback(img) {
    if (img.getAttribute('src') === img.dataset.fallback) return;
    img.src = img.dataset.fallback;
    img.width = 1200;
    img.height = 700;
    const figure = img.closest('[data-postcard]');
    if (figure) figure.dataset.loaded = 'placeholder';
  }
  for (const img of images) {
    img.addEventListener('error', () => useFallback(img));
    img.addEventListener('load', () => {
      // Also handles a future replacement with a different intrinsic size.
      img.width = img.naturalWidth;
      img.height = img.naturalHeight;
      const figure = img.closest('[data-postcard]');
      if (figure) figure.dataset.loaded = img.getAttribute('src') === img.dataset.fallback ? 'placeholder' : 'artwork';
    });
    if (img.complete && !img.naturalWidth) useFallback(img);
  }
  try {
    const response = await fetch(configURL);
    if (!response.ok) return;
    const config = await response.json();
    for (const figure of document.querySelectorAll('[data-postcard]')) {
      const img = figure.querySelector('.postcard-image');
      const path = config[figure.dataset.postcard];
      if (path === null) useFallback(img);
      else if (typeof path === 'string' && /^assets\/postcards(?:-print)?\/[a-zA-Z0-9_-]+\.(jpg|png|webp)$/i.test(path) && new URL(path, siteRoot).href !== img.src) img.src = new URL(path, siteRoot).href;
    }
  } catch { /* Keep the static artwork if config is unavailable or invalid. */ }
}

// Corrected local fallback shares the same verified marker set as the 3D map.
const mapFallback = document.querySelector('#map-fallback');
if (mapFallback) mapFallback.src = new URL('./maps/overview.svg', import.meta.url).href;
const isItinerary = document.body.classList.contains('itinerary-page');
loadPostcards(new URL(isItinerary ? './postcards-itinerary.json' : './postcards.json', import.meta.url));
// Pack mixed portrait/landscape prints in DOM order; intrinsic dimensions reserve space.
for (const wall of document.querySelectorAll('.photo-wall')) {
  const arrange = () => {
    for (const print of wall.children) {
      print.style.gridRowEnd = `span ${Math.ceil(print.getBoundingClientRect().height + 16)}`;
    }
    wall.classList.add('is-packed');
  };
  if ('ResizeObserver' in window) {
    const observer = new ResizeObserver(arrange);
    for (const print of wall.children) observer.observe(print);
    arrange();
  }
}

const lightbox = document.querySelector('#photo-lightbox');
const imageHost = lightbox.querySelector('.lightbox-image');
const closeButton = lightbox.querySelector('.lightbox-close');
let opener = null;
for (const print of document.querySelectorAll('.photo-print, .day-map-open')) {
  print.addEventListener('click', () => {
    opener = print;
    const isMap = print.classList.contains('day-map-open');
    const content = isMap ? document.createElement('figure') : print.querySelector('img').cloneNode();
    lightbox.classList.toggle('is-map', isMap);
    lightbox.setAttribute('aria-label', isMap ? print.getAttribute('aria-label') : '旅途照片放大檢視');
    closeButton.setAttribute('aria-label', isMap ? '關閉地圖' : '關閉照片');
    if (isMap) {
      const original = print.closest('.day-map');
      content.className = 'day-map';
      content.dataset.dayMap = original.dataset.dayMap;
      // Clone static content only: never clone a live canvas, controls or duplicate observers.
      for (const selector of ['figcaption', '.day-map-canvas', '.day-map-stops', '.day-map-legend', '.day-map-note', '.day-map-credit']) {
        const node = original.querySelector(selector)?.cloneNode(true);
        if (node) content.append(node);
      }
      const mapImage=content.querySelector('img');
      const mapCanvas=content.querySelector('.day-map-canvas');
      mapCanvas.style.width=`${mapImage.width}px`;
      mapCanvas.style.aspectRatio=`${mapImage.width} / ${mapImage.height}`;
      for (const node of content.querySelectorAll('[id]')) {
        const oldId = node.id;
        node.id = `${oldId}-zoom`;
        for (const route of content.querySelectorAll('[marker-end]')) {
          if (route.getAttribute('marker-end') === `url(#${oldId})`) route.setAttribute('marker-end', `url(#${node.id})`);
        }
      }
      mapCanvas.setAttribute('tabindex', '0');
      mapImage.loading = 'eager';
    } else content.loading = 'eager';
    imageHost.replaceChildren(content);
    lightbox.showModal();
    document.body.classList.add('lightbox-open');
    closeButton.focus();
  });
}
closeButton.addEventListener('click', () => lightbox.close());
lightbox.addEventListener('click', event => {
  if (event.target === lightbox) lightbox.close();
});
lightbox.addEventListener('close', () => {
  document.body.classList.remove('lightbox-open');
  lightbox.classList.remove('is-map');
  imageHost.replaceChildren();
  opener?.focus({preventScroll:true});
});
// Trap focus across close, scrollable map and attribution; Escape remains native.
lightbox.addEventListener('keydown', event => {
  if (event.key === 'Tab') {
    const controls = [...lightbox.querySelectorAll('button, a[href], [tabindex="0"]')];
    const first = controls[0], last = controls.at(-1);
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault(); last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault(); first.focus();
    }
  }
});

// Bind photos and static-map dialogs before any map module or network await.
async function initializeMaps() {
  try {
    const response = await fetch(new URL('./map-places.json', import.meta.url));
    if (response.ok) {
      const data = await response.json();
      // New daily-route locations must never enter the published memoir map/list.
      const places = isItinerary ? data.places : data.places.filter(place => !place.itineraryOnly);
      const list = document.querySelector('#map-place-list');
      for (const day of [1,2,3]) {
        const p = document.createElement('p');
        p.className = `day-${day}`;
        p.textContent = places.filter(place => place.days.includes(day)).map(place => place.name).join('・');
        list.append(p);
      }
      if (isItinerary) {
        const {initializeDayMaps} = await import('./day-map.js');
        await initializeDayMaps(places);
      } else {
        const {createMap} = await import('./map.js');
        createMap(places);
      }
    }
  } catch {
    // The complete static map and native day links remain available without WebGL/JS.
    window.__mapDebug = {mode:'static',frames:0,running:false};
  }
}
void initializeMaps();
