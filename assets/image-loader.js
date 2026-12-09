// Static artwork src preserves native lazy loading and works without JavaScript.
// Optional config paths accept local jpg/png/webp only; SVGs remain the fallback.
export async function loadPostcards(configURL = 'assets/postcards.json') {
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
      else if (typeof path === 'string' && /^assets\/postcards\/[a-zA-Z0-9_-]+\.(jpg|png|webp)$/i.test(path) && path !== img.getAttribute('src')) img.src = path;
    }
  } catch { /* Keep the static artwork if config is unavailable or invalid. */ }
}
