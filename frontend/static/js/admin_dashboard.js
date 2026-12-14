/**
 * Administrator Dashboard controller.
 */
document.addEventListener("DOMContentLoaded", () => {
  const ns = window.AgriFinAI;

  ns.initDashboardTabs((pane) => {
    if (pane === "overview") loadOverview();
    if (pane === "users") loadUsers();
    if (pane === "products") loadProducts();
    if (pane === "enquiries") loadEnquiries();
    if (pane === "transport") loadTransportGroups();
    if (pane === "reports") loadReports();
    if (pane === "notifications") ns.loadNotificationsPane();
  });

  ns.initAccountPanels();
  document.getElementById("aUserRoleFilter").addEventListener("change", loadUsers);

  async function loadOverview() {
    const res = await ns.apiFetch("/api/admin/dashboard");
    const s = res.stats;
    document.getElementById("aUsers").textContent = s.total_users;
    document.getElementById("aRoles").textContent = `${s.total_farmers} / ${s.total_buyers}`;
    document.getElementById("aActiveProds").textContent = s.active_listings;
    document.getElementById("aEnquiries").textContent = s.total_enquiries;
    document.getElementById("aCompleted").textContent = s.completed_orders;
    document.getElementById("aGroups").textContent = s.active_transport_groups;
    document.getElementById("aTotalProds").textContent = s.total_products;
    document.getElementById("aReports").textContent = s.open_reports;

    ns.renderChart("aDistrictChart", {
      type: "bar",
      data: {
        labels: res.analytics.users_by_district.map((d) => d.district),
        datasets: [{ label: "Users", data: res.analytics.users_by_district.map((d) => d.count), backgroundColor: "#174D35" }],
      },
      options: { plugins: { legend: { display: false } } },
    });

    ns.renderChart("aCategoryChart", {
      type: "doughnut",
      data: {
        labels: res.analytics.products_by_category.map((c) => c.category),
        datasets: [{ data: res.analytics.products_by_category.map((c) => c.count), backgroundColor: ns.CHART_COLORS }],
      },
    });
  }

  async function loadUsers() {
    const role = document.getElementById("aUserRoleFilter").value;
    const res = await ns.apiFetch("/api/admin/users?per_page=50" + (role ? `&role=${role}` : ""));
    const tbody = document.getElementById("aUsersBody");
    tbody.innerHTML = res.items.map((u) => `
      <tr>
        <td data-label="Name" class="fw-semibold">${ns.escapeHtml(u.full_name)}</td>
        <td data-label="Email" class="small">${ns.escapeHtml(u.email)}</td>
        <td data-label="Role" class="text-capitalize">${ns.escapeHtml(u.role)}</td>
        <td data-label="District">${ns.escapeHtml(u.district)}</td>
        <td data-label="Status">${u.is_active ? `<span class="badge text-bg-success">Active</span>` : `<span class="badge text-bg-danger">Inactive</span>`}</td>
        <td data-label="Action" class="af-td-actions">
          ${u.id !== window.AGRIFINAI_USER.id ? `
            <button class="btn btn-sm ${u.is_active ? "btn-outline-danger" : "btn-outline-success"} toggle-user-btn" data-id="${u.id}" data-active="${!u.is_active}">
              ${u.is_active ? "Deactivate" : "Activate"}
            </button>
          ` : "—"}
        </td>
      </tr>`).join("");

    tbody.querySelectorAll(".toggle-user-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await ns.apiFetch(`/api/admin/users/${btn.getAttribute("data-id")}/status`, {
            method: "PUT",
            body: { is_active: btn.getAttribute("data-active") === "true" },
          });
          ns.showToast("User status updated");
          loadUsers();
        } catch (err) {
          ns.showToast(err.message, "danger");
        }
      });
    });
  }

  async function loadProducts() {
    const res = await ns.apiFetch("/api/admin/products?per_page=50");
    const tbody = document.getElementById("aProductsBody");
    tbody.innerHTML = res.items.map((p) => `
      <tr>
        <td data-label="Crop"><a href="/products/${p.id}" class="fw-semibold text-success text-decoration-none">${ns.escapeHtml(p.name)}</a></td>
        <td data-label="Farmer">${ns.escapeHtml(p.farmer_name)}</td>
        <td data-label="District">${ns.escapeHtml(p.farmer_district)}</td>
        <td data-label="Price">${ns.formatCurrency(p.price_per_unit)}/${ns.escapeHtml(p.unit)}</td>
        <td data-label="Qty">${p.quantity}</td>
        <td data-label="Status">${ns.statusBadge(p.status)}</td>
        <td data-label="Action" class="af-td-actions">
          <button class="btn btn-outline-danger btn-sm admin-del-prod" data-id="${p.id}">Remove</button>
        </td>
      </tr>`).join("") || `<tr><td colspan="7" class="text-muted text-center">No listings found.</td></tr>`;

    tbody.querySelectorAll(".admin-del-prod").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!confirm("Remove this listing from the marketplace?")) return;
        await ns.apiFetch(`/api/admin/products/${btn.getAttribute("data-id")}`, { method: "DELETE" });
        ns.showToast("Listing removed");
        loadProducts();
      });
    });
  }

  async function loadEnquiries() {
    const res = await ns.apiFetch("/api/admin/enquiries?per_page=50");
    document.getElementById("aEnquiriesBody").innerHTML = res.items.map((e) => `
      <tr>
        <td data-label="Buyer">${ns.escapeHtml(e.buyer_name)}</td>
        <td data-label="Farmer">${ns.escapeHtml(e.farmer_name)}</td>
        <td data-label="Product">${ns.escapeHtml(e.product_name)}</td>
        <td data-label="Qty">${e.requested_quantity} ${ns.escapeHtml(e.product_unit)}</td>
        <td data-label="Status">${ns.statusBadge(e.status)}</td>
        <td data-label="Date">${ns.formatDate(e.created_at)}</td>
      </tr>`).join("");
  }

  async function loadTransportGroups() {
    const res = await ns.apiFetch("/api/admin/transport-groups");
    document.getElementById("aGroupsBody").innerHTML = res.items.map((g) => `
      <div class="col-md-6">
        <div class="border rounded-3 p-3">
          <div class="d-flex justify-content-between">
            <strong>Group #${g.id}: ${ns.escapeHtml(g.destination)}</strong>
            ${ns.statusBadge(g.status)}
          </div>
          <div class="small text-muted">Creator: ${ns.escapeHtml(g.creator_name)} &middot; ${g.pickup_date}</div>
          <div class="small mt-1">Load: ${g.total_load}/${g.vehicle_capacity} kg &middot; Est. Cost: ${ns.formatCurrency(g.estimated_total_cost)} &middot; Members: ${g.member_count}</div>
        </div>
      </div>`).join("");
  }

  async function loadReports() {
    const res = await ns.apiFetch("/api/admin/reports");
    const tbody = document.getElementById("aReportsBody");
    tbody.innerHTML = res.items.map((r) => `
      <tr>
        <td data-label="Product">${ns.escapeHtml(r.product_name)}</td>
        <td data-label="Farmer">${ns.escapeHtml(r.farmer_name)}</td>
        <td data-label="Reporter">${ns.escapeHtml(r.reporter_name)}</td>
        <td data-label="Reason" class="small">${ns.escapeHtml(r.reason)}</td>
        <td data-label="Status">${ns.statusBadge(r.status)}</td>
        <td data-label="Action" class="af-td-actions">
          ${r.status === "open" ? `
            <div class="d-flex flex-wrap gap-1 justify-content-end">
              <button class="btn btn-danger btn-sm rep-act" data-id="${r.id}" data-status="resolved" data-remove="true">Remove Listing</button>
              <button class="btn btn-outline-secondary btn-sm rep-act" data-id="${r.id}" data-status="dismissed" data-remove="false">Dismiss</button>
            </div>
          ` : "—"}
        </td>
      </tr>`).join("") || `<tr><td colspan="6" class="text-muted text-center">No reported listings.</td></tr>`;

    tbody.querySelectorAll(".rep-act").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await ns.apiFetch(`/api/admin/reports/${btn.getAttribute("data-id")}`, {
          method: "PUT",
          body: {
            status: btn.getAttribute("data-status"),
            remove_product: btn.getAttribute("data-remove") === "true",
          },
        });
        ns.showToast("Report updated");
        loadReports();
      });
    });
  }
});
