(() => {
  const dialog = document.querySelector("#reminder");
  const form = dialog.querySelector("form");
  const phone = form.querySelector("#wa-phone");
  const kind = form.querySelector("#wa-kind");
  const message = form.querySelector("#reminder-text");
  const error = form.querySelector("#wa-error");
  const opener = document.querySelector('[data-dialog-open="reminder"]');
  const status = document.querySelector("#wa-status");
  const remove = document.querySelector("#wa-remove");
  const send = document.querySelector("#wa-send");
  const storageKey = document.querySelector(".wa-actions").dataset.reminderStorageKey;
  let saved = null;
  try {
    saved = JSON.parse(localStorage.getItem(storageKey) || "null");
  } catch {
    saved = null;
  }

  function renderSaved() {
    if (!saved || !saved.number || !saved.kind) return;
    status.textContent = "Nomor dan jenis pengingat tersimpan di browser ini. Pengiriman tetap perlu dikonfirmasi di WhatsApp.";
    opener.textContent = "Ubah pengingat";
    send.hidden = false;
    remove.hidden = false;
  }

  function openWhatsApp() {
    if (!saved) return;
    const normalized = saved.number.replace(/[\s()-]/g, "").replace(/^0/, "62").replace(/^\+/, "");
    const childName = message.dataset.child;
    const text = saved.kind === "food"
      ? `Stuntfree - Reminder\nHalo, Ayah/Bunda! Yuk, cek menu hari ini untuk ${childName} di Stuntfree.`
      : `Stuntfree - Reminder\nHalo, Ayah/Bunda! Jangan lupa ukur dan catat tinggi serta berat badan ${childName} di Stuntfree.`;
    window.open(`https://wa.me/${normalized}?text=${encodeURIComponent(text)}`, "_blank", "noopener,noreferrer");
  }

  function update() {
    message.textContent = "Halo, Ayah/Bunda! " + (kind.value === "food"
      ? "Yuk, cek menu hari ini untuk " + message.dataset.child + " di StunFree."
      : "Jangan lupa ukur dan catat tinggi serta berat badan " + message.dataset.child + " di StunFree.");
    const normalized = phone.value.replace(/[\s()-]/g, "").replace(/^0/, "+62").replace(/^62/, "+62");
    phone.setCustomValidity(phone.value && !/^\+628[1-9]\d{7,10}$/.test(normalized) ? error.textContent : "");
    if (phone.validity.valid) {
      error.hidden = true;
      phone.removeAttribute("aria-invalid");
    }
  }

  phone.addEventListener("invalid", () => {
    error.hidden = false;
    phone.setAttribute("aria-invalid", "true");
  });
  kind.addEventListener("change", update);
  form.addEventListener("input", update);
  opener.addEventListener("click", () => {
    form.reset();
    if (saved) {
      phone.value = saved.number;
      kind.value = saved.kind;
    }
    update();
    error.hidden = true;
    phone.removeAttribute("aria-invalid");
    form.scrollTop = 0;
  });
  form.addEventListener("submit", event => {
    event.preventDefault();
    saved = {number: phone.value, kind: kind.value};
    try {
      localStorage.setItem(storageKey, JSON.stringify(saved));
    } catch {
      status.textContent = "Pengingat tersimpan sementara di halaman ini. Penyimpanan browser tidak tersedia.";
    }
    renderSaved();
    dialog.close();
  });
  send.addEventListener("click", openWhatsApp);
  remove.addEventListener("click", () => {
    saved = null;
    form.reset();
    localStorage.removeItem(storageKey);
    status.textContent = "Pengingat dihapus.";
    opener.textContent = "Atur pengingat";
    send.hidden = true;
    remove.hidden = true;
    opener.focus();
  });
  renderSaved();
})();
