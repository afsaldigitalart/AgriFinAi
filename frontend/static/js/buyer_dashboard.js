/**
 * Buyer Dashboard controller: overview, saved products, quick marketplace,
 * price comparison, nearby farmers map, enquiries, and orders.
 */
document.addEventListener("DOMContentLoaded", () => {
  const ns = window.AgriFinAI;
  let nearbyMap = null;
  let nearbyLayer = null;
  let compareLoaded = false;

  ns.initDashboardTabs((pane) => {
    if (pane === "overview") loadOverview();
    if (pane === "marketplace") loadQuickMarketplace();
    if (pane === "saved") loadSaved();
    if (pane === "compare") loadCompare();
    if (pane === "nearby") loadNearby();
    if (pane === "enquiries") loadEnquiries();
    if (pane === "orders") loadOrders();
    if (pane === "notifications") ns.loadNotificationsPane();
  });

  ns.initAccountPanels();

  function productMiniCard(p) {
    const tint = ns.cropTint(p.name);
    return `
      <div class="col-12 col-sm-6 col-md-4">
        <div class="af-product-card h-100 d-flex flex-column">
          <div class="af-product-frame" style="background-color:${tint.soft};">
            <img src="${ns.productImageUrl(p)}" style="width:100%;height:130px;object-fit:cover;border-radius:12px;" alt="${ns.escapeHtml(p.name)}">
            <span class="af-sticker-badge">Grade ${ns.escapeHtml(p.quality_grade)}</span>
          </div>
          <div class="p-3 d-flex flex-column flex-grow-1">
            <div class="d-flex justify-content-between align-items-start gap-1 mb-1">
              <strong>${ns.escapeHtml(p.name)}</strong>
              ${ns.statusBadge(p.status)}
            </div>
            <div class="small text-muted mb-1">${ns.escapeHtml(p.farmer_name)} &middot; ${ns.escapeHtml(p.farmer_district)}</div>
            <div class="mb-2">${ns.ratingBadge(p.farmer_rating)}</div>
            <div class="fw-bold text-success fs-5 my-1">${ns.formatCurrency(p.price_per_unit)} <span class="small fw-normal text-muted">/ ${ns.escapeHtml(p.unit)}</span></div>
            <a href="/products/${p.id}" class="btn btn-af-primary btn-sm mt-auto w-100">View &amp; Enquire</a>
          </div>
        </div>
      </div>`;
  }

  async function loadOverview() {
    try {
      const data = await ns.apiFetch("/api/analytics/buyer");
      const s = data.summary;
      document.getElementById("bStatSaved").textContent = s.saved_products;
      document.getElementById("bStatPending").textContent = s.pending_enquiries;
      document.getElementById("bStatAccepted").textContent = s.accepted_orders;
      document.getElementById("bStatCompleted").textContent = s.completed_orders;

      document.getElementById("bRecommended").innerHTML =
        data.recommended_products.map(productMiniCard).join("") || `<div class="col-12 text-muted">No recommendations yet.</div>`;

      document.getElementById("bRecentEnquiries").innerHTML = data.recent_enquiries.map((e) => `
        <div class="border rounded-3 p-2 d-flex justify-content-between">
          <span>${ns.escapeHtml(e.product_name)} (${e.requested_quantity} ${ns.escapeHtml(e.product_unit)})</span>
          ${ns.statusBadge(e.status)}
        </div>`).join("") || `<div class="text-muted">No enquiries yet.</div>`;

      document.getElementById("bRecentOrders").innerHTML = data.recent_orders.map((o) => `
        <div class="border rounded-3 p-2 d-flex justify-content-between">
          <span>#${o.id} ${ns.escapeHtml(o.product_name)} &middot; ${ns.formatCurrency(o.total_amount)}</span>
          ${ns.statusBadge(o.status)}
        </div>`).join("") || `<div class="text-muted">No orders yet.</div>`;
    } catch (err) {
      ns.showToast(err.message, "danger");
    }
  }

  async function loadQuickMarketplace() {
    const q = document.getElementById("bMktQuery").value.trim();
    const url = "/api/marketplace?per_page=9" + (q ? "&q=" + encodeURIComponent(q) : "");
    const res = await ns.apiFetch(url);
    document.getElementById("bMktGrid").innerHTML =
      res.items.map(productMiniCard).join("") || `<div class="col-12 text-muted">No matching listings found.</div>`;
  }
  document.getElementById("bMktSearchBtn").addEventListener("click", loadQuickMarketplace);

  async function loadSaved() {
    const res = await ns.apiFetch("/api/products/saved");
    const box = document.getElementById("bSavedGrid");
    box.innerHTML = res.items.map((p) => `
      <div class="col-12 col-sm-6 col-md-4">
        <div class="af-product-card p-3 h-100 d-flex flex-column">
          <img src="${ns.productImageUrl(p)}" style="width:100%;height:130px;object-fit:cover;border-radius:10px;" class="mb-2" alt="">
          <strong>${ns.escapeHtml(p.name)}</strong>
          <div class="small text-muted mb-1">${ns.escapeHtml(p.farmer_name)} &middot; ${ns.escapeHtml(p.farmer_district)}</div>
          <div class="mb-2">${ns.ratingBadge(p.farmer_rating)}</div>
          <div class="fw-bold text-success my-1">${ns.formatCurrency(p.price_per_unit)} / ${ns.escapeHtml(p.unit)}</div>
          <div class="d-flex gap-2 mt-auto">
            <a href="/products/${p.id}" class="btn btn-af-primary btn-sm flex-grow-1">Enquire</a>
            <button class="btn btn-outline-danger btn-sm unsave-btn" data-id="${p.id}">Remove</button>
          </div>
        </div>
      </div>`).join("") || `<div class="col-12 text-muted">No saved products yet. Bookmark items in the marketplace!</div>`;

    box.querySelectorAll(".unsave-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await ns.apiFetch(`/api/products/${btn.getAttribute("data-id")}/save`, { method: "DELETE" });
        loadSaved();
      });
    });
  }

  async function loadCompare() {
    const sel = document.getElementById("bCompareCrop");
    const crop = compareLoaded ? sel.value : "";
    const res = await ns.apiFetch("/api/marketplace/compare" + (crop ? "?crop=" + encodeURIComponent(crop) : ""));
    if (!compareLoaded) {
      sel.innerHTML = res.available_crops.map((c) => `<option value="${ns.escapeHtml(c)}">${ns.escapeHtml(c)}</option>`).join("");
      sel.value = res.selected_crop;
      sel.addEventListener("change", loadCompare);
      compareLoaded = true;
    }
    document.getElementById("bCompareTable").innerHTML = res.listed_prices.listings.map((r) => `
      <tr>
        <td data-label="Farmer">${ns.escapeHtml(r.farmer_name)}</td>
        <td data-label="Rating">${ns.ratingBadge(r.farmer_rating)}</td>
        <td data-label="District">${ns.escapeHtml(r.district)}</td>
        <td data-label="Grade">${ns.escapeHtml(r.quality_grade)}</td>
        <td data-label="Price" class="fw-bold text-success">${ns.formatCurrency(r.price_per_unit)} / ${ns.escapeHtml(r.unit)}</td>
        <td data-label="Stock">${r.quantity} ${ns.escapeHtml(r.unit)}</td>
        <td data-label="Action" class="af-td-actions"><a href="/products/${r.product_id}" class="btn btn-outline-success btn-sm">View</a></td>
      </tr>`).join("") || `<tr><td colspan="7" class="text-muted text-center">No active listings for this crop.</td></tr>`;
  }

  async function loadNearby() {
    const res = await ns.apiFetch("/api/marketplace/nearby-farmers?radius_km=80");
    if (!nearbyMap) {
      nearbyMap = ns.initKeralaMap("bNearbyMap", [10.1632, 76.6413], 8);
      nearbyLayer = L.layerGroup().addTo(nearbyMap);
    }
    setTimeout(() => {
      nearbyMap.invalidateSize();
      ns.renderMapMarkers(nearbyMap, nearbyLayer, res.farmers, (f) => `<strong>${ns.escapeHtml(f.farm_name)}</strong><br>${ns.escapeHtml(f.district)} (${f.distance_km} km)`);
    }, 150);
    document.getElementById("bNearbyList").innerHTML = res.farmers.map((f) => `
      <div class="col-md-6">
        <div class="border rounded-3 p-2">
          <strong>${ns.escapeHtml(f.farm_name)}</strong> (${f.distance_km} km)
          <div class="text-muted">${ns.escapeHtml(f.district)} &middot; ${f.active_listings} active listings</div>
        </div>
      </div>`).join("") || `<div class="text-muted">No farmers within 80 km.</div>`;
  }

  async function loadEnquiries() {
    const res = await ns.apiFetch("/api/enquiries?per_page=30");
    const tbody = document.getElementById("bEnquiriesBody");
    tbody.innerHTML = res.items.map((e) => `
      <tr>
        <td data-label="Product"><a href="/products/${e.product_id}" class="fw-semibold text-success text-decoration-none">${ns.escapeHtml(e.product_name)}</a></td>
        <td data-label="Farmer">${ns.escapeHtml(e.farmer_name)}</td>
        <td data-label="Qty">${e.requested_quantity} ${ns.escapeHtml(e.product_unit)}</td>
        <td data-label="Preferred Date">${ns.formatDate(e.preferred_date)}</td>
        <td data-label="Status">${ns.statusBadge(e.status)}</td>
        <td data-label="Action" class="af-td-actions">
          ${e.status === "pending" ? `<button class="btn btn-outline-danger btn-sm cancel-enq-btn" data-id="${e.id}">Cancel</button>` : "—"}
        </td>
      </tr>`).join("") || `<tr><td colspan="6" class="text-muted text-center">No enquiries sent yet.</td></tr>`;

    tbody.querySelectorAll(".cancel-enq-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await ns.apiFetch(`/api/enquiries/${btn.getAttribute("data-id")}/status`, {
          method: "PUT",
          body: { status: "cancelled" },
        });
        ns.showToast("Enquiry cancelled");
        loadEnquiries();
      });
    });
  }

  async function loadOrders() {
    const res = await ns.apiFetch("/api/orders?per_page=30");
    const tbody = document.getElementById("bOrdersBody");
    tbody.innerHTML = res.items.map((o) => `
      <tr>
        <td data-label="Order #">#${o.id}</td>
        <td data-label="Farmer">
          <div>${ns.escapeHtml(o.farmer_name)}</div>
          ${o.farmer_phone ? `<a href="tel:${ns.escapeHtml(o.farmer_phone)}" class="small text-success text-decoration-none"><i class="bi bi-telephone me-1"></i>${ns.escapeHtml(o.farmer_phone)}</a>` : ""}
        </td>
        <td data-label="Product">${ns.escapeHtml(o.product_name)}</td>
        <td data-label="Qty">${o.total_quantity} ${ns.escapeHtml(o.product_unit)}</td>
        <td data-label="Total" class="fw-bold">${ns.formatCurrency(o.total_amount)}</td>
        <td data-label="Status">${ns.statusBadge(o.status)}</td>
        <td data-label="Action" class="af-td-actions">
          <div class="d-flex flex-wrap gap-1 justify-content-end">
            ${o.status === "accepted" ? `<button class="btn btn-outline-danger btn-sm cancel-ord-btn" data-id="${o.id}">Cancel</button>` : ""}
            ${o.status === "completed" && !o.has_review ? `<button class="btn btn-warning text-dark btn-sm review-ord-btn" data-id="${o.id}" data-fid="${o.farmer_id}" data-fname="${ns.escapeHtml(o.farmer_name)}"><i class="bi bi-star-fill me-1"></i>Rate Seller</button>` : ""}
            ${o.has_review ? `<span class="af-rating-pill" title="${ns.escapeHtml(o.review.comment || '')}">${ns.renderStars(o.review.rating)}</span>` : ""}
          </div>
        </td>
      </tr>`).join("") || `<tr><td colspan="7" class="text-muted text-center">No orders yet.</td></tr>`;

    tbody.querySelectorAll(".cancel-ord-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await ns.apiFetch(`/api/orders/${btn.getAttribute("data-id")}/status`, {
          method: "PUT",
          body: { status: "cancelled" },
        });
        ns.showToast("Order cancelled");
        loadOrders();
      });
    });

    tbody.querySelectorAll(".review-ord-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        ns.openSellerRatingModal({
          orderId: Number(btn.getAttribute("data-id")),
          farmerId: Number(btn.getAttribute("data-fid")),
          farmerName: btn.getAttribute("data-fname"),
          onSuccess: () => loadOrders(),
        });
      });
    });
  }
});
