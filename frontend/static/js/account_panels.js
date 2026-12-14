/**
 * Shared dashboard helper for Notifications, Profile, Settings, and Tab Switching.
 */
(function (ns) {
  ns.initDashboardTabs = function (onTabChange) {
    const links = document.querySelectorAll(".af-sidebar .nav-link[data-pane]");
    const panes = document.querySelectorAll(".dash-pane");

    function activate(paneName) {
      links.forEach((l) => l.classList.toggle("active", l.getAttribute("data-pane") === paneName));
      panes.forEach((p) => p.classList.toggle("d-none", p.id !== `pane-${paneName}`));
      if (onTabChange) onTabChange(paneName);
    }

    links.forEach((link) => {
      link.addEventListener("click", (e) => {
        e.preventDefault();
        const paneName = link.getAttribute("data-pane");
        history.replaceState(null, "", "#" + paneName);
        activate(paneName);
      });
    });

    const hash = window.location.hash.replace("#", "");
    const valid = [...links].some((l) => l.getAttribute("data-pane") === hash);
    activate(valid ? hash : links[0].getAttribute("data-pane"));
    return activate;
  };

  ns.loadNotificationsPane = async function () {
    const list = document.getElementById("notificationsList");
    if (!list) return;
    try {
      const data = await ns.apiFetch("/api/notifications?per_page=30");
      if (!data.items.length) {
        list.innerHTML = `<div class="text-muted small py-3">No notifications yet.</div>`;
        return;
      }
      list.innerHTML = data.items.map((n) => `
        <div class="list-group-item d-flex justify-content-between align-items-start gap-2 ${n.is_read ? "" : "bg-light"}">
          <div>
            <div class="fw-semibold ${n.is_read ? "" : "text-success"}">${ns.escapeHtml(n.title)}</div>
            <div class="small text-muted">${ns.escapeHtml(n.message)}</div>
            <div class="text-muted" style="font-size:0.75rem;">${ns.formatDate(n.created_at)}</div>
          </div>
          ${n.is_read ? `<span class="badge text-bg-light">Read</span>` : `<button class="btn btn-outline-success btn-sm mark-read-btn" data-id="${n.id}">Mark read</button>`}
        </div>`).join("");

      list.querySelectorAll(".mark-read-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
          await ns.apiFetch(`/api/notifications/${btn.getAttribute("data-id")}/read`, { method: "PUT" });
          ns.refreshNotificationBadge();
          ns.loadNotificationsPane();
        });
      });
    } catch (err) {
      ns.showToast(err.message, "danger");
    }
  };

  ns.initAccountPanels = async function () {
    const markAllBtn = document.getElementById("markAllReadBtn");
    if (markAllBtn) {
      markAllBtn.addEventListener("click", async () => {
        await ns.apiFetch("/api/notifications/read-all", { method: "PUT" });
        ns.refreshNotificationBadge();
        ns.loadNotificationsPane();
        ns.showToast("All notifications marked as read");
      });
    }

    const profForm = document.getElementById("profileForm");
    if (profForm) {
      try {
        const me = await ns.apiFetch("/api/auth/me");
        if (me.user) {
          const u = me.user;
          document.getElementById("profName").value = u.full_name || "";
          document.getElementById("profPhone").value = u.phone || "";
          document.getElementById("profDistrict").value = u.district || "Ernakulam";
          document.getElementById("profLocation").value = u.location || "";
          if (u.role === "farmer" && u.farmer_profile) {
            document.getElementById("profFarmerFields").classList.remove("d-none");
            document.getElementById("profFarmName").value = u.farmer_profile.farm_name || "";
            document.getElementById("profFarmAddress").value = u.farmer_profile.farm_address || "";
            document.getElementById("profPrimaryCrops").value = u.farmer_profile.primary_crops || "";
          }
          if (u.role === "buyer" && u.buyer_profile) {
            document.getElementById("profBuyerFields").classList.remove("d-none");
            document.getElementById("profBizName").value = u.buyer_profile.business_name || "";
            document.getElementById("profBizCat").value = u.buyer_profile.buyer_category || "";
            document.getElementById("profDeliveryAddr").value = u.buyer_profile.delivery_address || "";
          }
        }
      } catch (_) {}

      profForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        try {
          const fd = new FormData(profForm);
          await ns.apiFetch("/api/auth/profile", { method: "PUT", body: fd });
          ns.showToast("Profile updated successfully");
        } catch (err) {
          ns.showToast(err.message, "danger");
        }
      });
    }

    const pwdForm = document.getElementById("passwordForm");
    if (pwdForm) {
      pwdForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        try {
          await ns.apiFetch("/api/auth/profile", {
            method: "PUT",
            body: {
              current_password: document.getElementById("curPwd").value,
              new_password: document.getElementById("newPwd").value,
            },
          });
          pwdForm.reset();
          ns.showToast("Password updated");
        } catch (err) {
          ns.showToast(err.message, "danger");
        }
      });
    }
  };
})(window.AgriFinAI);
