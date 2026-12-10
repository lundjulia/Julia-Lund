// Frame-stepper runtime. The stepper calls window.__setFrame(k) before every screenshot.
// Every CSS / Web Animation is paused and seeked to k/fps; a component that needs a JS-driven value defines window.onFrame(k, t).
// Components never own timers, requestAnimationFrame or event listeners (S1 lesson: such values render as frame 0 forever).
window.__setFrame = (k) => {
  const t_ms = k / window.EV.fps * 1000;
  for (const an of document.getAnimations()) { an.pause(); an.currentTime = t_ms; }
  if (window.onFrame) window.onFrame(k, t_ms / 1000);
};
