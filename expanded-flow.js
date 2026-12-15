
/* In phone layouts, the outer page owns scrolling in both demo modes. */
(() => {
  const frame = document.getElementById('expanded-review-frame');
  if (!frame || !('ResizeObserver' in window)) return;
  const mobile = matchMedia('(max-width: 740px), (max-width: 1100px) and (pointer: coarse), (max-width: 1100px) and (max-height: 540px)');
  let observer, generation = 0;
  function sync() {
    const current = ++generation;
    observer?.disconnect();
    const doc = frame.contentDocument;
    const app = doc?.getElementById('app');
    if (!app) return;
    const flowing = mobile.matches && !frame.hidden;
    doc.documentElement.classList.toggle('expanded-single-scroll', flowing);
    frame.classList.toggle('expanded-single-scroll', flowing);
    if (!flowing) {
      frame.style.removeProperty('height');
      return;
    }
    const fit = () => requestAnimationFrame(() => {
      if (current !== generation) return;
      const height = Math.ceil(app.getBoundingClientRect().height);
      if (height > 0 && frame.style.height !== height + 'px') frame.style.height = height + 'px';
    });
    observer = new ResizeObserver(fit);
    observer.observe(app);
    fit();
  }
  frame.addEventListener('load', sync);
  mobile.addEventListener('change', sync);
  new MutationObserver(sync).observe(frame, {attributes:true, attributeFilter:['hidden']});
  sync();
})();
