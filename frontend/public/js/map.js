/* Google Maps helper shared by the pages that show a map.
   Without an API key the page still works: users can type coordinates or use their location. */

const DHAKA = { lat: 23.7806, lng: 90.4074 };
let googleMapsPromise = null;

function loadGoogleMaps(key) {
  if (googleMapsPromise) return googleMapsPromise;
  googleMapsPromise = new Promise((resolve, reject) => {
    window.__sompMapsReady = () => resolve();
    const script = document.createElement("script");
    script.src =
      "https://maps.googleapis.com/maps/api/js?libraries=maps,marker&loading=async&callback=__sompMapsReady&key=" +
      encodeURIComponent(key);
    script.async = true;
    script.onerror = () => reject(new Error("Google Maps could not be loaded"));
    document.head.appendChild(script);
  });
  return googleMapsPromise;
}

function mapMessage(element, text) {
  element.innerHTML = `<div class="flex h-full items-center justify-center p-6 text-center text-sm text-gray-500">${esc(text)}</div>`;
}

/** Creates a map inside `element`. If maps are unavailable, the returned methods do nothing. */
async function createMap(element, meta, { center = DHAKA, zoom = 11, onPick } = {}) {
  const unavailable = { ready: false, addMarker() {}, removeMarker() {}, clear() {}, setCenter() {}, fit() {} };
  if (!meta.maps.key) {
    mapMessage(element, "Map is not configured yet. Add GOOGLE_MAPS_API_KEY to the .env file and restart the server.");
    return unavailable;
  }
  window.gm_authFailure = () => mapMessage(element, "Google rejected the Maps API key. Check GOOGLE_MAPS_API_KEY.");
  try {
    await loadGoogleMaps(meta.maps.key);
  } catch (error) {
    mapMessage(element, error.message);
    return unavailable;
  }

  const map = new google.maps.Map(element, { center, zoom, mapId: meta.maps.map_id });
  const infoWindow = new google.maps.InfoWindow();
  let markers = [];
  if (onPick) map.addListener("click", (e) => onPick(e.latLng.lat(), e.latLng.lng()));

  return {
    ready: true,
    /** `info` is HTML; escape user text with esc() before passing it. */
    addMarker({ lat, lng, title, info, color = "#047857", zIndex }) {
      const pin = new google.maps.marker.PinElement({ background: color, borderColor: "#ffffff", glyphColor: "#ffffff" });
      const marker = new google.maps.marker.AdvancedMarkerElement({
        map,
        position: { lat, lng },
        title,
        zIndex, // a higher number is drawn above other pins
        gmpClickable: Boolean(info),
        // Newer Maps versions use the pin itself as content; older ones expose `pin.element`.
        content: pin instanceof Node ? pin : pin.element,
      });
      if (info) {
        marker.addEventListener("gmp-click", () => {
          infoWindow.setContent(`<div style="color:#111827;font-size:13px">${info}</div>`);
          infoWindow.open({ map, anchor: marker });
        });
      }
      markers.push(marker);
      return marker;
    },
    removeMarker(marker) {
      if (!marker) return;
      marker.map = null;
      markers = markers.filter((m) => m !== marker);
    },
    clear() {
      markers.forEach((m) => (m.map = null));
      markers = [];
    },
    setCenter(lat, lng, newZoom) {
      map.setCenter({ lat, lng });
      if (newZoom) map.setZoom(newZoom);
    },
    fit() {
      if (!markers.length) return;
      if (markers.length === 1) {
        map.setCenter(markers[0].position);
        map.setZoom(14);
        return;
      }
      const bounds = new google.maps.LatLngBounds();
      markers.forEach((m) => bounds.extend(m.position));
      map.fitBounds(bounds, 40);
    },
  };
}

function currentPosition() {
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation) return reject(new Error("This browser cannot share its location"));
    navigator.geolocation.getCurrentPosition(
      (p) => resolve({ lat: p.coords.latitude, lng: p.coords.longitude }),
      () => reject(new Error("Location was not shared. Allow location access, or pick a point on the map.")),
      { enableHighAccuracy: true, timeout: 10000 }
    );
  });
}

/**
 * Connects a map, a "use my location" button and two inputs so any of them sets the position.
 * `form` must contain inputs named latitude and longitude.
 */
function locationPicker({ form, map, button, onChange }) {
  let marker = null;
  function set(lat, lng, recenter = false) {
    form.elements.latitude.value = lat.toFixed(6);
    form.elements.longitude.value = lng.toFixed(6);
    map.removeMarker(marker);
    marker = map.addMarker({ lat, lng, title: "Selected location", color: "#b91c1c", zIndex: 1000 });
    if (recenter) map.setCenter(lat, lng, 15);
    if (onChange) onChange(lat, lng);
  }
  button?.addEventListener("click", async () => {
    button.disabled = true;
    try {
      const { lat, lng } = await currentPosition();
      set(lat, lng, true);
    } catch (error) {
      toast(error.message, "error");
    } finally {
      button.disabled = false;
    }
  });
  return { set };
}

function mapsLink(lat, lng) {
  return `https://www.google.com/maps/search/?api=1&query=${lat},${lng}`;
}

function directionsLink(lat, lng) {
  return `https://www.google.com/maps/dir/?api=1&destination=${lat},${lng}`;
}
