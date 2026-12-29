(() => {
  const targets = [...document.querySelectorAll(".motion-reveal")];
  if (!targets.length) return;

  const revealAll = () => targets.forEach(item => item.classList.add("is-visible"));
  if (matchMedia("(prefers-reduced-motion: reduce)").matches || !("IntersectionObserver" in window)) {
    revealAll();
    return;
  }

  document.documentElement.classList.add("motion-ready");
  const observer = new IntersectionObserver(entries => {
    entries.forEach(entry => {
      if (!entry.isIntersecting) return;
      entry.target.classList.add("is-visible");
      observer.unobserve(entry.target);
    });
  }, {threshold: 0.14, rootMargin: "0px 0px -24px 0px"});
  targets.forEach(item => observer.observe(item));
})();
