const reduceFaqMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

document.querySelectorAll(".faq-layout details").forEach(item => {
  const answer = item.querySelector("p");
  if (!answer?.animate) return;

  let animation;
  item.querySelector("summary").addEventListener("click", event => {
    if (reduceFaqMotion.matches || event.defaultPrevented) return;
    event.preventDefault();

    // Keep native details open while collapsing so the answer remains visible.
    if (animation) {
      item.toggleAttribute("data-closing");
      animation.reverse();
      return;
    }

    const closing = item.open;
    item.open = true;
    item.toggleAttribute("data-closing", closing);
    const frames = [
      {height: "0px", opacity: 0},
      {height: answer.getBoundingClientRect().height + "px", opacity: 1}
    ];
    animation = answer.animate(closing ? frames.reverse() : frames, {
      duration: 270, easing: "ease-in-out"
    });
    animation.onfinish = () => {
      item.open = !item.hasAttribute("data-closing");
      item.removeAttribute("data-closing");
      animation = null;
    };
  });
});
