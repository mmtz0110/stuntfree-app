document.addEventListener("click", (event) => {
  const openButton = event.target.closest("[data-dialog-open]");
  if (openButton) {
    const dialog = document.getElementById(openButton.dataset.dialogOpen);
    if (dialog instanceof HTMLDialogElement && !dialog.open) {
      dialog.showModal();
    }
  }

  const closeButton = event.target.closest("[data-dialog-close]");
  if (closeButton) {
    const dialog = closeButton.closest("dialog");
    if (dialog?.open) dialog.close();
  }

  if (event.target instanceof HTMLDialogElement && event.target.open) {
    event.target.close();
  }
});

document.querySelectorAll("dialog[data-open-on-load]").forEach((dialog) => {
  if (!dialog.open) dialog.showModal();
});