async function generateRecommendation(card) {
  if (card.dataset.loading === "true") return;
  const status = card.querySelector("[data-recommendation-status]");
  const detailsRoot = card.querySelector("[data-recommendation-details]");
  card.dataset.loading = "true";
  card.setAttribute("aria-busy", "true");
  status.textContent = "Gemma sedang membaca hasil pengukuran dan menyiapkan saran…";
  detailsRoot.replaceChildren();

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 45000);
  let canRetry = true;
  try {
    const response = await fetch(card.dataset.url, {
      method: "POST",
      headers: { "Accept": "application/json", "X-CSRFToken": card.dataset.csrf },
      credentials: "same-origin",
      cache: "no-store",
      signal: controller.signal
    });
    if (response.redirected) {
      canRetry = false;
      throw new Error("Sesi login berakhir. Muat ulang halaman.");
    }
    const data = await response.json();
    if (!response.ok) {
      canRetry = Boolean(data.retryable) || response.status >= 500;
      throw new Error(data.error || "Rekomendasi belum tersedia.");
    }
    status.textContent = data.teks || "Rekomendasi berhasil dibuat.";
    card.classList.remove("recommendation-pending");
  } catch (error) {
    status.textContent = error.name === "AbortError"
      ? "Waktu tunggu rekomendasi habis. Pengukuran tetap tersimpan."
      : error instanceof TypeError || error instanceof SyntaxError
        ? "Koneksi terganggu. Pengukuran tetap tersimpan."
        : error.message;
    if (canRetry) {
      const retry = document.createElement("button");
      retry.type = "button";
      retry.textContent = "Coba lagi";
      retry.addEventListener("click", () => generateRecommendation(card));
      detailsRoot.append(retry);
    }
  } finally {
    clearTimeout(timer);
    card.dataset.loading = "false";
    card.setAttribute("aria-busy", "false");
  }
}

document.querySelectorAll("[data-recommendation-generation]").forEach((card) => {
  if (card.dataset.auto === "true") generateRecommendation(card);
});
