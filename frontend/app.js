const API_BASE_URL = "https://kerala-transit-live.onrender.com"; // Replace this with your Koyeb cloud URL when deployed.

const STOPS_STORAGE_KEY = "kerala_transit_stops";
const ARRIVALS_STORAGE_PREFIX = "kerala_transit_arrivals_";
const DEVICE_ID_STORAGE_KEY = "kerala_transit_device_id";

function createDeviceId() {
  if (crypto.randomUUID) {
    return crypto.randomUUID();
  }
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0"));
  return `${hex.slice(0, 4).join("")}-${hex.slice(4, 6).join("")}-${hex
    .slice(6, 8)
    .join("")}-${hex.slice(8, 10).join("")}-${hex.slice(10).join("")}`;
}

function getDeviceId() {
  try {
    const storedDeviceId = localStorage.getItem(DEVICE_ID_STORAGE_KEY);
    if (storedDeviceId) {
      return storedDeviceId;
    }
    const deviceId = createDeviceId();
    localStorage.setItem(DEVICE_ID_STORAGE_KEY, deviceId);
    return deviceId;
  } catch (error) {
    console.warn("Could not persist transit device ID:", error);
    return createDeviceId();
  }
}

const DEVICE_ID = getDeviceId();
const translations = {
  en: {
    appName: "Kerala Transit Live",
    homeLabel: "Kerala Transit Live home",
    journeySearch: "Journey search",
    tagline: "Your journey, in real time",
    eyebrow: "TRANSIT, MADE SIMPLE",
    pageTitle: "Where are you headed?",
    introCopy: "Find your next bus, train or ferry across Kerala.",
    fromLabel: "From Stop (പുറപ്പെടുന്ന സ്ഥലം)",
    toLabel: "To Stop (എത്തിച്ചേരുന്ന സ്ഥലം)",
    selectStop: "Choose a stop",
    resultsEyebrow: "UP NEXT",
    resultsTitle: "Live arrivals",
    ready: "Ready",
    chooseStops: "Choose your departure and destination to see arrivals.",
    loadingStops: "Loading stops…",
    loadingArrivals: "Finding your arrivals…",
    noArrivals: "No scheduled trips were found for this journey today.",
    sameStop: "Choose two different stops to search.",
    stopsUnavailable: "Stops could not be loaded. Check your connection and try again.",
    arrivalsUnavailable: "Arrivals are temporarily unavailable. Please try again.",
    offline: "You are offline. Showing saved stops where available.",
    online: "Connection restored.",
    footer: "Built for Kerala. Updated by commuters.",
    liveEta: "Live ETA",
    scheduledTime: "Scheduled time",
    scheduledArrival: "Scheduled",
    onTime: "On Time",
    delayed: "+{minutes} mins",
    liveConfirmed: "LIVE • Confirmed by {count}",
    checkIn: "I'm on this bus / Just saw it",
    checkingIn: "Sending check-in…",
    checkInSuccess: "Thanks! Your check-in was recorded.",
    outsideGeofence: "You appear to be outside the 300m stop area.",
    gpsDenied: "Location permission was denied. Allow GPS access to check in.",
    gpsUnavailable: "Your location could not be read. Check GPS and try again.",
    checkInFailed: "Check-in failed. Please try again.",
    switchLanguage: "Switch to Malayalam",
    swapStops: "Swap stops",
    modePrivate: "Private",
    modeRail: "Rail",
    modeFerry: "Ferry",
    statusOnRoute: "On Route",
    statusDeparted: "Departed",
    statusScheduled: "Scheduled",
    stopsCacheFailed: "Stops loaded, but could not be saved for offline use."
  },
  ml: {
    appName: "കേരള ട്രാൻസിറ്റ് ലൈവ്",
    homeLabel: "കേരള ട്രാൻസിറ്റ് ലൈവ് ഹോം",
    journeySearch: "യാത്ര തിരയുക",
    tagline: "നിങ്ങളുടെ യാത്ര, തത്സമയം",
    eyebrow: "യാത്ര ഇനി ലളിതം",
    pageTitle: "എങ്ങോട്ടാണ് യാത്ര?",
    introCopy: "കേരളത്തിലുടനീളമുള്ള ബസ്, ട്രെയിൻ, ഫെറി വിവരങ്ങൾ കണ്ടെത്തൂ.",
    fromLabel: "From Stop (പുറപ്പെടുന്ന സ്ഥലം)",
    toLabel: "To Stop (എത്തിച്ചേരുന്ന സ്ഥലം)",
    selectStop: "സ്റ്റോപ്പ് തിരഞ്ഞെടുക്കുക",
    resultsEyebrow: "അടുത്തത്",
    resultsTitle: "തത്സമയ വരവുകൾ",
    ready: "തയ്യാർ",
    chooseStops: "വരവുകൾ കാണാൻ പുറപ്പെടുന്ന സ്ഥലവും ലക്ഷ്യസ്ഥാനവും തിരഞ്ഞെടുക്കുക.",
    loadingStops: "സ്റ്റോപ്പുകൾ ലോഡ് ചെയ്യുന്നു…",
    loadingArrivals: "വരവുകൾ കണ്ടെത്തുന്നു…",
    noArrivals: "ഇന്ന് ഈ യാത്രയ്ക്ക് ഷെഡ്യൂൾ ചെയ്ത സർവീസുകളില്ല.",
    sameStop: "തിരയാൻ വ്യത്യസ്തമായ രണ്ട് സ്റ്റോപ്പുകൾ തിരഞ്ഞെടുക്കുക.",
    stopsUnavailable: "സ്റ്റോപ്പുകൾ ലോഡ് ചെയ്യാനായില്ല. കണക്ഷൻ പരിശോധിച്ച് വീണ്ടും ശ്രമിക്കുക.",
    arrivalsUnavailable: "വരവുകൾ ഇപ്പോൾ ലഭ്യമല്ല. വീണ്ടും ശ്രമിക്കുക.",
    offline: "ഓഫ്‌ലൈനിലാണ്. ലഭ്യമെങ്കിൽ സംരക്ഷിച്ച സ്റ്റോപ്പുകൾ കാണിക്കുന്നു.",
    online: "കണക്ഷൻ പുനഃസ്ഥാപിച്ചു.",
    footer: "കേരളത്തിനായി. യാത്രക്കാർ പുതുക്കുന്നത്.",
    liveEta: "തത്സമയ എത്തിച്ചേരൽ",
    scheduledTime: "ഷെഡ്യൂൾ സമയം",
    scheduledArrival: "ഷെഡ്യൂൾ",
    onTime: "കൃത്യസമയം",
    delayed: "+{minutes} മിനിറ്റ്",
    liveConfirmed: "LIVE • {count} പേരുടെ സ്ഥിരീകരണം",
    checkIn: "ഞാൻ ഈ ബസിലുണ്ട് / ഇപ്പോൾ കണ്ടു",
    checkingIn: "ചെക്ക്-ഇൻ അയക്കുന്നു…",
    checkInSuccess: "നന്ദി! നിങ്ങളുടെ ചെക്ക്-ഇൻ രേഖപ്പെടുത്തി.",
    outsideGeofence: "സ്റ്റോപ്പിൽ നിന്ന് 300 മീറ്ററിനുള്ളിലല്ലെന്ന് തോന്നുന്നു.",
    gpsDenied: "ലൊക്കേഷൻ അനുമതി നിരസിച്ചു. ചെക്ക്-ഇൻ ചെയ്യാൻ GPS അനുവദിക്കുക.",
    gpsUnavailable: "ലൊക്കേഷൻ ലഭിച്ചില്ല. GPS പരിശോധിച്ച് വീണ്ടും ശ്രമിക്കുക.",
    checkInFailed: "ചെക്ക്-ഇൻ പരാജയപ്പെട്ടു. വീണ്ടും ശ്രമിക്കുക.",
    switchLanguage: "Switch to English",
    swapStops: "സ്റ്റോപ്പുകൾ മാറ്റുക",
    modePrivate: "സ്വകാര്യ ബസ്",
    modeRail: "റെയിൽ",
    modeFerry: "ഫെറി",
    statusOnRoute: "യാത്രയിൽ",
    statusDeparted: "കടന്നുപോയി",
    statusScheduled: "ഷെഡ്യൂൾ",
    stopsCacheFailed: "സ്റ്റോപ്പുകൾ ലോഡ് ചെയ്തു, പക്ഷേ ഓഫ്‌ലൈനായി സംരക്ഷിക്കാനായില്ല."
  }
};

const fromStopSelect = document.querySelector("#from-stop");
const toStopSelect = document.querySelector("#to-stop");
const arrivalList = document.querySelector("#arrival-list");
const resultsMessage = document.querySelector("#results-message");
const connectionIndicator = document.querySelector("#connection-indicator");
const toast = document.querySelector("#toast");
const languageToggle = document.querySelector("#language-toggle");
let currentLanguage = "en";
let availableStops = [];
let arrivalRequestNumber = 0;
let toastTimeout;

function text(key, values = {}) {
  const template = translations[currentLanguage][key] || translations.en[key] || key;
  return template.replace(/\{(\w+)\}/g, (match, name) =>
    Object.prototype.hasOwnProperty.call(values, name) ? values[name] : match
  );
}

function showToast(message, isError = false) {
  window.clearTimeout(toastTimeout);
  toast.textContent = message;
  toast.classList.toggle("is-error", isError);
  toast.hidden = false;
  toastTimeout = window.setTimeout(() => {
    toast.hidden = true;
  }, 4200);
}

function setConnectionState(online) {
  connectionIndicator.classList.toggle("is-offline", !online);
  const label = connectionIndicator.querySelector("[data-i18n]");
  label.textContent = online ? text("ready") : text("offline");
}

function getStopName(stop) {
  const englishName = stop.name_en || stop.name_ml || `Stop ${stop.stop_id}`;
  const malayalamName = stop.name_ml || stop.name_en || `Stop ${stop.stop_id}`;
  return currentLanguage === "ml" ? malayalamName : englishName;
}

function normalizeStops(payload) {
  const stops = Array.isArray(payload) ? payload : payload && payload.stops;
  if (!Array.isArray(stops)) {
    throw new Error("The stops response must be a list.");
  }
  return stops.filter(
    (stop) =>
      stop &&
      stop.stop_id !== undefined &&
      (stop.name_en || stop.name_ml)
  );
}

function populateStopSelect(select, selectedValue) {
  const placeholder = document.createElement("option");
  placeholder.value = "";
  placeholder.textContent = text("selectStop");
  select.replaceChildren(placeholder);

  for (const stop of availableStops) {
    const option = document.createElement("option");
    option.value = String(stop.stop_id);
    option.textContent = getStopName(stop);
    select.append(option);
  }

  if (selectedValue && availableStops.some((stop) => String(stop.stop_id) === selectedValue)) {
    select.value = selectedValue;
  }
}

function renderStopOptions() {
  const fromValue = fromStopSelect.value;
  const toValue = toStopSelect.value;
  populateStopSelect(fromStopSelect, fromValue);
  populateStopSelect(toStopSelect, toValue);
}

function setStops(payload) {
  availableStops = normalizeStops(payload);
  renderStopOptions();
}

function loadCachedStops() {
  try {
    const storedStops = window.localStorage.getItem(STOPS_STORAGE_KEY);
    if (storedStops === null) {
      return false;
    }
    setStops(JSON.parse(storedStops));
    return true;
  } catch (error) {
    console.error("Could not read cached transit stops:", error);
    showToast(text("stopsUnavailable"), true);
    return false;
  }
}

async function fetchStops() {
  try {
    const response = await fetch(`${API_BASE_URL}/stops`);
    if (!response.ok) {
      throw new Error(`Stops request failed with HTTP ${response.status}.`);
    }
    const payload = await response.json();
    setStops(payload);
    try {
      window.localStorage.setItem(STOPS_STORAGE_KEY, JSON.stringify(payload));
    } catch (error) {
      console.error("Could not cache transit stops:", error);
      showToast(text("stopsCacheFailed"), true);
    }
  } catch (error) {
    console.error("Could not fetch transit stops:", error);
    if (availableStops.length === 0) {
      resultsMessage.textContent = text("stopsUnavailable");
      showToast(text("stopsUnavailable"), true);
    } else if (!navigator.onLine) {
      showToast(text("offline"));
    }
  }
}

function saveArrivals(fromId, toId, arrivals) {
  const key = `${ARRIVALS_STORAGE_PREFIX}${fromId}_${toId}`;
  try {
    window.localStorage.setItem(key, JSON.stringify(arrivals));
  } catch (error) {
    console.error("Could not cache arrival results:", error);
  }
}

function loadCachedArrivals(fromId, toId) {
  const key = `${ARRIVALS_STORAGE_PREFIX}${fromId}_${toId}`;
  try {
    const storedArrivals = window.localStorage.getItem(key);
    return storedArrivals === null ? null : JSON.parse(storedArrivals);
  } catch (error) {
    console.error("Could not read cached arrivals:", error);
    return null;
  }
}

function modeLabel(mode) {
  const normalizedMode = String(mode || "").toLowerCase();
  if (normalizedMode === "ksrtc") {
    return "KSRTC";
  }
  if (normalizedMode === "private_bus") {
    return text("modePrivate");
  }
  if (normalizedMode === "rail") {
    return text("modeRail");
  }
  if (normalizedMode === "ferry") {
    return text("modeFerry");
  }
  return mode || "Transit";
}

function statusLabel(status) {
  const labels = {
    "On Route": "statusOnRoute",
    Departed: "statusDeparted",
    Scheduled: "statusScheduled"
  };
  return labels[status] ? text(labels[status]) : status || text("statusScheduled");
}

function makeElement(tagName, className, content) {
  const element = document.createElement(tagName);
  if (className) {
    element.className = className;
  }
  if (content !== undefined && content !== null) {
    element.textContent = content;
  }
  return element;
}

function createArrivalCard(arrival) {
  const card = makeElement("article", "arrival-card");
  const topLine = makeElement("div", "card-topline");
  const routeHeading = makeElement("div", "route-heading");
  routeHeading.append(
    makeElement("span", "route-number", arrival.route_number || "—"),
    makeElement(
      "h3",
      "route-title",
      currentLanguage === "ml"
        ? arrival.route_name_ml || arrival.route_name_en || ""
        : arrival.route_name_en || arrival.route_name_ml || ""
    )
  );
  topLine.append(routeHeading, makeElement("span", "mode-badge", modeLabel(arrival.mode)));
  card.append(topLine);

  const metadata = makeElement("div", "card-meta");
  if (arrival.vehicle_reg) {
    const vehicle = makeElement("span", "vehicle-reg", arrival.vehicle_reg);
    vehicle.setAttribute("aria-label", arrival.vehicle_reg);
    metadata.append(vehicle);
  }
  card.append(metadata);

  const etaRow = makeElement("div", "eta-row");
  const etaCopy = makeElement("div", "eta-copy");
  const etaLabel = arrival.is_live ? text("liveEta") : text("scheduledTime");
  etaCopy.append(
    makeElement("span", "eta-label", etaLabel),
    makeElement("div", "eta-time", arrival.live_eta || arrival.scheduled_arrival || "—")
  );
  if (arrival.is_live && arrival.scheduled_arrival) {
    etaCopy.append(
      makeElement(
        "div",
        "eta-scheduled",
        `${text("scheduledArrival")}: ${arrival.scheduled_arrival}`
      )
    );
  }

  const delay = Number(arrival.delay_mins) || 0;
  const delayBadge = makeElement(
    "span",
    `delay-badge${delay > 0 ? " is-delayed" : ""}`,
    delay > 0 ? text("delayed", { minutes: delay }) : text("onTime")
  );
  etaRow.append(etaCopy, delayBadge);
  card.append(etaRow);

  const bottom = makeElement("div", "card-bottom");
  bottom.append(makeElement("span", "trip-status", statusLabel(arrival.status)));
  if (arrival.is_live) {
    const liveBadge = makeElement("span", "live-badge");
    liveBadge.append(
      makeElement("span", "live-pulse"),
      document.createTextNode(
        text("liveConfirmed", { count: Number(arrival.confirmations) || 0 })
      )
    );
    bottom.append(liveBadge);
  }
  card.append(bottom);

  const checkInButton = makeElement("button", "checkin-button", text("checkIn"));
  checkInButton.type = "button";
  checkInButton.addEventListener("click", () => submitCheckIn(arrival, checkInButton));
  card.append(checkInButton);
  return card;
}

function renderArrivals(arrivals) {
  arrivalList.replaceChildren();
  if (!Array.isArray(arrivals) || arrivals.length === 0) {
    resultsMessage.textContent = text("noArrivals");
    resultsMessage.hidden = false;
    return;
  }

  resultsMessage.hidden = true;
  const fragment = document.createDocumentFragment();
  for (const arrival of arrivals) {
    fragment.append(createArrivalCard(arrival));
  }
  arrivalList.append(fragment);
}

async function loadArrivals() {
  const fromId = fromStopSelect.value;
  const toId = toStopSelect.value;
  const requestNumber = ++arrivalRequestNumber;
  arrivalList.replaceChildren();

  if (!fromId || !toId) {
    resultsMessage.textContent = text("chooseStops");
    resultsMessage.hidden = false;
    setConnectionState(navigator.onLine);
    return;
  }
  if (fromId === toId) {
    resultsMessage.textContent = text("sameStop");
    resultsMessage.hidden = false;
    setConnectionState(navigator.onLine);
    return;
  }

  resultsMessage.textContent = text("loadingArrivals");
  resultsMessage.hidden = false;
  const cachedArrivals = loadCachedArrivals(fromId, toId);
  if (!navigator.onLine && cachedArrivals !== null) {
    renderArrivals(cachedArrivals);
    setConnectionState(false);
    return;
  }

  try {
    const params = new URLSearchParams({
      from_stop_id: fromId,
      to_stop_id: toId
    });
    const response = await fetch(`${API_BASE_URL}/arrivals?${params.toString()}`);
    if (!response.ok) {
      throw new Error(`Arrivals request failed with HTTP ${response.status}.`);
    }
    const arrivals = await response.json();
    if (requestNumber !== arrivalRequestNumber) {
      return;
    }
    if (!Array.isArray(arrivals)) {
      throw new Error("The arrivals response must be a list.");
    }
    saveArrivals(fromId, toId, arrivals);
    renderArrivals(arrivals);
    setConnectionState(true);
  } catch (error) {
    console.error("Could not fetch arrivals:", error);
    if (requestNumber !== arrivalRequestNumber) {
      return;
    }
    if (cachedArrivals !== null) {
      renderArrivals(cachedArrivals);
      showToast(text("offline"));
    } else {
      resultsMessage.textContent = text("arrivalsUnavailable");
      resultsMessage.hidden = false;
      showToast(text("arrivalsUnavailable"), true);
    }
    setConnectionState(false);
  }
}

function getCurrentPosition() {
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation) {
      reject(new Error("Geolocation is not available."));
      return;
    }
    navigator.geolocation.getCurrentPosition(resolve, reject, {
      enableHighAccuracy: true,
      timeout: 10000
    });
  });
}

async function submitCheckIn(arrival, button) {
  const stopId = Number(fromStopSelect.value);
  if (!Number.isInteger(stopId) || stopId <= 0) {
    showToast(text("sameStop"), true);
    return;
  }

  button.disabled = true;
  button.textContent = text("checkingIn");
  try {
    let position;
    try {
      position = await getCurrentPosition();
    } catch (error) {
      console.error("Could not get device location:", error);
      showToast(error && error.code === 1 ? text("gpsDenied") : text("gpsUnavailable"), true);
      return;
    }

    const response = await fetch(`${API_BASE_URL}/checkin`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        trip_id: Number(arrival.trip_id),
        stop_id: stopId,
        user_lat: position.coords.latitude,
        user_lon: position.coords.longitude,
        device_id: DEVICE_ID
      })
    });
    let result;
    try {
      result = await response.json();
    } catch (error) {
      throw new Error(`Check-in response was not valid JSON (HTTP ${response.status}).`);
    }

    const responseBody = result && typeof result === "object" ? result : {};
    const checkInResult =
      responseBody.detail && typeof responseBody.detail === "object"
        ? responseBody.detail
        : responseBody;
    if (checkInResult.error === "Outside 300m geofence") {
      showToast(text("outsideGeofence"), true);
      return;
    }
    if (!response.ok || !checkInResult.success) {
      throw new Error(
        checkInResult.error || `Check-in failed with HTTP ${response.status}.`
      );
    }
    showToast(text("checkInSuccess"));
    await loadArrivals();
  } catch (error) {
    console.error("Could not submit check-in:", error);
    showToast(text("checkInFailed"), true);
  } finally {
    button.disabled = false;
    button.textContent = text("checkIn");
  }
}

function setLanguage(language) {
  currentLanguage = language;
  document.documentElement.lang = language;
  document.querySelectorAll("[data-i18n]").forEach((element) => {
    const key = element.dataset.i18n;
    if (translations[language][key]) {
      element.textContent = text(key);
    }
  });
  document.querySelectorAll("[data-i18n-aria-label]").forEach((element) => {
    const key = element.dataset.i18nAriaLabel;
    if (translations[language][key]) {
      element.setAttribute("aria-label", text(key));
    }
  });
  languageToggle.setAttribute("aria-label", text("switchLanguage"));
  document.querySelector("#swap-stops").setAttribute("aria-label", text("swapStops"));
  document.querySelector("#swap-stops").title = text("swapStops");
  renderStopOptions();
  if (arrivalList.childElementCount > 0) {
    loadArrivals();
  } else if (!fromStopSelect.value || !toStopSelect.value) {
    resultsMessage.textContent = text("chooseStops");
  }
  setConnectionState(navigator.onLine);
}

document.querySelector("#swap-stops").addEventListener("click", () => {
  const fromValue = fromStopSelect.value;
  fromStopSelect.value = toStopSelect.value;
  toStopSelect.value = fromValue;
  loadArrivals();
});

fromStopSelect.addEventListener("change", loadArrivals);
toStopSelect.addEventListener("change", loadArrivals);
languageToggle.addEventListener("click", () => {
  setLanguage(currentLanguage === "en" ? "ml" : "en");
});

window.addEventListener("online", () => {
  setConnectionState(true);
  showToast(text("online"));
  fetchStops();
  loadArrivals();
});

window.addEventListener("offline", () => {
  setConnectionState(false);
  showToast(text("offline"));
  loadArrivals();
});

async function initialize() {
  const hasCachedStops = loadCachedStops();
  if (!hasCachedStops) {
    resultsMessage.textContent = text("loadingStops");
  }
  setConnectionState(navigator.onLine);

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("./sw.js").catch((error) => {
      console.error("Service worker registration failed:", error);
    });
  }

  await fetchStops();
  if (fromStopSelect.value && toStopSelect.value) {
    loadArrivals();
  }
}

initialize();
