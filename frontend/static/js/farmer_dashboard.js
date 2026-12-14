/**
 * Farmer Dashboard controller: overview analytics, products CRUD, enquiries/orders,
 * shared transportation matching & groups, and nearby market map.
 */
document.addEventListener("DOMContentLoaded", () => {
  const ns = window.AgriFinAI;
  let myOpenRequests = [];
  let nearbyMap = null;
  let nearbyLayer = null;

  const activateTab = ns.initDashboardTabs((pane) => {
    if (pane === "overview" || pane === "insights") loadOverview();
    if (pane === "products") loadMyProducts();
    if (pane === "orders") loadOrdersAndEnquiries();
    if (pane === "transport") loadTransport();
    if (pane === "nearby") loadNearbyDemand();
    if (pane === "notifications") ns.loadNotificationsPane();
  });

  ns.initAccountPanels();

  document.getElementById("btnGoAddProduct").addEventListener("click", () => activateTab("add-product"));

  document.querySelectorAll("[data-jump-pane]").forEach((btn) => {
    btn.addEventListener("click", () => activateTab(btn.getAttribute("data-jump-pane")));
  });

  // Guided Add Product helpers: quick crop chips, voice input, and live harvest value preview
  document.querySelectorAll(".f-crop-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      document.getElementById("addCropName").value = chip.getAttribute("data-crop");
      document.getElementById("addCropCategory").value = chip.getAttribute("data-cat");
      document.getElementById("addCropUnit").value = chip.getAttribute("data-unit");
      document.querySelectorAll(".f-crop-chip").forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");
    });
  });

  ns.bindVoiceInput(document.getElementById("voiceCropBtn"), document.getElementById("addCropName"));
  ns.bindVoiceInput(document.getElementById("voiceLocBtn"), document.getElementById("addCropLocation"));
  ns.bindVoiceInput(document.getElementById("voiceDescBtn"), document.getElementById("addCropDesc"));

  function updateHarvestPreview() {
    const q = parseFloat(document.getElementById("addCropQty").value || "0");
    const p = parseFloat(document.getElementById("addCropPrice").value || "0");
    const total = q > 0 && p > 0 ? q * p : 0;
    document.getElementById("addCropTotalPreview").textContent = ns.formatCurrency(total);
  }
  document.getElementById("addCropQty").addEventListener("input", updateHarvestPreview);
  document.getElementById("addCropPrice").addEventListener("input", updateHarvestPreview);

  let lastSummarySpeech = "";
  const speakSummaryBtn = document.getElementById("fSpeakSummaryBtn");
  if (speakSummaryBtn) {
    speakSummaryBtn.addEventListener("click", () => {
      ns.speakText(lastSummarySpeech || document.getElementById("fTodaySummaryText").textContent);
    });
  }

  async function loadOverview() {
    try {
      const data = await ns.apiFetch("/api/analytics/farmer");
      const s = data.summary;
      document.getElementById("fStatActive").textContent = s.active_listings;
      document.getElementById("fStatSold").textContent = s.total_products_sold;
      document.getElementById("fStatPending").textContent = s.pending_enquiries;
      const invEl = document.getElementById("fStatInventory");
      if (invEl) invEl.textContent = s.total_listed_inventory;

      const quickBadge = document.getElementById("fQuickPendingBadge");
      if (quickBadge) quickBadge.textContent = s.pending_enquiries;

      const ratingEl = document.getElementById("fStatRating");
      const ratingCntEl = document.getElementById("fStatRatingCount");
      if (ratingEl && ratingCntEl) {
        ratingEl.textContent = s.avg_rating != null ? `${Number(s.avg_rating).toFixed(1)} ★` : "New";
        ratingCntEl.textContent = s.review_count ? `${s.review_count} buyer rating${s.review_count === 1 ? "" : "s"}` : "No ratings yet";
      }

      const todayTxt = s.pending_enquiries > 0
        ? `You have ${s.pending_enquiries} buyer request(s) waiting for your reply, ${s.active_listings} active crop listing(s), and ${s.total_listed_inventory} units in stock.`
        : `All caught up! You have ${s.active_listings} active listing(s) and ${s.total_listed_inventory} units ready to sell.`;
      document.getElementById("fTodaySummaryText").textContent = todayTxt;
      lastSummarySpeech = `${todayTxt} ${s.avg_rating != null ? `Your seller rating is ${Number(s.avg_rating).toFixed(1)} out of 5.` : ""}`;

      ns.renderChart("fSalesChart", {
        type: "line",
        data: {
          labels: data.charts.sales_trends.map((r) => r.month),
          datasets: [{ label: "Sales (₹)", data: data.charts.sales_trends.map((r) => r.amount), borderColor: "#174D35", tension: 0.25 }],
        },
      });

      ns.renderChart("fCropDistChart", {
        type: "doughnut",
        data: {
          labels: data.charts.crop_distribution.map((r) => r.crop),
          datasets: [{ data: data.charts.crop_distribution.map((r) => r.quantity || r.listings), backgroundColor: ns.CHART_COLORS }],
        },
      });

      ns.renderChart("fListingActChart", {
        type: "bar",
        data: {
          labels: data.charts.listing_activity.map((r) => r.month),
          datasets: [{ label: "Listings Created", data: data.charts.listing_activity.map((r) => r.count), backgroundColor: "#4E9B62" }],
        },
      });

      const recBox = document.getElementById("fRecommendations");
      recBox.innerHTML = data.recommendations.length
        ? data.recommendations.map((r) => `<div class="border rounded-3 p-2"><div class="fw-semibold">${ns.escapeHtml(r.title)}</div><div class="text-muted">${ns.escapeHtml(r.detail)}</div></div>`).join("")
        : `<div class="text-muted">No recommendations at the moment.</div>`;

      const actBox = document.getElementById("fRecentActivity");
      actBox.innerHTML = data.recent_activity.length
        ? data.recent_activity.map((e) => `<div class="border rounded-3 p-2 d-flex justify-content-between"><span><strong>${ns.escapeHtml(e.buyer_name)}</strong> requested ${e.requested_quantity} ${ns.escapeHtml(e.product_unit)} of ${ns.escapeHtml(e.product_name)}</span>${ns.statusBadge(e.status)}</div>`).join("")
        : `<div class="text-muted">No recent enquiries yet.</div>`;

      document.getElementById("fInsightsBody").innerHTML = data.market_insights.map((m) => `
        <tr>
          <td data-label="Crop" class="fw-semibold">${ns.escapeHtml(m.crop_name)}</td>
          <td data-label="Your Price">${m.my_price != null ? ns.formatCurrency(m.my_price) : "—"}</td>
          <td data-label="AgriFinAI Avg">${m.market_listed_avg != null ? ns.formatCurrency(m.market_listed_avg) : "—"}</td>
          <td data-label="Min–Max">${m.market_listed_min != null ? `${ns.formatCurrency(m.market_listed_min)} – ${ns.formatCurrency(m.market_listed_max)}` : "—"}</td>
          <td data-label="ML Estimate" class="fw-semibold text-success">${m.recommended_estimate != null ? ns.formatCurrency(m.recommended_estimate) : "—"}</td>
        </tr>`).join("") || `<tr><td colspan="5" class="text-muted">Add products to see crop-specific insights.</td></tr>`;

      const revBox = document.getElementById("fRecentReviews");
      if (revBox) {
        const revs = data.recent_reviews || [];
        revBox.innerHTML = revs.length
          ? revs.map((r) => `
            <div class="border rounded-3 p-2">
              <div class="d-flex justify-content-between align-items-center gap-2">
                <strong>${ns.escapeHtml(r.reviewer_business || r.reviewer_name)}</strong>
                <span>${ns.renderStars(r.rating)}</span>
              </div>
              <div class="text-muted">${r.product_name ? `Crop: ${ns.escapeHtml(r.product_name)} &middot; ` : ""}${ns.formatDate(r.created_at)}</div>
              ${r.comment ? `<div class="mt-1">${ns.escapeHtml(r.comment)}</div>` : ""}
            </div>`).join("")
          : `<div class="text-muted">No buyer ratings yet. Complete an order to start collecting reviews!</div>`;
      }
    } catch (err) {
      ns.showToast(err.message, "danger");
    }
  }

  async function loadMyProducts() {
    const box = document.getElementById("fProductsList");
    try {
      const data = await ns.apiFetch("/api/products?per_page=50");
      if (!data.items.length) {
        box.innerHTML = `<div class="col-12 text-muted">You have not added any products yet.</div>`;
        return;
      }
      box.innerHTML = data.items.map((p) => `
        <div class="col-md-6">
          <div class="border rounded-3 p-3 h-100 d-flex flex-column gap-2">
            <div class="d-flex gap-3">
              <img src="${ns.productImageUrl(p)}" style="width:88px;height:88px;object-fit:cover;border-radius:10px;flex-shrink:0;" alt="">
              <div class="flex-grow-1">
                <div class="d-flex justify-content-between align-items-start gap-1">
                  <div class="fw-bold">${ns.escapeHtml(p.name)}</div>
                  ${ns.statusBadge(p.status)}
                </div>
                <div class="small text-muted">${ns.escapeHtml(p.variety || p.category)} &middot; Grade ${ns.escapeHtml(p.quality_grade)}</div>
                <div class="fw-bold text-success mt-1">${ns.formatCurrency(p.price_per_unit)} / ${ns.escapeHtml(p.unit)} &middot; <span>${p.quantity} ${ns.escapeHtml(p.unit)}</span></div>
              </div>
            </div>
            <div class="d-flex flex-wrap align-items-center gap-2 pt-2 border-top">
              <span class="small text-muted me-1">Quick Stock:</span>
              <button class="btn btn-outline-secondary btn-sm qty-step-btn" data-id="${p.id}" data-qty="${p.quantity}" data-delta="-10" title="Reduce stock by 10">−10</button>
              <button class="btn btn-outline-secondary btn-sm qty-step-btn" data-id="${p.id}" data-qty="${p.quantity}" data-delta="10" title="Add 10 to stock">+10</button>
              <button class="btn btn-outline-success btn-sm edit-prod-btn ms-auto" data-prod='${ns.escapeHtml(JSON.stringify(p))}'>Edit</button>
              <button class="btn btn-outline-danger btn-sm del-prod-btn" data-id="${p.id}">Delete</button>
            </div>
          </div>
        </div>`).join("");

      box.querySelectorAll(".qty-step-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const cur = Number(btn.getAttribute("data-qty"));
          const delta = Number(btn.getAttribute("data-delta"));
          const next = Math.max(0, Math.round((cur + delta) * 100) / 100);
          try {
            await ns.apiFetch(`/api/products/${btn.getAttribute("data-id")}`, {
              method: "PUT",
              body: { quantity: next },
            });
            ns.showToast(`Stock updated to ${next}`);
            loadMyProducts();
          } catch (err) {
            ns.showToast(err.message, "danger");
          }
        });
      });

      box.querySelectorAll(".edit-prod-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          const p = JSON.parse(btn.getAttribute("data-prod"));
          document.getElementById("editProdId").value = p.id;
          document.getElementById("editProdName").value = p.name;
          document.getElementById("editProdQty").value = p.quantity;
          document.getElementById("editProdPrice").value = p.price_per_unit;
          document.getElementById("editProdGrade").value = p.quality_grade;
          document.getElementById("editProdStatus").value = p.status;
          new bootstrap.Modal(document.getElementById("editProdModal")).show();
        });
      });

      box.querySelectorAll(".del-prod-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
          if (!confirm("Remove this listing?")) return;
          try {
            await ns.apiFetch(`/api/products/${btn.getAttribute("data-id")}`, { method: "DELETE" });
            ns.showToast("Product removed");
            loadMyProducts();
          } catch (err) {
            ns.showToast(err.message, "danger");
          }
        });
      });
    } catch (err) {
      ns.showToast(err.message, "danger");
    }
  }

  document.getElementById("addProductForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await ns.apiFetch("/api/products", { method: "POST", body: new FormData(e.target) });
      e.target.reset();
      ns.showToast("Product published to marketplace!");
      activateTab("products");
    } catch (err) {
      ns.showToast(err.message, "danger");
    }
  });

  document.getElementById("editProdForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const id = document.getElementById("editProdId").value;
    try {
      await ns.apiFetch(`/api/products/${id}`, { method: "PUT", body: new FormData(e.target) });
      bootstrap.Modal.getInstance(document.getElementById("editProdModal")).hide();
      ns.showToast("Product updated");
      loadMyProducts();
    } catch (err) {
      ns.showToast(err.message, "danger");
    }
  });

  async function loadOrdersAndEnquiries() {
    try {
      const [enqRes, ordRes] = await Promise.all([
        ns.apiFetch("/api/enquiries?per_page=30"),
        ns.apiFetch("/api/orders?per_page=30"),
      ]);
      const eBody = document.getElementById("fEnquiriesBody");
      eBody.innerHTML = enqRes.items.map((e) => `
        <tr>
          <td data-label="Buyer">
            <div class="fw-semibold">${ns.escapeHtml(e.buyer_name)}</div>
            <div class="small text-muted">${ns.escapeHtml(e.buyer_district)}</div>
            ${e.buyer_phone ? `<a href="tel:${ns.escapeHtml(e.buyer_phone)}" class="small text-success text-decoration-none"><i class="bi bi-telephone me-1"></i>${ns.escapeHtml(e.buyer_phone)}</a>` : ""}
          </td>
          <td data-label="Product">${ns.escapeHtml(e.product_name)}</td>
          <td data-label="Qty">${e.requested_quantity} ${ns.escapeHtml(e.product_unit)}</td>
          <td data-label="Preferred Date">${ns.formatDate(e.preferred_date)}</td>
          <td data-label="Message" class="small">${ns.escapeHtml(e.message || "—")}</td>
          <td data-label="Status">${ns.statusBadge(e.status)}</td>
          <td data-label="Action" class="af-td-actions">
            <div class="d-flex flex-wrap gap-1 justify-content-end">
              <button type="button" class="btn btn-outline-secondary btn-sm speak-enq-btn" data-speech="${ns.escapeHtml(`${e.buyer_name} from ${e.buyer_district} wants ${e.requested_quantity} ${e.product_unit} of ${e.product_name}. ${e.message || ''}`)}" title="Read aloud">
                <i class="bi bi-volume-up-fill"></i>
              </button>
              ${e.status === "pending" ? `
                <button class="btn btn-success btn-sm enq-act" data-id="${e.id}" data-status="accepted">Accept</button>
                <button class="btn btn-outline-danger btn-sm enq-act" data-id="${e.id}" data-status="rejected">Reject</button>
              ` : ""}
            </div>
          </td>
        </tr>`).join("") || `<tr><td colspan="7" class="text-muted text-center">No enquiries yet.</td></tr>`;

      eBody.querySelectorAll(".speak-enq-btn").forEach((btn) => {
        btn.addEventListener("click", () => ns.speakText(btn.getAttribute("data-speech")));
      });

      eBody.querySelectorAll(".enq-act").forEach((btn) => {
        btn.addEventListener("click", async () => {
          try {
            await ns.apiFetch(`/api/enquiries/${btn.getAttribute("data-id")}/status`, {
              method: "PUT",
              body: { status: btn.getAttribute("data-status") },
            });
            ns.showToast("Enquiry updated");
            loadOrdersAndEnquiries();
            ns.refreshNotificationBadge();
          } catch (err) {
            ns.showToast(err.message, "danger");
          }
        });
      });

      const oBody = document.getElementById("fOrdersBody");
      oBody.innerHTML = ordRes.items.map((o) => `
        <tr>
          <td data-label="Order #">#${o.id}</td>
          <td data-label="Buyer">
            <div>${ns.escapeHtml(o.buyer_name)}</div>
            ${o.buyer_phone ? `<a href="tel:${ns.escapeHtml(o.buyer_phone)}" class="small text-success text-decoration-none"><i class="bi bi-telephone me-1"></i>Call Buyer</a>` : ""}
          </td>
          <td data-label="Product">${ns.escapeHtml(o.product_name)}</td>
          <td data-label="Qty">${o.total_quantity} ${ns.escapeHtml(o.product_unit)}</td>
          <td data-label="Total" class="fw-bold">${ns.formatCurrency(o.total_amount)}</td>
          <td data-label="Status">${ns.statusBadge(o.status)}</td>
          <td data-label="Update Progress" class="af-td-actions">
            ${["accepted", "processing", "ready_for_pickup"].includes(o.status) ? `
              <div class="d-flex gap-1 flex-wrap justify-content-end">
                ${o.status === "accepted" ? `<button class="btn btn-outline-primary btn-sm ord-act" data-id="${o.id}" data-status="processing">Processing</button>` : ""}
                ${["accepted", "processing"].includes(o.status) ? `<button class="btn btn-outline-warning btn-sm ord-act" data-id="${o.id}" data-status="ready_for_pickup">Ready</button>` : ""}
                <button class="btn btn-success btn-sm ord-act" data-id="${o.id}" data-status="completed">Complete</button>
              </div>
            ` : (o.review ? `<span class="af-rating-pill">${ns.renderStars(o.review.rating)}</span>` : "—")}
          </td>
        </tr>`).join("") || `<tr><td colspan="7" class="text-muted text-center">No orders yet.</td></tr>`;

      oBody.querySelectorAll(".ord-act").forEach((btn) => {
        btn.addEventListener("click", async () => {
          try {
            await ns.apiFetch(`/api/orders/${btn.getAttribute("data-id")}/status`, {
              method: "PUT",
              body: { status: btn.getAttribute("data-status") },
            });
            ns.showToast("Order updated");
            loadOrdersAndEnquiries();
          } catch (err) {
            ns.showToast(err.message, "danger");
          }
        });
      });
    } catch (err) {
      ns.showToast(err.message, "danger");
    }
  }

  async function loadTransport() {
    try {
      const [reqRes, grpRes] = await Promise.all([
        ns.apiFetch("/api/transport/requests?scope=mine"),
        ns.apiFetch("/api/transport/groups"),
      ]);
      myOpenRequests = reqRes.items.filter((r) => r.status === "open");

      const reqBox = document.getElementById("fMyTransportReqs");
      reqBox.innerHTML = reqRes.items.map((r) => `
        <div class="border rounded-3 p-2 small">
          <div class="d-flex justify-content-between align-items-center">
            <strong>#${r.id} ${ns.escapeHtml(r.product_type)} (${r.quantity} ${ns.escapeHtml(r.unit)})</strong>
            ${ns.statusBadge(r.status)}
          </div>
          <div class="text-muted">${ns.escapeHtml(r.pickup_location)} &rarr; ${ns.escapeHtml(r.destination)} on ${r.pickup_date} &middot; Est. ${ns.formatCurrency(r.estimated_cost)}</div>
          ${r.status === "open" ? `
            <div class="d-flex gap-2 mt-2">
              <button class="btn btn-outline-success btn-sm find-match-btn" data-id="${r.id}">Find Matches</button>
              <button class="btn btn-af-primary btn-sm create-grp-btn" data-id="${r.id}">Create Group</button>
            </div>
          ` : ""}
        </div>`).join("") || `<div class="text-muted small">No transport requests created yet.</div>`;

      reqBox.querySelectorAll(".find-match-btn").forEach((btn) => {
        btn.addEventListener("click", () => loadMatches(btn.getAttribute("data-id")));
      });
      reqBox.querySelectorAll(".create-grp-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
          try {
            await ns.apiFetch("/api/transport/groups", {
              method: "POST",
              body: { transport_request_id: Number(btn.getAttribute("data-id")) },
            });
            ns.showToast("Shared transport group created!");
            loadTransport();
          } catch (err) {
            ns.showToast(err.message, "danger");
          }
        });
      });

      const grpBox = document.getElementById("fTransportGroups");
      const uid = window.AGRIFINAI_USER.id;
      grpBox.innerHTML = grpRes.items.map((g) => {
        const pct = Math.min(100, Math.round((g.total_load / g.vehicle_capacity) * 100));
        const myMember = g.members.find((m) => m.farmer_id === uid);
        return `
          <div class="col-md-6">
            <div class="border rounded-3 p-3 h-100">
              <div class="d-flex justify-content-between align-items-start mb-1">
                <h6 class="fw-bold mb-0">Group #${g.id}: ${ns.escapeHtml(g.destination)}</h6>
                ${ns.statusBadge(g.status)}
              </div>
              <div class="small text-muted mb-2">Pickup: ${g.pickup_date} &middot; Est. Total: ${ns.formatCurrency(g.estimated_total_cost)}</div>
              <div class="progress mb-2" style="height:8px;">
                <div class="progress-bar bg-success" style="width:${pct}%"></div>
              </div>
              <div class="small mb-2"><strong>Load:</strong> ${g.total_load} / ${g.vehicle_capacity} kg (${g.remaining_capacity} kg free)</div>
              <div class="small mb-2"><strong>Participants (${g.member_count}):</strong>
                <ul class="mb-1 ps-3">
                  ${g.members.map((m) => `<li>${ns.escapeHtml(m.farmer_name)}: ${m.allocated_load} kg &rarr; <strong>${ns.formatCurrency(m.estimated_contribution)}</strong> (${m.participation_status})</li>`).join("")}
                </ul>
              </div>
              <div class="d-flex gap-2 flex-wrap mt-2">
                ${!myMember && g.status === "open" && myOpenRequests.length ? `
                  <select class="form-select form-select-sm w-auto join-req-sel" data-gid="${g.id}">
                    ${myOpenRequests.map((r) => `<option value="${r.id}">Req #${r.id}: ${ns.escapeHtml(r.product_type)} (${r.quantity} kg)</option>`).join("")}
                  </select>
                  <button class="btn btn-af-primary btn-sm join-grp-btn" data-gid="${g.id}">Join Group</button>
                ` : ""}
                ${myMember && myMember.participation_status === "joined" && g.status === "open" ? `
                  <button class="btn btn-success btn-sm confirm-grp-btn" data-gid="${g.id}">Confirm</button>
                  <button class="btn btn-outline-danger btn-sm leave-grp-btn" data-gid="${g.id}">Leave</button>
                ` : ""}
              </div>
            </div>
          </div>`;
      }).join("") || `<div class="col-12 text-muted">No transport groups yet.</div>`;

      grpBox.querySelectorAll(".join-grp-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const gid = btn.getAttribute("data-gid");
          const sel = grpBox.querySelector(`.join-req-sel[data-gid="${gid}"]`);
          try {
            await ns.apiFetch(`/api/transport/groups/${gid}/join`, {
              method: "POST",
              body: { transport_request_id: Number(sel.value) },
            });
            ns.showToast("Joined group & recalculated cost shares!");
            loadTransport();
          } catch (err) {
            ns.showToast(err.message, "danger");
          }
        });
      });

      grpBox.querySelectorAll(".leave-grp-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
          try {
            await ns.apiFetch(`/api/transport/groups/${btn.getAttribute("data-gid")}/leave`, { method: "POST" });
            ns.showToast("Left transport group");
            loadTransport();
          } catch (err) {
            ns.showToast(err.message, "danger");
          }
        });
      });

      grpBox.querySelectorAll(".confirm-grp-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
          try {
            await ns.apiFetch(`/api/transport/groups/${btn.getAttribute("data-gid")}/confirm`, { method: "POST" });
            ns.showToast("Participation confirmed!");
            loadTransport();
          } catch (err) {
            ns.showToast(err.message, "danger");
          }
        });
      });
    } catch (err) {
      ns.showToast(err.message, "danger");
    }
  }

  async function loadMatches(reqId) {
    const box = document.getElementById("tMatchesBox");
    const content = document.getElementById("tMatchesContent");
    document.getElementById("tMatchReqId").textContent = reqId;
    box.classList.remove("d-none");
    try {
      const data = await ns.apiFetch(`/api/transport/matches?request_id=${reqId}`);
      const cards = [];
      data.groups.forEach((g) => {
        cards.push(`
          <div class="col-md-6">
            <div class="border border-success rounded-3 p-3">
              <div class="fw-bold text-success">${ns.escapeHtml(g.summary)}</div>
              <div class="small text-muted">Existing Group #${g.group_id} &middot; ${g.pickup_date} &middot; ${g.remaining_capacity} kg space left</div>
              <ul class="small mt-2 mb-2">${g.reasons.map((r) => `<li>${ns.escapeHtml(r)}</li>`).join("")}</ul>
              <button class="btn btn-af-primary btn-sm match-join-btn" data-gid="${g.group_id}" data-rid="${reqId}">Join This Group</button>
            </div>
          </div>`);
      });
      data.requests.forEach((r) => {
        cards.push(`
          <div class="col-md-6">
            <div class="border rounded-3 p-3">
              <div class="fw-bold">${ns.escapeHtml(r.summary)}</div>
              <div class="small text-muted">Farmer: ${ns.escapeHtml(r.farmer_name)} (${ns.escapeHtml(r.pickup_location)}) &middot; ${r.quantity} ${ns.escapeHtml(r.unit)}</div>
              <ul class="small mt-2 mb-0">${r.reasons.map((x) => `<li>${ns.escapeHtml(x)}</li>`).join("")}</ul>
            </div>
          </div>`);
      });
      content.innerHTML = cards.length ? cards.join("") : `<div class="col-12 text-muted small">No compatible trips found within current distance/date/capacity thresholds.</div>`;
      content.querySelectorAll(".match-join-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
          try {
            await ns.apiFetch(`/api/transport/groups/${btn.getAttribute("data-gid")}/join`, {
              method: "POST",
              body: { transport_request_id: Number(btn.getAttribute("data-rid")) },
            });
            ns.showToast("Joined matched group!");
            box.classList.add("d-none");
            loadTransport();
          } catch (err) {
            ns.showToast(err.message, "danger");
          }
        });
      });
    } catch (err) {
      ns.showToast(err.message, "danger");
    }
  }

  document.getElementById("transportReqForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const body = Object.fromEntries(fd.entries());
    try {
      await ns.apiFetch("/api/transport/requests", { method: "POST", body });
      ns.showToast("Transportation request saved!");
      e.target.reset();
      loadTransport();
    } catch (err) {
      ns.showToast(err.message, "danger");
    }
  });

  async function loadNearbyDemand() {
    try {
      const [mkt, nearby] = await Promise.all([
        ns.apiFetch("/api/analytics/market"),
        ns.apiFetch("/api/marketplace/nearby-farmers?radius_km=120"),
      ]);
      const list = document.getElementById("fDistrictDemandList");
      list.innerHTML = mkt.demand_analysis.district_interest.map((d) => `
        <div class="list-group-item d-flex justify-content-between">
          <span>${ns.escapeHtml(d.district)}</span>
          <span class="badge text-bg-success">${d.enquiry_count} enquiries</span>
        </div>`).join("") || `<div class="text-muted">No demand data yet.</div>`;

      if (!nearbyMap) {
        nearbyMap = ns.initKeralaMap("fNearbyMap", [10.1632, 76.6413], 7);
        nearbyLayer = L.layerGroup().addTo(nearbyMap);
      }
      setTimeout(() => {
        nearbyMap.invalidateSize();
        ns.renderMapMarkers(nearbyMap, nearbyLayer, nearby.farmers, (f) => `<strong>${ns.escapeHtml(f.farm_name)}</strong><br>${ns.escapeHtml(f.district)} (${f.distance_km} km)`);
      }, 150);
    } catch (err) {
      ns.showToast(err.message, "danger");
    }
  }
});
