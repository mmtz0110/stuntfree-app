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

document.querySelectorAll("[data-password-toggle]").forEach((button) => {
  const password = document.getElementById(button.getAttribute("aria-controls"));
  button.hidden = false;
  button.addEventListener("click", () => {
    const show = password.type === "password";
    password.type = show ? "text" : "password";
    button.textContent = show ? "Sembunyikan" : "Tampilkan";
    button.setAttribute("aria-pressed", String(show));
  });
});

document.querySelectorAll("[data-password-confirmation]").forEach((field) => {
  const confirmation = field.querySelector("input");
  const password = field.closest("form").elements.password;
  const validate = () => {
    const matches = confirmation.value === password.value;
    confirmation.setCustomValidity(matches ? "" : "Kata sandi tidak cocok.");
    const mismatch = !matches && confirmation.value.length > 0;
    field.querySelector("small").hidden = !mismatch;
    confirmation.setAttribute("aria-invalid", String(mismatch));
  };
  field.hidden = false;
  confirmation.required = true;
  confirmation.addEventListener("input", validate);
  password.addEventListener("input", validate);
});
