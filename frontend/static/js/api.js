/**
 * Shared REST API client, CSRF handling, XSS escaping, and UI helpers.
 */
window.AgriFinAI = window.AgriFinAI || {};

(function (ns) {
  ns.getCsrfToken = function () {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") : "";
  };

  ns.escapeHtml = function (str) {
    if (str === null || str === undefined) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  };

  ns.formatCurrency = function (val) {
    if (val === null || val === undefined || isNaN(Number(val))) return "—";
    return "₹" + Number(val).toLocaleString("en-IN", { minimumFractionDigits: 0, maximumFractionDigits: 2 });
  };

  ns.formatDate = function (val) {
    if (!val) return "—";
    return String(val).slice(0, 10);
  };

  ns.showToast = function (message, type = "success") {
    const container = document.getElementById("afToastContainer");
    if (!container) return;
    const bg = type === "danger" ? "text-bg-danger" : type === "warning" ? "text-bg-warning" : "text-bg-success";
    const el = document.createElement("div");
    el.className = `toast align-items-center ${bg} border-0`;
    el.setAttribute("role", "alert");
    el.innerHTML = `
      <div class="d-flex">
        <div class="toast-body">${ns.escapeHtml(message)}</div>
        <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
      </div>`;
    container.appendChild(el);
    const toast = new bootstrap.Toast(el, { delay: 3500 });
    toast.show();
    el.addEventListener("hidden.bs.toast", () => el.remove());
  };

  ns.apiFetch = async function (url, options = {}) {
    const opts = { ...options };
    const headers = new Headers(opts.headers || {});
    const method = (opts.method || "GET").toUpperCase();

    if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
      const token = ns.getCsrfToken();
      if (token) headers.set("X-CSRFToken", token);
    }

    if (opts.body && !(opts.body instanceof FormData) && typeof opts.body === "object") {
      headers.set("Content-Type", "application/json");
      opts.body = JSON.stringify(opts.body);
    }
    opts.headers = headers;
    opts.credentials = "same-origin";

    const res = await fetch(url, opts);
    let data = {};
    const ct = res.headers.get("content-type") || "";
    if (ct.includes("application/json")) {
      data = await res.json();
    } else {
      const txt = await res.text();
      data = { message: txt };
    }
    if (!res.ok) {
      const err = new Error(data.error || `Request failed (${res.status})`);
      err.status = res.status;
      err.data = data;
      throw err;
    }
    return data;
  };

  const CROP_COLORS = {
    Tomato: ["#E85332", "#FFE2D9"],
    Onion: ["#C43B7C", "#FCE0EE"],
    Potato: ["#B7792B", "#F9ECDC"],
    Banana: ["#C48D00", "#FFF3C4"],
    Coconut: ["#1F6E43", "#DCF4E4"],
    Ginger: ["#BA6B1E", "#FDECD6"],
    Turmeric: ["#D47800", "#FFEBD0"],
    "Green Chilli": ["#227A3E", "#DAF3DF"],
    Rice: ["#7D6B2D", "#F4F0DC"],
    Tapioca: ["#7B4E32", "#F4E7DE"],
    Pineapple: ["#C48508", "#FFF0C2"],
    Cardamom: ["#1D6F52", "#D9F3EA"],
  };

  ns.cropTint = function (cropName) {
    const pair = CROP_COLORS[cropName] || ["#174D35", "#E5F2EA"];
    return { accent: pair[0], soft: pair[1] };
  };

  ns.cropPlaceholderSvg = function (cropName) {
    const [fg, bg] = CROP_COLORS[cropName] || ["#174D35", "#E5F2EA"];
    const label = ns.escapeHtml((cropName || "Produce").slice(0, 14));
    const svg = `<svg xmlns='http://www.w3.org/2000/svg' width='640' height='380' viewBox='0 0 640 380'>
      <rect width='640' height='380' fill='${bg}'/>
      <circle cx='530' cy='70' r='90' fill='${fg}' opacity='0.09'/>
      <circle cx='110' cy='310' r='110' fill='${fg}' opacity='0.09'/>
      <rect x='220' y='64' width='200' height='152' rx='76' fill='#FFFFFF' stroke='${fg}' stroke-width='6'/>
      <path d='M320 96c24 0 42 16 42 40 0 30-42 62-42 62s-42-32-42-62c0-24 18-40 42-40z' fill='${fg}'/>
      <circle cx='320' cy='135' r='13' fill='${bg}'/>
      <text x='320' y='268' text-anchor='middle' font-family='sans-serif' font-size='32' font-weight='800' fill='#16241C'>${label}</text>
      <text x='320' y='302' text-anchor='middle' font-family='sans-serif' font-size='15' font-weight='700' fill='${fg}'>KERALA DIRECT FARM HARVEST</text>
    </svg>`;
    return "data:image/svg+xml;charset=UTF-8," + encodeURIComponent(svg);
  };

  ns.productImageUrl = function (product) {
    if (product && product.images && product.images.length > 0) {
      return product.images[0].url;
    }
    return ns.cropPlaceholderSvg(product ? product.name : "Produce");
  };

  ns.statusBadge = function (status) {
    const safe = ns.escapeHtml(status || "");
    const label = safe.replace(/_/g, " ");
    return `<span class="badge af-badge-${safe} text-capitalize">${label}</span>`;
  };

  ns.renderStars = function (ratingVal) {
    const val = Number(ratingVal || 0);
    let html = "";
    for (let i = 1; i <= 5; i++) {
      if (val >= i - 0.25) {
        html += `<i class="bi bi-star-fill text-warning"></i>`;
      } else if (val >= i - 0.75) {
        html += `<i class="bi bi-star-half text-warning"></i>`;
      } else {
        html += `<i class="bi bi-star text-warning opacity-50"></i>`;
      }
    }
    return html;
  };

  ns.ratingBadge = function (ratingObj) {
    const count = ratingObj && ratingObj.review_count ? Number(ratingObj.review_count) : 0;
    const avg = ratingObj && ratingObj.avg_rating != null ? Number(ratingObj.avg_rating) : null;
    if (!count || avg === null) {
      return `<span class="af-rating-pill af-rating-new"><i class="bi bi-star me-1"></i>New Seller</span>`;
    }
    return `<span class="af-rating-pill" title="${avg} out of 5 from ${count} buyer rating(s)">
      <i class="bi bi-star-fill text-warning me-1"></i><strong>${avg.toFixed(1)}</strong>
      <span class="opacity-75 ms-1">(${count})</span>
    </span>`;
  };

  ns.speakText = function (text) {
    if (!text || !("speechSynthesis" in window)) {
      ns.showToast("Read-aloud is not supported in this browser.", "warning");
      return;
    }
    try {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(text);
      const lang = (document.documentElement.lang || "en").toLowerCase();
      utter.lang = lang === "ml" ? "ml-IN" : "en-IN";
      utter.rate = 0.92;
      window.speechSynthesis.speak(utter);
    } catch (_) {
      ns.showToast("Unable to play audio in this browser.", "warning");
    }
  };

  ns.bindVoiceInput = function (btnEl, inputEl) {
    if (!btnEl || !inputEl) return;
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) {
      btnEl.classList.add("d-none");
      return;
    }
    let activeRec = null;
    btnEl.addEventListener("click", () => {
      if (activeRec) {
        activeRec.stop();
        return;
      }
      const rec = new SpeechRec();
      activeRec = rec;
      rec.lang = (document.documentElement.lang || "en").toLowerCase() === "ml" ? "ml-IN" : "en-IN";
      rec.interimResults = false;
      rec.maxAlternatives = 1;
      btnEl.classList.add("btn-danger");
      btnEl.classList.remove("btn-outline-secondary");
      ns.showToast("Listening... please speak clearly.");

      rec.onresult = (event) => {
        const transcript = event.results && event.results[0] && event.results[0][0]
          ? event.results[0][0].transcript.trim()
          : "";
        if (transcript) {
          if (inputEl.tagName === "TEXTAREA" && inputEl.value.trim()) {
            inputEl.value = inputEl.value.trim() + " " + transcript;
          } else {
            inputEl.value = transcript;
          }
          inputEl.dispatchEvent(new Event("input", { bubbles: true }));
          ns.showToast("Voice added!");
        }
      };
      rec.onerror = () => {
        ns.showToast("Could not hear speech. Please try again or type.", "warning");
      };
      rec.onend = () => {
        activeRec = null;
        btnEl.classList.remove("btn-danger");
        btnEl.classList.add("btn-outline-secondary");
      };
      rec.start();
    });
  };

  ns.openSellerRatingModal = function ({ farmerId, farmerName, orderId = null, initialRating = 5, initialComment = "", onSuccess = null }) {
    let modalEl = document.getElementById("afSellerRatingModal");
    if (!modalEl) {
      const wrapper = document.createElement("div");
      wrapper.innerHTML = `
        <div class="modal fade" id="afSellerRatingModal" tabindex="-1" aria-hidden="true">
          <div class="modal-dialog modal-dialog-centered">
            <form class="modal-content" id="afSellerRatingForm">
              <div class="modal-header">
                <h5 class="modal-title fw-bold"><i class="bi bi-star-fill text-warning me-2"></i>Rate Seller</h5>
                <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Close"></button>
              </div>
              <div class="modal-body">
                <div class="mb-3">
                  <div class="small text-muted">Seller / Farm</div>
                  <div class="fs-5 fw-bold" id="afRatingSellerName">Farmer</div>
                  <div class="small text-success" id="afRatingOrderNote"></div>
                </div>
                <div class="mb-3">
                  <label class="form-label fw-semibold d-block">Tap a star rating (1 to 5) *</label>
                  <div class="d-flex gap-2 justify-content-start align-items-center" id="afRatingStarsRow">
                    ${[1, 2, 3, 4, 5].map((n) => `
                      <button type="button" class="btn btn-outline-warning af-star-pick" data-val="${n}" aria-label="${n} star">
                        <i class="bi bi-star-fill fs-4"></i>
                      </button>
                    `).join("")}
                    <span class="ms-2 fw-bold fs-5 text-success" id="afRatingScoreText">5 / 5</span>
                  </div>
                </div>
                <div class="mb-3">
                  <div class="small text-muted mb-1">Quick feedback (tap to add):</div>
                  <div class="d-flex flex-wrap gap-2" id="afRatingQuickChips">
                    <button type="button" class="btn btn-sm btn-outline-secondary af-chip-btn">Fresh produce</button>
                    <button type="button" class="btn btn-sm btn-outline-secondary af-chip-btn">Fair price</button>
                    <button type="button" class="btn btn-sm btn-outline-secondary af-chip-btn">On-time handover</button>
                    <button type="button" class="btn btn-sm btn-outline-secondary af-chip-btn">Polite &amp; helpful</button>
                  </div>
                </div>
                <div class="mb-2">
                  <label class="form-label fw-semibold">Comment (optional)</label>
                  <textarea class="form-control" id="afRatingComment" rows="3" placeholder="Share your experience with this farmer..."></textarea>
                </div>
              </div>
              <div class="modal-footer">
                <button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">Cancel</button>
                <button type="submit" class="btn btn-af-primary px-4">Submit Rating</button>
              </div>
            </form>
          </div>
        </div>`;
      document.body.appendChild(wrapper.firstElementChild);
      modalEl = document.getElementById("afSellerRatingModal");

      modalEl.querySelectorAll(".af-chip-btn").forEach((chip) => {
        chip.addEventListener("click", () => {
          const box = document.getElementById("afRatingComment");
          const phrase = chip.textContent.trim();
          if (!box.value.includes(phrase)) {
            box.value = box.value.trim() ? `${box.value.trim()}, ${phrase}` : phrase;
          }
        });
      });
    }

    let selectedRating = Number(initialRating) || 5;
    const syncStars = (val) => {
      selectedRating = val;
      document.getElementById("afRatingScoreText").textContent = `${val} / 5`;
      modalEl.querySelectorAll(".af-star-pick").forEach((b) => {
        const bv = Number(b.getAttribute("data-val"));
        const active = bv <= val;
        b.classList.toggle("btn-warning", active);
        b.classList.toggle("text-dark", active);
        b.classList.toggle("btn-outline-warning", !active);
      });
    };

    modalEl.querySelectorAll(".af-star-pick").forEach((b) => {
      b.onclick = () => syncStars(Number(b.getAttribute("data-val")));
    });

    document.getElementById("afRatingSellerName").textContent = farmerName || "Farmer";
    document.getElementById("afRatingOrderNote").textContent = orderId ? `Verified Order #${orderId}` : "Direct Seller Rating";
    document.getElementById("afRatingComment").value = initialComment || "";
    syncStars(selectedRating);

    const form = document.getElementById("afSellerRatingForm");
    form.onsubmit = async (e) => {
      e.preventDefault();
      const comment = document.getElementById("afRatingComment").value.trim();
      try {
        const endpoint = orderId ? `/api/orders/${orderId}/review` : `/api/farmers/${farmerId}/reviews`;
        const res = await ns.apiFetch(endpoint, {
          method: "POST",
          body: { rating: selectedRating, comment },
        });
        bootstrap.Modal.getInstance(modalEl).hide();
        ns.showToast(res.message || "Thank you for rating this seller!");
        if (onSuccess) onSuccess(res);
      } catch (err) {
        ns.showToast(err.message, "danger");
      }
    };

    new bootstrap.Modal(modalEl).show();
  };

  ns.refreshNotificationBadge = async function () {
    const badge = document.getElementById("navNotifCount");
    if (!badge) return;
    try {
      const data = await ns.apiFetch("/api/notifications?per_page=1");
      if (data.unread_count > 0) {
        badge.textContent = data.unread_count;
        badge.classList.remove("d-none");
      } else {
        badge.classList.add("d-none");
      }
    } catch (_) {
      // unauthenticated or network ignored
    }
  };

  document.addEventListener("DOMContentLoaded", () => {
    const logoutBtn = document.getElementById("navLogoutBtn");
    if (logoutBtn) {
      logoutBtn.addEventListener("click", async (e) => {
        e.preventDefault();
        try {
          await ns.apiFetch("/api/auth/logout", { method: "POST" });
          window.location.href = "/login";
        } catch (err) {
          ns.showToast(err.message, "danger");
        }
      });
    }
    ns.refreshNotificationBadge();
  });
})(window.AgriFinAI);
