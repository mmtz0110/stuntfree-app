const panel = document.querySelector("#chat-panel");
if (!panel) {
  // The shared script can load on pages that do not render the chat dialog.
} else {
const input = panel.querySelector("input");
const log = panel.querySelector("[role=log]");
const finePointer = matchMedia("(pointer: fine)");
// Some mobile browsers shrink only the visual viewport when the keyboard opens.
function fitChat() {
  const viewport = window.visualViewport;
  if (!panel.open || !viewport || viewport.scale !== 1) return;
  panel.style.setProperty("--visible-height", viewport.height + "px");
  panel.style.setProperty("--visible-top", viewport.offsetTop + "px");
}
window.visualViewport?.addEventListener("resize", fitChat);
window.visualViewport?.addEventListener("scroll", fitChat);

document.querySelectorAll("[data-chat-open]").forEach(button => {
  button.hidden = false;
  button.addEventListener("click", () => {
    panel.showModal();
    fitChat();
    log.scrollTop = log.scrollHeight;
    if (finePointer.matches) input?.focus({preventScroll: true});
  });
});

function appendMessage(text, sender) {
  const bubble = document.createElement("p");
  bubble.className = sender;
  bubble.textContent = text;
  log.append(bubble);
  log.scrollTop = log.scrollHeight;
}

function sampleAnswer(question) {
  let answer = "Saya masih dalam mode demo. Coba tanyakan menu, jadwal Posyandu, atau cara mencatat pengukuran.";
  if (/hari ini/i.test(question)) {
    answer = "Coba tinjau grafik, catat pengukuran terbaru, dan cek daftar menu harian di dashboard.";
  } else if (/jadwal|posyandu|pengingat|whatsapp/i.test(question)) {
    answer = "Jadwal contoh Posyandu hari Sabtu pukul 08.00. Setelah skrining, pilih Pengingat WhatsApp di kotak ringkasan untuk mencoba simulasi.";
  } else if (/menu|ikan|protein|makan|gizi/i.test(question)) {
    answer = "Contoh menu di dashboard dari pagi hingga siang mencakup telur rebus dan ikan kembung kukus. Centang menu untuk mencoba daftar harian.";
  } else if (/ukur|berat|tinggi|grafik/i.test(question)) {
    answer = "Buka Data anak, pilih Buka pengukuran, lalu pilih Tambah pengukuran untuk mencatat data contoh.";
  }
  return answer;
}
const chatForm = panel.querySelector("form");
const recentMessages = [];
async function reply(question) {
  if (!question || input.disabled) return;
  appendMessage(question, "visitor");
  input.value = "";
  if (chatForm.dataset.mode === "sample") {
    appendMessage(sampleAnswer(question), "bot");
    if (finePointer.matches) input.focus({preventScroll: true});
    return;
  }

  const controls = panel.querySelectorAll(".quick-questions button, form button, form input");
  controls.forEach(control => { control.disabled = true; });
  appendMessage("Menyiapkan jawaban…", "bot");
  const pending = log.lastElementChild;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 45000);
  try {
    const response = await fetch(chatForm.action, {
      method: "POST",
      headers: {"Content-Type": "application/json", "X-CSRFToken": chatForm.dataset.csrf},
      body: JSON.stringify({message: question, history: recentMessages, screening: chatForm.dataset.screening}),
      signal: controller.signal
    });
    if (response.redirected || !response.headers.get("content-type")?.includes("application/json")) {
      pending.textContent = "Muat ulang halaman dan masuk kembali untuk melanjutkan.";
      pending.className = "chat-error";
      return;
    }
    const data = await response.json();
    if (!response.ok || !data.answer) {
      pending.textContent = data.error || "Jawaban belum tersedia. Silakan coba lagi.";
      pending.className = "chat-error";
      return;
    }
    pending.textContent = data.answer;
    recentMessages.push("Pengguna: " + question, "Asisten: " + data.answer);
    if (recentMessages.length > 6) recentMessages.splice(0, 2);
  } catch {
    pending.className = "chat-error";
    pending.textContent = "Koneksi ke asisten terputus. Silakan coba lagi.";
  } finally {
    clearTimeout(timer);
    controls.forEach(control => { control.disabled = false; });
    if (pending.className === "chat-error") input.value = question;
    log.scrollTop = log.scrollHeight;
    if (panel.open && finePointer.matches) input.focus({preventScroll: true});
  }
}

chatForm?.addEventListener("submit", event => {
  event.preventDefault();
  reply(input.value.trim());
});
panel.querySelectorAll(".quick-questions button").forEach(button => {
  button.addEventListener("click", () => reply(button.textContent));
});
}
