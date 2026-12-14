/**
 * Leaflet + OpenStreetMap helpers for AgriFinAI.
 */
(function (ns) {
  ns.initKeralaMap = function (elementId, center = [10.1632, 76.6413], zoom = 7) {
    const el = document.getElementById(elementId);
    if (!el || typeof L === "undefined") return null;
    const map = L.map(elementId).setView(center, zoom);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 18,
      attribution: "&copy; OpenStreetMap contributors",
    }).addTo(map);
    return map;
  };

  ns.renderMapMarkers = function (map, layerGroup, items, popupBuilder) {
    if (!map || !layerGroup) return;
    layerGroup.clearLayers();
    const bounds = [];
    items.forEach((item) => {
      if (item.latitude == null || item.longitude == null) return;
      const latlng = [Number(item.latitude), Number(item.longitude)];
      const marker = L.marker(latlng).bindPopup(popupBuilder(item));
      layerGroup.addLayer(marker);
      bounds.push(latlng);
    });
    if (bounds.length > 0) {
      map.fitBounds(bounds, { padding: [30, 30], maxZoom: 12 });
    }
  };
})(window.AgriFinAI);
