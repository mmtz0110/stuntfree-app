if (document.body.hasAttribute("data-private-page")) {
  window.addEventListener("pageshow", event => {
    if (event.persisted) window.location.reload();
  });
}
