const API_BASE_URL = "https://kerala-transit-live.onrender.com"; // Replace this with your Koyeb cloud URL when deployed.

const STOPS_STORAGE_KEY = "kerala_transit_stops";
const ARRIVALS_STORAGE_PREFIX = "kerala_transit_arrivals_";
const DEVICE_ID_STORAGE_KEY = "kerala_transit_device_id";
const TRAIN_SEARCH_RADIUS_KM = 50;
const BUS_SEARCH_RADIUS_KM = 10;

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
    appName: "Saathi Transit",
    homeLabel: "Saathi Transit home",
    journeySearch: "Journey search",
    tagline: "Every Bus. Every Train. Live & Local.",
    eyebrow: "SAATHI • EVERY JOURNEY, TOGETHER.",
    pageTitle: "Where are you headed?",
    introCopy: "Find your next bus or train across Kerala.",
    fromLabel: "From Stop (പുറപ്പെടുന്ന സ്ഥലം)",
    toLabel: "To Stop (എത്തിച്ചേരുന്ന സ്ഥലം)",
    selectStop: "Choose a stop",
    resultsEyebrow: "UP NEXT",
    resultsTitle: "Live arrivals",
    arrivalListLabel: "Arrivals with live running status",
    modeSelector: "Transit mode",
    fullDayTimetable: "Show Full Day Timetable (മുഴുവൻ സമയക്രമം)",
    autoRefreshing: "Auto-updating every 60s",
    catchableBuffer: "Catchable • {minutes} min buffer",
    tooTight: "Too tight",
    earlierToday: "Earlier today",
    hiddenEarlierDepartures: "{count} earlier departures hidden (need {minutes} min to reach stop). Toggle Full Day Timetable to view all.",
    walkTravel: "Walk {minutes} min",
    rideTravel: "Auto/Ride {minutes} min",
    reachabilityMeters: "{distance} m",
    reachabilityKilometers: "{distance} km",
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
    trainNumberBadge: "Train No. {number}",
    tripCompletedForToday: "Trip completed for today",
    scheduledTime: "Scheduled time",
    scheduledArrival: "Scheduled",
    scheduleHeading: "Schedule & Catchability",
    onTime: "On Time",
    lateBy: "Late by {minutes} min",
    earlyBy: "Early by {minutes} min",
    delayUnavailable: "Live delay unavailable",
    runningStatusHeading: "Live Running Status",
    routeStopsTimes: "Route Stops & Times",
    timelinePassed: "✓ Passed {time}",
    timelineNext: "● Next {time}",
    timelineUpcoming: "○ {time}",
    timelineScheduled: "Scheduled {time}",
    timelineUnavailable: "Route times are unavailable.",
    liveLocationUnavailable: "Live check-in recorded • Location unavailable",
    liveVerified: "Live (Verified Driver)",
    liveCommuter: "Live (Commuter)",
    liveLoko: "Live (Loko)",
    scheduledTimetableStatus: "Scheduled Timetable",
    lastCrossed: "Last crossed: {stop} at {time} ({distance})",
    stopsAwayOne: "1 stop away",
    stopsAwayOther: "{count} stops away",
    alreadyPassed: "already passed",
    scheduledNoCheckin: "Awaiting live driver/commuter check-in • Tap button to report live position",
    catchabilityUnavailable: "Catchability unavailable",
    ntesLiveStatus: "NTES Live Status ↗",
    checkIn: "I'm on this bus / Just saw it",
    checkInTrain: "I'm on this train / Just saw it",
    checkingIn: "Sending check-in…",
    checkInSuccess: "Thanks! Your check-in was recorded.",
    outsideGeofence: "You appear to be outside the 300m stop area.",
    gpsDenied: "Location permission was denied. Allow GPS access to check in.",
    gpsUnavailable: "Your location could not be read. Check GPS and try again.",
    checkInFailed: "Check-in failed. Please try again.",
    switchLanguage: "Switch to Malayalam",
    shareApp: "Share",
    shareMessage: "Discover Saathi Transit — Every Bus. Every Train. Live & Local.",
    shareCopied: "Saathi Transit link copied.",
    shareFailed: "Could not share the Saathi Transit link.",
    swapStops: "Swap stops",
    modePrivate: "Private",
    modeRail: "Rail",
    modeFerry: "Ferry",
    stopsCacheFailed: "Stops loaded, but could not be saved for offline use.",
    searchStops: "Search stops…",
    clearSearch: "Clear stop search",
    nearMe: "Near Me",
    locatingStops: "Finding nearby stops…",
    nearbyStopsFound: "Showing nearby stops, nearest first.",
    nearMePermissionDenied: "Location permission was denied. Allow GPS access to find nearby stops.",
    nearMeUnavailable: "GPS is busy or unavailable. Check your location settings and try again.",
    nearMeTimeout: "Location lookup timed out. Please try again.",
    nearMeUnsupported: "Location is not available in this browser.",
    nearMeNoStops: "No stops with valid location data are available nearby.",
    timetableStopTime: "Arrival / departure at this stop",
    timetableDestination: "Final destination: {destination}",
    distanceMeters: "{distance} m away",
    distanceKilometers: "{distance} km away",
    voiceSearch: "Search by voice",
    voicePermissionDenied: "Microphone permission was denied. Allow access in your browser settings.",
    voiceNoSpeech: "No speech was detected. Please try again.",
    voiceNetworkError: "Voice search needs a network connection. Check your connection and try again.",
    voiceError: "Voice search could not start. Please try again."
  },
  ml: {
    appName: "സാഥി ട്രാൻസിറ്റ്",
    homeLabel: "സാഥി ട്രാൻസിറ്റ് ഹോം",
    journeySearch: "യാത്ര തിരയുക",
    tagline: "എല്ലാ ബസ്സും ട്രെയിനും — തത്സമയ വിവരങ്ങൾ.",
    eyebrow: "സാഥി • എല്ലാ യാത്രകളിലും ഒപ്പം",
    pageTitle: "എങ്ങോട്ടാണ് യാത്ര?",
    introCopy: "കേരളത്തിലുടനീളമുള്ള ബസ്, ട്രെയിൻ വിവരങ്ങൾ കണ്ടെത്തൂ.",
    fromLabel: "From Stop (പുറപ്പെടുന്ന സ്ഥലം)",
    toLabel: "To Stop (എത്തിച്ചേരുന്ന സ്ഥലം)",
    selectStop: "സ്റ്റോപ്പ് തിരഞ്ഞെടുക്കുക",
    resultsEyebrow: "അടുത്തത്",
    resultsTitle: "തത്സമയ വരവുകൾ",
    arrivalListLabel: "തത്സമയ ഓട്ടനിലയോടെയുള്ള വരവുകൾ",
    modeSelector: "യാത്രാ മാർഗം",
    fullDayTimetable: "Show Full Day Timetable (മുഴുവൻ സമയക്രമം)",
    autoRefreshing: "ഓരോ 60 സെക്കൻഡിലും പുതുക്കുന്നു",
    catchableBuffer: "എത്തിച്ചേരാം • {minutes} മിനിറ്റ് സമയം",
    tooTight: "സമയം മതിയാകില്ല",
    earlierToday: "ഇന്ന് നേരത്തേ",
    hiddenEarlierDepartures: "{count} നേരത്തെയുള്ള സർവീസുകൾ മറച്ചു (സ്റ്റോപ്പിലെത്താൻ {minutes} മിനിറ്റ് വേണം). കാണാൻ മുഴുവൻ സമയക്രമം ഓണാക്കുക.",
    walkTravel: "നടന്ന് {minutes} മിനിറ്റ്",
    rideTravel: "ഓട്ടോ/വാഹനത്തിൽ {minutes} മിനിറ്റ്",
    reachabilityMeters: "{distance} മീ.",
    reachabilityKilometers: "{distance} കി.മീ.",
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
    trainNumberBadge: "ട്രെയിൻ നമ്പർ {number}",
    tripCompletedForToday: "ഇന്നത്തെ യാത്ര പൂർത്തിയായി",
    scheduledTime: "ഷെഡ്യൂൾ സമയം",
    scheduledArrival: "ഷെഡ്യൂൾ",
    scheduleHeading: "സമയക്രമവും എത്തിച്ചേരൽ സാധ്യതയും",
    onTime: "കൃത്യസമയം",
    lateBy: "{minutes} മിനിറ്റ് വൈകി",
    earlyBy: "{minutes} മിനിറ്റ് നേരത്തെ",
    delayUnavailable: "തത്സമയ വൈകൽ ലഭ്യമല്ല",
    runningStatusHeading: "തത്സമയ ഓട്ടനില",
    routeStopsTimes: "റൂട്ട് സ്റ്റോപ്പുകളും സമയവും",
    timelinePassed: "✓ കടന്നു {time}",
    timelineNext: "● അടുത്തത് {time}",
    timelineUpcoming: "○ {time}",
    timelineScheduled: "ഷെഡ്യൂൾ {time}",
    timelineUnavailable: "റൂട്ട് സമയങ്ങൾ ലഭ്യമല്ല.",
    liveLocationUnavailable: "തത്സമയ ചെക്ക്-ഇൻ രേഖപ്പെടുത്തി • സ്ഥലം ലഭ്യമല്ല",
    liveVerified: "തത്സമയം (സ്ഥിരീകരിച്ച ഡ്രൈവർ)",
    liveCommuter: "തത്സമയം (യാത്രക്കാരൻ)",
    liveLoko: "തത്സമയം (Loko)",
    scheduledTimetableStatus: "ഷെഡ്യൂൾ സമയക്രമം",
    lastCrossed: "അവസാനം കടന്നത്: {stop} • {time} ({distance})",
    stopsAwayOne: "1 സ്റ്റോപ്പ് അകലെ",
    stopsAwayOther: "{count} സ്റ്റോപ്പുകൾ അകലെ",
    alreadyPassed: "ഇതിനകം കടന്നുപോയി",
    scheduledNoCheckin: "ഡ്രൈവർ/യാത്രക്കാരുടെ തത്സമയ ചെക്ക്-ഇൻ കാത്തിരിക്കുന്നു • തത്സമയ സ്ഥാനം അറിയിക്കാൻ ബട്ടൺ അമർത്തുക",
    catchabilityUnavailable: "എത്തിച്ചേരാനുള്ള സമയം ലഭ്യമല്ല",
    ntesLiveStatus: "NTES Live Status ↗",
    checkIn: "ഞാൻ ഈ ബസിലുണ്ട് / ഇപ്പോൾ കണ്ടു",
    checkInTrain: "ഞാൻ ഈ ട്രെയിനിലുണ്ട് / ഇപ്പോൾ കണ്ടു",
    checkingIn: "ചെക്ക്-ഇൻ അയക്കുന്നു…",
    checkInSuccess: "നന്ദി! നിങ്ങളുടെ ചെക്ക്-ഇൻ രേഖപ്പെടുത്തി.",
    outsideGeofence: "സ്റ്റോപ്പിൽ നിന്ന് 300 മീറ്ററിനുള്ളിലല്ലെന്ന് തോന്നുന്നു.",
    gpsDenied: "ലൊക്കേഷൻ അനുമതി നിരസിച്ചു. ചെക്ക്-ഇൻ ചെയ്യാൻ GPS അനുവദിക്കുക.",
    gpsUnavailable: "ലൊക്കേഷൻ ലഭിച്ചില്ല. GPS പരിശോധിച്ച് വീണ്ടും ശ്രമിക്കുക.",
    checkInFailed: "ചെക്ക്-ഇൻ പരാജയപ്പെട്ടു. വീണ്ടും ശ്രമിക്കുക.",
    switchLanguage: "Switch to English",
    shareApp: "പങ്കിടുക",
    shareMessage: "സാഥി ട്രാൻസിറ്റ് — എല്ലാ ബസ്സും ട്രെയിനും — തത്സമയ വിവരങ്ങൾ.",
    shareCopied: "സാഥി ട്രാൻസിറ്റ് ലിങ്ക് പകർത്തി.",
    shareFailed: "സാഥി ട്രാൻസിറ്റ് ലിങ്ക് പങ്കിടാനായില്ല.",
    swapStops: "സ്റ്റോപ്പുകൾ മാറ്റുക",
    modePrivate: "സ്വകാര്യ ബസ്",
    modeRail: "റെയിൽ",
    modeFerry: "ഫെറി",
    stopsCacheFailed: "സ്റ്റോപ്പുകൾ ലോഡ് ചെയ്തു, പക്ഷേ ഓഫ്‌ലൈനായി സംരക്ഷിക്കാനായില്ല.",
    searchStops: "സ്റ്റോപ്പുകൾ തിരയുക…",
    clearSearch: "സ്റ്റോപ്പ് തിരയൽ മായ്ക്കുക",
    nearMe: "സമീപമുള്ളവ",
    locatingStops: "സമീപമുള്ള സ്റ്റോപ്പുകൾ കണ്ടെത്തുന്നു…",
    nearbyStopsFound: "ഏറ്റവും അടുത്തുള്ള സ്റ്റോപ്പുകൾ ആദ്യം കാണിക്കുന്നു.",
    nearMePermissionDenied: "ലൊക്കേഷൻ അനുമതി ലഭിച്ചില്ല. സമീപ സ്റ്റോപ്പുകൾക്കായി GPS അനുവദിക്കുക.",
    nearMeUnavailable: "GPS തിരക്കിലാണ് അല്ലെങ്കിൽ ലഭ്യമല്ല. ലൊക്കേഷൻ ക്രമീകരണം പരിശോധിച്ച് വീണ്ടും ശ്രമിക്കുക.",
    nearMeTimeout: "ലൊക്കേഷൻ കണ്ടെത്താൻ സമയപരിധി കഴിഞ്ഞു. വീണ്ടും ശ്രമിക്കുക.",
    nearMeUnsupported: "ഈ ബ്രൗസറിൽ ലൊക്കേഷൻ ലഭ്യമല്ല.",
    nearMeNoStops: "സമീപ സ്റ്റോപ്പുകൾക്ക് സാധുവായ ലൊക്കേഷൻ വിവരങ്ങൾ ലഭ്യമല്ല.",
    timetableStopTime: "ഈ സ്റ്റേഷനിലെ വരവ് / പുറപ്പെടൽ",
    timetableDestination: "അവസാന ലക്ഷ്യസ്ഥാനം: {destination}",
    distanceMeters: "{distance} മീറ്റർ അകലെ",
    distanceKilometers: "{distance} കി.മീ. അകലെ",
    voiceSearch: "ശബ്ദം ഉപയോഗിച്ച് തിരയുക",
    voicePermissionDenied: "മൈക്രോഫോൺ അനുമതി ലഭിച്ചില്ല. ബ്രൗസർ ക്രമീകരണങ്ങളിൽ അനുമതി നൽകുക.",
    voiceNoSpeech: "ശബ്ദം കേൾക്കാനായില്ല. വീണ്ടും ശ്രമിക്കുക.",
    voiceNetworkError: "ശബ്ദ തിരയലിന് ഇന്റർനെറ്റ് ബന്ധം ആവശ്യമാണ്. ബന്ധം പരിശോധിച്ച് വീണ്ടും ശ്രമിക്കുക.",
    voiceError: "ശബ്ദ തിരയൽ ആരംഭിക്കാനായില്ല. വീണ്ടും ശ്രമിക്കുക."
  }
};

const fromStopSelect = document.querySelector("#from-stop");
const toStopSelect = document.querySelector("#to-stop");
const arrivalList = document.querySelector("#arrival-list");
const resultsMessage = document.querySelector("#results-message");
const connectionIndicator = document.querySelector("#connection-indicator");
const toast = document.querySelector("#toast");
const languageToggle = document.querySelector("#language-toggle");
const shareButton = document.querySelector("#share-app");
const fullDayToggle = document.querySelector("#full-day-toggle");
const catchabilityMessage = document.querySelector("#catchability-message");
const autoRefreshIndicator = document.querySelector("#auto-refresh-indicator");
const modeSelector = document.querySelector("#mode-selector");
let currentLanguage = "en";
let activeMode = "bus";
let availableStops = [];
let searchableStops = [];
let arrivalRequestNumber = 0;
let toastTimeout;
let userTravelMins = null;
let userNearestStopId = null;
let includePastToday = false;
let autoRefreshTimer = null;
let nearbyRequestNumber = 0;
const stopSearchFields = [
  {
    select: fromStopSelect,
    input: document.querySelector("#from-stop-search"),
    clearButton: document.querySelector("#from-stop-search").parentElement.querySelector(".stop-search-clear"),
    voiceButton: document.querySelector("#from-stop-search").parentElement.querySelector(".voice-search-button"),
    options: document.querySelector("#from-stop-options"),
    wrapper: document.querySelector("#from-stop-search").parentElement,
    nearButton: document.querySelector("#near-me"),
    nearMeActive: false,
    nearbyStops: [],
    matches: [],
    activeIndex: -1
  },
  {
    select: toStopSelect,
    input: document.querySelector("#to-stop-search"),
    clearButton: document.querySelector("#to-stop-search").parentElement.querySelector(".stop-search-clear"),
    voiceButton: document.querySelector("#to-stop-search").parentElement.querySelector(".voice-search-button"),
    options: document.querySelector("#to-stop-options"),
    wrapper: document.querySelector("#to-stop-search").parentElement,
    nearMeActive: false,
    nearbyStops: [],
    matches: [],
    activeIndex: -1
  }
];
const fromStopSearchField = stopSearchFields.find(
  (field) => field.select === fromStopSelect
);

function text(key, values = {}) {
  const template = translations[currentLanguage][key] || translations.en[key] || key;
  return template.replace(/\{(\w+)\}/g, (match, name) =>
    Object.prototype.hasOwnProperty.call(values, name) ? values[name] : match
  );
}

function showToast(message, isError = false, duration = 4200) {
  window.clearTimeout(toastTimeout);
  toast.textContent = message;
  toast.classList.toggle("is-error", isError);
  toast.hidden = false;
  toastTimeout = window.setTimeout(() => {
    toast.hidden = true;
  }, duration);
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

function normalizeStopQuery(value) {
  return String(value || "")
    .normalize("NFC")
    .trim()
    .replace(/\s+/g, " ")
    .toLocaleLowerCase();
}

function calculateDistanceMeters(lat1, lon1, lat2, lon2) {
  const toRadians = (degrees) => (degrees * Math.PI) / 180;
  const lat1Radians = toRadians(lat1);
  const lat2Radians = toRadians(lat2);
  const latitudeDelta = toRadians(lat2 - lat1);
  const longitudeDelta = toRadians(lon2 - lon1);
  const haversine =
    Math.sin(latitudeDelta / 2) ** 2 +
    Math.cos(lat1Radians) *
      Math.cos(lat2Radians) *
      Math.sin(longitudeDelta / 2) ** 2;
  const boundedHaversine = Math.min(1, Math.max(0, haversine));
  return 6371000 * 2 * Math.atan2(
    Math.sqrt(boundedHaversine),
    Math.sqrt(1 - boundedHaversine)
  );
}

function formatNearbyDistance(distanceM) {
  if (distanceM < 1000) {
    return text("distanceMeters", { distance: Math.round(distanceM) });
  }
  return text("distanceKilometers", {
    distance: (distanceM / 1000).toFixed(1)
  });
}

function isStopAllowed(stop) {
  if (activeMode === "bus") {
    return stop.stop_type === "bus_stop";
  }
  if (activeMode === "train") {
    return stop.stop_type === "rail_station";
  }
  return false;
}

function hasActiveRoutes(stop) {
  return stop.has_routes === true || stop.has_routes === 1;
}

function formatReachabilityBadge(entry) {
  const distance = entry.roadKm < 1
    ? text("reachabilityMeters", { distance: Math.round(entry.roadKm * 1000) })
    : text("reachabilityKilometers", {
        distance: entry.roadKm.toFixed(1)
      });
  const travel = text(
    entry.travelMode === "walk" ? "walkTravel" : "rideTravel",
    { minutes: entry.travelMins }
  );
  return `${distance} • ${travel}`;
}

function findNearestStops(userLat, userLon) {
  const radiusKm =
    activeMode === "train" ? TRAIN_SEARCH_RADIUS_KM : BUS_SEARCH_RADIUS_KM;
  const nearby = [];
  for (const stop of availableStops) {
    if (!isStopAllowed(stop)) {
      continue;
    }
    if (stop.lat === null || stop.lat === "" || stop.lon === null || stop.lon === "") {
      continue;
    }
    const lat = Number(stop.lat);
    const lon = Number(stop.lon);
    if (
      !Number.isFinite(lat) ||
      !Number.isFinite(lon) ||
      lat < -90 ||
      lat > 90 ||
      lon < -180 ||
      lon > 180
    ) {
      continue;
    }

    const haversineKm = calculateDistanceMeters(userLat, userLon, lat, lon) / 1000;
    if (haversineKm > radiusKm) {
      continue;
    }
    const roadKm = haversineKm * 1.25;
    const walking = roadKm <= 1.5;
    const travelMins = Math.max(
      walking ? 1 : 2,
      Math.ceil((roadKm / (walking ? 4.5 : 25)) * 60)
    );
    const distanceM = roadKm * 1000;
    const entry = {
      stop,
      distanceM,
      haversineKm,
      roadKm,
      travelMins,
      travelMode: walking ? "walk" : "ride"
    };
    nearby.push(entry);
  }
  return nearby.sort((left, right) => left.distanceM - right.distanceM);
}

function findStopMatches(query) {
  const normalizedQuery = normalizeStopQuery(query);
  if (!normalizedQuery) {
    return searchableStops
      .filter(
        (entry) =>
          isStopAllowed(entry.stop)
      )
      .sort(
        (left, right) =>
          Number(hasActiveRoutes(right.stop)) -
            Number(hasActiveRoutes(left.stop)) ||
          left.sortName.localeCompare(right.sortName)
      )
      .slice(0, 8)
      .map((entry) => entry.stop);
  }

  const topMatches = [];
  for (const entry of searchableStops) {
    if (!isStopAllowed(entry.stop)) {
      continue;
    }
    const exact = entry.names.some((name) => name === normalizedQuery);
    const startsWith = entry.names.some((name) => name.startsWith(normalizedQuery));
    const contains = entry.names.some((name) => name.includes(normalizedQuery));
    const rank = exact ? 0 : startsWith ? 1 : contains ? 2 : Number.POSITIVE_INFINITY;
    if (!Number.isFinite(rank)) {
      continue;
    }

    const match = { stop: entry.stop, sortName: entry.sortName, rank };
    let index = 0;
    while (index < topMatches.length) {
      const current = topMatches[index];
      const routePriority =
        Number(hasActiveRoutes(current.stop)) -
        Number(hasActiveRoutes(match.stop));
      const matchPriority =
        current.rank - match.rank ||
        current.sortName.localeCompare(match.sortName);
      if (routePriority < 0 || (routePriority === 0 && matchPriority > 0)) {
        break;
      }
      index += 1;
    }
    topMatches.splice(index, 0, match);
  }
  return topMatches.map((match) => match.stop);
}

function updateSearchClearButton(field) {
  field.clearButton.disabled = field.input.value.length === 0;
}

function closeStopSearch(field) {
  field.options.hidden = true;
  field.input.setAttribute("aria-expanded", "false");
  field.input.removeAttribute("aria-activedescendant");
  field.activeIndex = -1;
}

function openDropdown(field) {
  renderStopSearch(field);
}

function renderStopSearch(field) {
  const normalizedQuery = normalizeStopQuery(field.input.value);
  const options = field.nearMeActive
    ? field.nearbyStops
        .filter((entry) => {
          if (!isStopAllowed(entry.stop)) {
            return false;
          }
          if (!normalizedQuery) {
            return true;
          }
          return [entry.stop.name_en, entry.stop.name_ml, entry.stop.stop_code]
            .filter(Boolean)
            .some((name) =>
              normalizeStopQuery(name).includes(normalizedQuery)
            );
        })
    : findStopMatches(field.input.value).map((stop) => ({
        stop,
        distanceM: null
      }));
  field.matches = options.map((entry) => entry.stop);
  field.activeIndex = -1;
  field.options.replaceChildren();

  for (const entry of options) {
    const { stop, distanceM } = entry;
    const option = document.createElement("button");
    option.type = "button";
    option.id = `${field.input.id}-option-${stop.stop_id}`;
    option.className = "stop-search-option";
    option.setAttribute("role", "option");
    option.setAttribute("aria-selected", "false");
    const primaryName = getStopName(stop);
    const secondaryName =
      currentLanguage === "ml" ? stop.name_en : stop.name_ml;
    const metadata = [secondaryName, stop.district]
      .filter((value) => value && value !== primaryName)
      .join(" · ");
    const routeLabel = hasActiveRoutes(stop) ? "Live Routes" : "";
    const distanceLabel = distanceM === null
      ? ""
      : entry.travelMins === undefined
        ? formatNearbyDistance(distanceM)
        : formatReachabilityBadge(entry);
    option.setAttribute(
      "aria-label",
      [primaryName, metadata, routeLabel, distanceLabel]
        .filter(Boolean)
        .join(", ")
    );
    option.append(makeElement("span", "", primaryName));
    if (metadata) {
      option.append(makeElement("span", "stop-search-option-secondary", metadata));
    }
    if (routeLabel) {
      option.append(
        makeElement("span", "stop-search-route-badge", `● ${routeLabel}`)
      );
    }
    if (distanceLabel) {
      option.append(makeElement("span", "stop-search-distance", distanceLabel));
    }

    option.addEventListener("pointerdown", (event) => event.preventDefault());
    option.addEventListener("click", () => selectStop(field, stop));
    field.options.append(option);
  }

  const hasOptions = field.matches.length > 0;
  field.options.hidden = !hasOptions;
  field.input.setAttribute("aria-expanded", String(hasOptions));
  updateSearchClearButton(field);
}

function selectStop(field, stop) {
  field.select.value = String(stop.stop_id);
  field.input.value = getStopName(stop);
  if (field === fromStopSearchField) {
    const nearbyEntry = field.nearbyStops.find(
      (entry) => String(entry.stop.stop_id) === String(stop.stop_id)
    );
    if (nearbyEntry) {
      userNearestStopId = String(stop.stop_id);
      userTravelMins = nearbyEntry.travelMins;
    } else {
      clearReachability();
    }
  }
  closeStopSearch(field);
  field.input.blur();
  updateSearchClearButton(field);
  field.select.dispatchEvent(new Event("change", { bubbles: true }));
}

function syncStopSearchInputs() {
  for (const field of stopSearchFields) {
    const selectedStop = availableStops.find(
      (stop) => String(stop.stop_id) === field.select.value
    );
    if (selectedStop) {
      field.input.value = getStopName(selectedStop);
    } else if (field.select.value) {
      field.select.value = "";
    }
    updateSearchClearButton(field);
    if (!field.options.hidden) {
      renderStopSearch(field);
    }
  }
}

function setActiveSearchOption(field, index) {
  if (!field.matches.length) {
    return;
  }
  field.activeIndex = (index + field.matches.length) % field.matches.length;
  const activeStop = field.matches[field.activeIndex];
  const activeId = `${field.input.id}-option-${activeStop.stop_id}`;
  field.options.querySelectorAll('[role="option"]').forEach((option, optionIndex) => {
    option.setAttribute("aria-selected", String(optionIndex === field.activeIndex));
  });
  field.input.setAttribute("aria-activedescendant", activeId);
  const activeOption = Array.from(field.options.children).find(
    (option) => option.id === activeId
  );
  if (activeOption) {
    activeOption.scrollIntoView({ block: "nearest" });
  }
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
  syncStopSearchInputs();
}

function setStops(payload) {
  availableStops = normalizeStops(payload);
  searchableStops = availableStops.map((stop) => ({
    stop,
    names: [stop.name_en, stop.name_ml, stop.stop_code]
      .filter(Boolean)
      .map(normalizeStopQuery),
    sortName: normalizeStopQuery(stop.name_en || stop.name_ml)
  }));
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

function arrivalsStorageKey(fromId, toId, mode, includePast) {
  return `${ARRIVALS_STORAGE_PREFIX}${fromId}_${toId}_${mode}_${includePast ? "full" : "current"}`;
}

function saveArrivals(fromId, toId, mode, includePast, arrivals) {
  const key = arrivalsStorageKey(fromId, toId, mode, includePast);
  try {
    window.localStorage.setItem(key, JSON.stringify(arrivals));
  } catch (error) {
    console.error("Could not cache arrival results:", error);
  }
}

function loadCachedArrivals(fromId, toId, mode, includePast) {
  const key = arrivalsStorageKey(fromId, toId, mode, includePast);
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

function routeBadgeLabel(arrival) {
  const mode = String(arrival.mode || "").toLowerCase();
  const routeNumber = String(arrival.route_number || "");
  if (mode === "rail") {
    const trainNumber = routeNumber
      .replace(/^RAIL-/i, "")
      .replace(/-\d+$/, "");
    return text("trainNumberBadge", { number: trainNumber || routeNumber });
  }
  return routeNumber || "—";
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

function checkInLabel(arrival) {
  const label = String(arrival.mode).toLowerCase() === "rail"
    ? "checkInTrain"
    : "checkIn";
  return text(label);
}

function isTripCompleted(arrival) {
  if (arrival.trip_state === "completed") {
    return true;
  }
  const stops = Array.isArray(arrival.stop_timeline)
    ? arrival.stop_timeline
    : [];
  return stops.length > 0 && stops[stops.length - 1].passed === true;
}

function createStopTimeline(arrival) {
  const details = makeElement("details", "stop-timeline");
  const summary = makeElement(
    "summary",
    "stop-timeline-toggle",
    text("routeStopsTimes")
  );
  const list = makeElement("ol", "stop-timeline-list");
  const stops = Array.isArray(arrival.stop_timeline)
    ? arrival.stop_timeline
    : [];
  let nextStopPending = true;

  if (stops.length === 0) {
    const emptyItem = makeElement(
      "li",
      "stop-timeline-empty",
      text("timelineUnavailable")
    );
    list.append(emptyItem);
  } else {
    for (let index = 0; index < stops.length; index += 1) {
      const stop = stops[index];
      const passed = stop.passed === true;
      const isNext = !passed && nextStopPending;
      if (isNext) {
        nextStopPending = false;
      }
      const status = passed ? "passed" : isNext ? "next" : "upcoming";
      const stopName =
        currentLanguage === "ml"
          ? stop.stop_name_ml || stop.stop_name_en
          : stop.stop_name_en || stop.stop_name_ml;
      const time = stop.estimated_time || stop.scheduled_time || "—";
      let statusText =
        currentLanguage === "ml"
          ? stop.status_text_ml || stop.status_text
          : stop.status_text || stop.status_text_ml;
      if (
        index === 0 &&
        passed &&
        /^\s*(?:✓\s*)?Passed\b/i.test(String(statusText || ""))
      ) {
        statusText = "";
      }
      if (!statusText && index === 0) {
        statusText =
          currentLanguage === "ml"
            ? `${stopName}-ൽ നിന്ന് ${time}-ന് ${passed ? "പുറപ്പെട്ടു" : "പുറപ്പെടും"}`
            : `${passed ? "Started" : "Starts"} from ${stopName} at ${time}`;
      } else if (!statusText && index === stops.length - 1) {
        statusText =
          currentLanguage === "ml"
            ? passed
              ? `${stopName}-ൽ ${time}-ന് എത്തിച്ചേർന്നു`
              : `എത്തിച്ചേരുന്ന സമയം ${time}`
            : passed
              ? `Arrived at ${stopName} at ${time}`
              : `ETA ${time}`;
      } else if (!statusText) {
        statusText =
          currentLanguage === "ml"
            ? passed
              ? `${stopName} ${time}-ന് കടന്നു`
              : `എത്തിച്ചേരുന്ന സമയം ${time}`
            : passed
              ? `Passed ${stopName} at ${time}`
              : `ETA ${time}`;
      }
      const item = makeElement("li", `stop-timeline-item is-${status}`);
      item.append(makeElement("span", "stop-timeline-marker"));

      const stopDetails = makeElement("div", "stop-timeline-details");
      stopDetails.append(makeElement("span", "stop-timeline-name", stopName || ""));
      stopDetails.append(
        makeElement(
          "span",
          "stop-timeline-time",
          statusText ||
            text(
              passed
                ? "timelinePassed"
                : isNext
                  ? "timelineNext"
                  : "timelineUpcoming",
              { time }
            )
        )
      );
      if (
        stop.scheduled_time &&
        stop.estimated_time &&
        stop.scheduled_time !== stop.estimated_time
      ) {
        stopDetails.append(
          makeElement(
            "span",
            "stop-timeline-scheduled",
            text("timelineScheduled", { time: stop.scheduled_time })
          )
        );
      }
      item.append(stopDetails);
      list.append(item);
    }
  }

  details.append(summary, list);
  return details;
}

function createRunningStatusPanel(arrival) {
  const panel = makeElement("section", "running-status-panel");
  panel.setAttribute("aria-label", text("runningStatusHeading"));
  panel.append(makeElement("h4", "running-status-heading", text("runningStatusHeading")));

  const source = [
    "verified_driver",
    "crowd_checkin",
    "loko_feed",
    "scheduled"
  ].includes(
    arrival.status_source
  )
    ? arrival.status_source
    : arrival.is_live
      ? "crowd_checkin"
      : "scheduled";
  const sourceLabels = {
    verified_driver: "liveVerified",
    crowd_checkin: "liveCommuter",
    loko_feed: "liveLoko",
    scheduled: "scheduledTimetableStatus"
  };
  const statusPill = makeElement(
    "div",
    `running-status-pill is-${source}`
  );
  const indicator = makeElement(
    "span",
    "running-status-indicator",
    source === "scheduled" ? "◷" : "●"
  );
  indicator.setAttribute("aria-hidden", "true");
  statusPill.append(
    indicator,
    makeElement("span", "", text(sourceLabels[source]))
  );
  panel.append(statusPill);
  const isCompleted = isTripCompleted(arrival);

  const progressHeadline =
    currentLanguage === "ml"
      ? arrival.progress_headline_ml || arrival.progress_headline
      : arrival.progress_headline || arrival.progress_headline_ml;
  if (progressHeadline) {
    panel.append(
      makeElement("p", "progress-headline", progressHeadline)
    );
  }

  const location = makeElement("p", "running-location");
  if (source === "scheduled" && !isCompleted) {
    location.textContent = text("scheduledNoCheckin");
  } else if (source !== "scheduled" && !progressHeadline) {
    const stopName =
      currentLanguage === "ml"
        ? arrival.last_crossed_stop_name_ml ||
          arrival.last_crossed_stop_name
        : arrival.last_crossed_stop_name ||
          arrival.last_crossed_stop_name_ml;
    if (stopName && arrival.last_crossed_time) {
      const stopsAway =
        arrival.stops_away === null || arrival.stops_away === undefined
          ? text("alreadyPassed")
          : Number(arrival.stops_away) === 1
            ? text("stopsAwayOne")
            : text("stopsAwayOther", { count: arrival.stops_away });
      location.textContent = text("lastCrossed", {
        stop: stopName,
        time: arrival.last_crossed_time,
        distance: stopsAway
      });
    } else {
      location.textContent = text("liveLocationUnavailable");
    }
  }
  if (location.textContent) {
    panel.append(location);
  }

  const rawDelay = arrival.delay_minutes ?? arrival.delay_mins;
  const delay = Number(rawDelay);
  const hasLiveDelay =
    source !== "scheduled" &&
    rawDelay !== null &&
    rawDelay !== undefined &&
    Number.isFinite(delay);
  let punctualityText = text("delayUnavailable");
  let punctualityClass = "is-unavailable";
  if (hasLiveDelay) {
    const delayMinutes = Math.trunc(delay);
    punctualityText = text("onTime");
    punctualityClass = "is-on-time";
    if (delayMinutes > 0) {
      punctualityText = text("lateBy", { minutes: delayMinutes });
      punctualityClass = delayMinutes >= 15 ? "is-severely-late" : "is-late";
    } else if (delayMinutes < 0) {
      punctualityText = text("earlyBy", { minutes: Math.abs(delayMinutes) });
      punctualityClass = "is-early";
    }
  }
  panel.append(
    makeElement(
      "span",
      `punctuality-badge ${punctualityClass}`,
      punctualityText
    )
  );
  panel.append(createStopTimeline(arrival));

  if (String(arrival.mode).toLowerCase() === "rail") {
    const ntesLink = makeElement("a", "ntes-link", text("ntesLiveStatus"));
    ntesLink.href = "https://enquiry.indianrail.gov.in/mntes/";
    ntesLink.target = "_blank";
    ntesLink.rel = "noopener noreferrer";
    panel.append(ntesLink);
  }

  return panel;
}

function createArrivalCard(arrival, catchabilityLabel) {
  const card = makeElement("article", "arrival-card");
  const layout = makeElement("div", "arrival-card-layout");
  const schedule = makeElement("section", "arrival-schedule");
  schedule.setAttribute("aria-label", text("scheduleHeading"));
  const topLine = makeElement("div", "card-topline");
  const routeHeading = makeElement("div", "route-heading");
  routeHeading.append(
    makeElement("span", "route-number", routeBadgeLabel(arrival)),
    makeElement(
      "h3",
      "route-title",
      currentLanguage === "ml"
        ? arrival.route_name_ml || arrival.route_name_en || ""
        : arrival.route_name_en || arrival.route_name_ml || ""
    )
  );
  topLine.append(routeHeading, makeElement("span", "mode-badge", modeLabel(arrival.mode)));
  schedule.append(topLine);

  const metadata = makeElement("div", "card-meta");
  if (arrival.vehicle_reg) {
    const vehicle = makeElement("span", "vehicle-reg", arrival.vehicle_reg);
    vehicle.setAttribute("aria-label", arrival.vehicle_reg);
    metadata.append(vehicle);
  }
  if (arrival.full_day_timetable) {
    const destination =
      currentLanguage === "ml"
        ? arrival.final_destination_ml ||
          arrival.final_destination_en ||
          ""
        : arrival.final_destination_en ||
          arrival.final_destination_ml ||
          "";
    if (destination) {
      metadata.append(
        makeElement(
          "span",
          "",
          text("timetableDestination", { destination })
        )
      );
    }
  }
  schedule.append(metadata);
  const catchability = catchabilityLabel || {
    catchable: false,
    text: text("catchabilityUnavailable")
  };
  schedule.append(
    makeElement(
      "span",
      `catchability-badge${catchability.catchable ? " is-catchable" : " is-muted"}`,
      catchability.text
    )
  );

  const etaRow = makeElement("div", "eta-row");
  const etaCopy = makeElement("div", "eta-copy");
  const isCompleted = isTripCompleted(arrival);
  const etaLabel = arrival.full_day_timetable
    ? text("timetableStopTime")
    : arrival.is_live
      ? text("liveEta")
      : text("scheduledTime");
  etaCopy.append(
    makeElement("span", "eta-label", etaLabel),
    makeElement(
      "div",
      "eta-time",
      arrival.full_day_timetable
        ? arrival.scheduled_arrival || "—"
        : arrival.live_eta || arrival.scheduled_arrival || "—"
    )
  );
  if (arrival.full_day_timetable && arrival.scheduled_departure) {
    etaCopy.append(
      makeElement(
        "div",
        "eta-scheduled",
        `${text("scheduledArrival")}: ${arrival.scheduled_arrival} / ${arrival.scheduled_departure}`
      )
    );
  } else if (arrival.is_live && arrival.scheduled_arrival) {
    etaCopy.append(
      makeElement(
        "div",
        "eta-scheduled",
        `${text("scheduledArrival")}: ${arrival.scheduled_arrival}`
      )
    );
  }

  etaRow.append(etaCopy);
  schedule.append(etaRow);

  if (isCompleted) {
    schedule.append(
      makeElement(
        "span",
        "trip-completed-badge",
        text("tripCompletedForToday")
      )
    );
  } else {
    const checkInButton = makeElement(
      "button",
      "checkin-button",
      checkInLabel(arrival)
    );
    checkInButton.type = "button";
    checkInButton.addEventListener("click", () =>
      submitCheckIn(arrival, checkInButton)
    );
    schedule.append(checkInButton);
  }

  layout.append(schedule, createRunningStatusPanel(arrival));
  card.append(layout);
  return card;
}

function minutesUntilArrival(arrival) {
  const time = arrival.is_live
    ? arrival.live_eta
    : arrival.scheduled_arrival || arrival.live_eta;
  const match = /^(\d{1,2}):(\d{2})$/.exec(String(time || ""));
  if (!match) {
    return null;
  }

  const now = new Date();
  const arrivalTime = new Date(now);
  arrivalTime.setHours(Number(match[1]), Number(match[2]), 0, 0);
  let minutes = Math.floor((arrivalTime.getTime() - now.getTime()) / 60000);
  if (
    minutes < -15 &&
    !arrival.is_past_today &&
    arrival.status !== "Departed"
  ) {
    minutes += 24 * 60;
  }
  return minutes;
}

function renderArrivals(arrivals, showPastTrips = false) {
  arrivalList.replaceChildren();
  catchabilityMessage.hidden = true;
  if (!Array.isArray(arrivals) || arrivals.length === 0) {
    resultsMessage.textContent = text("noArrivals");
    resultsMessage.hidden = false;
    return;
  }

  const hasReachability =
    userTravelMins !== null &&
    userNearestStopId === fromStopSelect.value;
  const visibleArrivals = [];
  let hiddenCount = 0;
  for (const arrival of arrivals) {
    const minutesUntil = minutesUntilArrival(arrival);
    let catchability = null;
    if (hasReachability && minutesUntil !== null) {
      const buffer = minutesUntil - userTravelMins;
      if (buffer >= 0) {
        catchability = {
          catchable: true,
          text: text("catchableBuffer", { minutes: buffer })
        };
      } else if (showPastTrips) {
        catchability = {
          catchable: false,
          text:
            arrival.is_past_today || minutesUntil < 0
              ? text("earlierToday")
              : text("tooTight")
        };
      } else {
        hiddenCount += 1;
        continue;
      }
    } else if (
      showPastTrips &&
      (arrival.is_past_today || (minutesUntil !== null && minutesUntil < 0))
    ) {
      catchability = { catchable: false, text: text("earlierToday") };
    }
    visibleArrivals.push({ arrival, catchability });
  }

  if (hiddenCount > 0) {
    catchabilityMessage.textContent = text("hiddenEarlierDepartures", {
      count: hiddenCount,
      minutes: userTravelMins
    });
    catchabilityMessage.hidden = false;
  }

  if (visibleArrivals.length === 0) {
    resultsMessage.hidden = hiddenCount > 0;
    if (hiddenCount === 0) {
      resultsMessage.textContent = text("noArrivals");
    }
    return;
  }

  resultsMessage.hidden = true;
  const fragment = document.createDocumentFragment();
  for (const entry of visibleArrivals) {
    fragment.append(createArrivalCard(entry.arrival, entry.catchability));
  }
  arrivalList.append(fragment);
}

async function loadArrivals(options = {}) {
  const preserveExisting = options.preserveExisting === true;
  const fromId = fromStopSelect.value;
  const toId = toStopSelect.value;
  const requestNumber = ++arrivalRequestNumber;
  if (!preserveExisting) {
    arrivalList.replaceChildren();
    catchabilityMessage.hidden = true;
  }

  const fromOnlyTimetable = Boolean(fromId && !toId && includePastToday);
  if (!fromId || (!toId && !fromOnlyTimetable)) {
    arrivalList.replaceChildren();
    catchabilityMessage.hidden = true;
    resultsMessage.textContent = text("chooseStops");
    resultsMessage.hidden = false;
    setConnectionState(navigator.onLine);
    return;
  }
  if (toId && fromId === toId) {
    arrivalList.replaceChildren();
    catchabilityMessage.hidden = true;
    resultsMessage.textContent = text("sameStop");
    resultsMessage.hidden = false;
    setConnectionState(navigator.onLine);
    return;
  }

  if (!preserveExisting || arrivalList.childElementCount === 0) {
    resultsMessage.textContent = text("loadingArrivals");
    resultsMessage.hidden = false;
  }
  const mode = activeMode;
  const requestIncludePast = fromOnlyTimetable;
  const cachedArrivals = loadCachedArrivals(
    fromId,
    toId || "all",
    mode,
    requestIncludePast
  );
  if (!navigator.onLine && cachedArrivals !== null) {
    renderArrivals(cachedArrivals, fromOnlyTimetable);
    setConnectionState(false);
    return;
  }

  try {
    const params = new URLSearchParams({
      from_stop_id: fromId,
      mode,
      include_past: String(requestIncludePast)
    });
    if (toId) {
      params.set("to_stop_id", toId);
    }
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
    saveArrivals(fromId, toId || "all", mode, requestIncludePast, arrivals);
    renderArrivals(arrivals, fromOnlyTimetable);
    setConnectionState(true);
  } catch (error) {
    console.error("Could not fetch arrivals:", error);
    if (requestNumber !== arrivalRequestNumber) {
      return;
    }
    if (preserveExisting && arrivalList.childElementCount > 0) {
      showToast(text("offline"));
      setConnectionState(false);
      return;
    }
    if (cachedArrivals !== null) {
      renderArrivals(cachedArrivals, fromOnlyTimetable);
      showToast(text("offline"));
    } else {
      resultsMessage.textContent = text("arrivalsUnavailable");
      resultsMessage.hidden = false;
      showToast(text("arrivalsUnavailable"), true);
    }
    setConnectionState(false);
  }
}

function hasValidJourney() {
  return Boolean(
    fromStopSelect.value &&
      ((!toStopSelect.value && includePastToday) ||
        (toStopSelect.value && fromStopSelect.value !== toStopSelect.value))
  );
}

function updateAutoRefreshTimer() {
  if (autoRefreshTimer !== null) {
    window.clearInterval(autoRefreshTimer);
    autoRefreshTimer = null;
  }

  const shouldRefresh =
    hasValidJourney() && document.visibilityState === "visible";
  autoRefreshIndicator.hidden = !shouldRefresh;
  if (shouldRefresh) {
    autoRefreshTimer = window.setInterval(() => {
      if (
        document.visibilityState === "visible" &&
        hasValidJourney()
      ) {
        loadArrivals({ preserveExisting: true });
      }
    }, 60000);
  }
}

function handleStopSelectionChange(select) {
  if (
    select === fromStopSelect &&
    userNearestStopId !== null &&
    String(fromStopSelect.value) !== userNearestStopId
  ) {
    userTravelMins = null;
    userNearestStopId = null;
  }
  updateAutoRefreshTimer();
  loadArrivals();
}

function clearReachability() {
  userTravelMins = null;
  userNearestStopId = null;
}

function clearNearMeFilter(field, reopen = false) {
  field.nearMeActive = false;
  field.nearbyStops = [];
  if (field === fromStopSearchField) {
    clearReachability();
  }
  if (field.nearButton) {
    field.nearButton.setAttribute("aria-pressed", "false");
    field.nearButton.classList.remove("is-active");
  }
  if (reopen) {
    openDropdown(field);
  }
}

function setTransitMode(mode) {
  if (!["bus", "train"].includes(mode) || mode === activeMode) {
    return;
  }

  activeMode = mode;
  nearbyRequestNumber += 1;
  if (fromStopSearchField.nearButton) {
    fromStopSearchField.nearButton.disabled = false;
    fromStopSearchField.nearButton.removeAttribute("aria-busy");
  }
  clearReachability();
  modeSelector.querySelectorAll("[data-mode]").forEach((button) => {
    const isActive = button.dataset.mode === activeMode;
    button.classList.toggle("is-active", isActive);
    button.setAttribute("aria-pressed", String(isActive));
  });

  for (const field of stopSearchFields) {
    clearNearMeFilter(field);
    const selectedStop = availableStops.find(
      (stop) => String(stop.stop_id) === field.select.value
    );
    if (selectedStop && !isStopAllowed(selectedStop)) {
      field.select.value = "";
      field.input.value = "";
    }
  }

  renderStopOptions();
  updateAutoRefreshTimer();
  loadArrivals();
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
  if (isTripCompleted(arrival)) {
    return;
  }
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
    await loadArrivals({ preserveExisting: false });
  } catch (error) {
    console.error("Could not submit check-in:", error);
    showToast(text("checkInFailed"), true);
  } finally {
    button.disabled = false;
    button.textContent = checkInLabel(arrival);
  }
}

function requestNearbyStops() {
  const field = fromStopSearchField;
  if (!field || !field.nearButton) {
    throw new Error("The From Stop search field is unavailable.");
  }

  if (field.nearMeActive) {
    clearNearMeFilter(field, true);
    return;
  }

  if (!navigator.geolocation) {
    showToast(text("nearMeUnsupported"), true);
    return;
  }

  const requestNumber = ++nearbyRequestNumber;
  field.nearButton.disabled = true;
  field.nearButton.setAttribute("aria-busy", "true");
  showToast(text("locatingStops"), false, 10000);

  const finish = () => {
    field.nearButton.disabled = false;
    field.nearButton.removeAttribute("aria-busy");
  };

  try {
    navigator.geolocation.getCurrentPosition(
      (position) => {
        if (requestNumber !== nearbyRequestNumber) {
          return;
        }
        finish();
        const nearbyStops = findNearestStops(
          position.coords.latitude,
          position.coords.longitude
        );
        field.nearMeActive = true;
        field.nearbyStops = nearbyStops;
        field.nearButton.setAttribute("aria-pressed", "true");
        field.nearButton.classList.add("is-active");
        field.input.focus();
        openDropdown(field);
        if (nearbyStops.length) {
          showToast(text("nearbyStopsFound"));
        } else {
          showToast(text("nearMeNoStops"), true);
        }
      },
      (error) => {
        if (requestNumber !== nearbyRequestNumber) {
          return;
        }
        finish();
        if (error.code === 1) {
          showToast(text("nearMePermissionDenied"), true);
        } else if (error.code === 3) {
          showToast(text("nearMeTimeout"), true);
        } else {
          showToast(text("nearMeUnavailable"), true);
        }
      },
      { enableHighAccuracy: true, timeout: 10000 }
    );
  } catch (error) {
    if (requestNumber !== nearbyRequestNumber) {
      return;
    }
    finish();
    console.error("Could not get device location:", error);
    showToast(text("nearMeUnavailable"), true);
  }
}

let activeVoiceSession = null;
let pendingVoiceField = null;

function beginVoiceSearch(field) {
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Recognition) {
    showToast(text("voiceError"), true);
    return;
  }

  let recognition;
  try {
    recognition = new Recognition();
  } catch (error) {
    console.error("Could not create speech recognition:", error);
    showToast(text("voiceError"), true);
    return;
  }
  const session = {
    recognition,
    field,
    button: field.voiceButton,
    receivedResult: false,
    handledError: false,
    stopRequested: false,
    language: currentLanguage === "ml" ? "ml-IN" : "en-IN",
    retryInEnglish: false,
    retriedEnglish: false
  };
  activeVoiceSession = session;
  session.button.classList.add("listening");
  session.button.setAttribute("aria-pressed", "true");

  recognition.lang = session.language;
  recognition.interimResults = true;
  recognition.maxAlternatives = 1;

  recognition.onresult = (event) => {
    let transcript = "";
    let hasFinalResult = false;
    for (let index = 0; index < event.results.length; index += 1) {
      const result = event.results[index];
      const alternative = result && result[0];
      if (alternative && alternative.transcript) {
        transcript += `${alternative.transcript} `;
        hasFinalResult = hasFinalResult || Boolean(result.isFinal);
      }
    }
    transcript = transcript
      .replace(/[\s.,!?;:।॥。！？،؛]+$/u, "")
      .trim();
    if (!transcript) {
      return;
    }

    session.receivedResult = true;
    field.input.value = transcript;
    field.input.dispatchEvent(new Event("input", { bubbles: true }));
    if (!hasFinalResult) {
      return;
    }

    const exactMatches = field.matches.filter((stop) =>
      [stop.name_en, stop.name_ml, stop.stop_code]
        .filter(Boolean)
        .some((name) => normalizeStopQuery(name) === normalizeStopQuery(transcript))
    );
    const matches = field.matches;
    if (exactMatches.length === 1) {
      selectStop(field, exactMatches[0]);
    } else if (matches.length === 1) {
      selectStop(field, matches[0]);
    }
  };

  recognition.onerror = (event) => {
    session.handledError = true;
    if (session.stopRequested) {
      return;
    }
    if (
      session.language === "ml-IN" &&
      !session.retriedEnglish &&
      (event.error === "language-not-supported" ||
        event.error === "service-not-allowed")
    ) {
      session.retryInEnglish = true;
      return;
    }
    if (event.error === "not-allowed") {
      showToast(text("voicePermissionDenied"), true);
    } else if (event.error === "no-speech") {
      showToast(text("voiceNoSpeech"));
    } else if (event.error === "network") {
      showToast(text("voiceNetworkError"), true);
    } else if (event.error !== "aborted") {
      showToast(text("voiceError"), true);
    }
  };

  recognition.onend = () => {
    if (activeVoiceSession !== session) {
      return;
    }

    if (session.retryInEnglish && !session.stopRequested) {
      session.retryInEnglish = false;
      session.retriedEnglish = true;
      session.language = "en-IN";
      session.receivedResult = false;
      session.handledError = false;
      recognition.lang = session.language;
      try {
        recognition.start();
      } catch (error) {
        finishVoiceSession(session);
        console.error("Could not retry voice search in English:", error);
        showToast(text("voiceError"), true);
      }
      return;
    }

    const nextField = pendingVoiceField;
    if (
      !nextField &&
      !session.receivedResult &&
      !session.handledError &&
      !session.stopRequested
    ) {
      showToast(text("voiceNoSpeech"));
    }
    session.button.classList.remove("listening");
    session.button.setAttribute("aria-pressed", "false");
    activeVoiceSession = null;
    pendingVoiceField = null;
    if (nextField) {
      beginVoiceSearch(nextField);
    }
  };

  try {
    recognition.start();
  } catch (error) {
    session.handledError = true;
    finishVoiceSession(session);
    console.error("Could not start voice search:", error);
    showToast(text("voiceError"), true);
  }
}

function finishVoiceSession(session) {
  if (activeVoiceSession !== session) {
    return;
  }
  session.button.classList.remove("listening");
  session.button.setAttribute("aria-pressed", "false");
  activeVoiceSession = null;
  const nextField = pendingVoiceField;
  pendingVoiceField = null;
  if (nextField) {
    beginVoiceSearch(nextField);
  }
}

function handleVoiceSearch(field) {
  field.input.focus();
  const hadSelection = Boolean(field.select.value);
  field.select.value = "";
  field.input.value = "";
  updateSearchClearButton(field);
  if (hadSelection) {
    field.select.dispatchEvent(new Event("change", { bubbles: true }));
  }
  openDropdown(field);
  if (activeVoiceSession) {
    pendingVoiceField = field;
    const sessionToStop = activeVoiceSession;
    sessionToStop.stopRequested = true;
    const activeRecognition = sessionToStop.recognition;
    try {
      activeRecognition.stop();
    } catch (error) {
      console.warn("Could not stop the previous voice search:", error);
      finishVoiceSession(sessionToStop);
    }
    return;
  }
  beginVoiceSearch(field);
}

function setupStopSearch() {
  const recognitionSupported = Boolean(
    window.SpeechRecognition || window.webkitSpeechRecognition
  );

  for (const field of stopSearchFields) {
    field.voiceButton.hidden = !recognitionSupported;
    field.input.addEventListener("input", () => {
      const selectedStop = availableStops.find(
        (stop) => String(stop.stop_id) === field.select.value
      );
      if (
        selectedStop &&
        normalizeStopQuery(field.input.value) !== normalizeStopQuery(getStopName(selectedStop))
      ) {
        field.select.value = "";
        field.select.dispatchEvent(new Event("change", { bubbles: true }));
      }
      openDropdown(field);
    });
    field.input.addEventListener("focus", () => openDropdown(field));
    field.input.addEventListener("keydown", (event) => {
      if (event.key === "ArrowDown" && field.matches.length) {
        event.preventDefault();
        setActiveSearchOption(field, field.activeIndex + 1);
      } else if (event.key === "ArrowUp" && field.matches.length) {
        event.preventDefault();
        setActiveSearchOption(
          field,
          field.activeIndex < 0 ? field.matches.length - 1 : field.activeIndex - 1
        );
      } else if (event.key === "Enter") {
        const stop =
          field.activeIndex >= 0
            ? field.matches[field.activeIndex]
            : field.matches.length === 1
              ? field.matches[0]
              : null;
        if (stop) {
          event.preventDefault();
          selectStop(field, stop);
        }
      } else if (event.key === "Escape") {
        closeStopSearch(field);
      }
    });
    field.clearButton.addEventListener("click", () => {
      const hadSelection = Boolean(field.select.value);
      field.select.value = "";
      field.input.value = "";
      field.nearbyStops = [];
      closeStopSearch(field);
      updateSearchClearButton(field);
      if (hadSelection) {
        field.select.dispatchEvent(new Event("change", { bubbles: true }));
      }
      field.input.focus();
    });
    field.voiceButton.addEventListener("click", () => handleVoiceSearch(field));
    if (field.nearButton) {
      field.nearButton.addEventListener("click", requestNearbyStops);
    }
  }

  document.addEventListener("click", (event) => {
    for (const field of stopSearchFields) {
      if (!field.wrapper.contains(event.target)) {
        closeStopSearch(field);
      }
    }
  });
}

async function shareApp() {
  const message = text("shareMessage");
  const shareUrl = window.location.origin;
  if (navigator.share) {
    try {
      await navigator.share({
        title: text("appName"),
        text: message,
        url: shareUrl
      });
      return;
    } catch (error) {
      if (error.name === "AbortError") {
        return;
      }
      console.error("Could not open the Saathi Transit share sheet:", error);
    }
  }

  try {
    if (!navigator.clipboard || !navigator.clipboard.writeText) {
      throw new Error("Clipboard access is unavailable.");
    }
    await navigator.clipboard.writeText(`${message} ${shareUrl}`);
    showToast(text("shareCopied"));
  } catch (error) {
    console.error("Could not copy the Saathi Transit share link:", error);
    showToast(text("shareFailed"), true);
  }
}

function setLanguage(language) {
  currentLanguage = language;
  document.title = text("appName");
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
  document.querySelectorAll("[data-i18n-placeholder]").forEach((element) => {
    const key = element.dataset.i18nPlaceholder;
    if (translations[language][key]) {
      element.setAttribute("placeholder", text(key));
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
  nearbyRequestNumber += 1;
  fromStopSearchField.nearButton.disabled = false;
  fromStopSearchField.nearButton.removeAttribute("aria-busy");
  const fromValue = fromStopSelect.value;
  fromStopSelect.value = toStopSelect.value;
  toStopSelect.value = fromValue;
  if (fromStopSearchField.nearMeActive) {
    const incomingFromIsNearby = fromStopSearchField.nearbyStops.some(
      (entry) => String(entry.stop.stop_id) === fromStopSelect.value
    );
    if (!incomingFromIsNearby) {
      clearNearMeFilter(fromStopSearchField);
      clearReachability();
    } else {
      const nearbyEntry = fromStopSearchField.nearbyStops.find(
        (entry) => String(entry.stop.stop_id) === fromStopSelect.value
      );
      userNearestStopId = fromStopSelect.value;
      userTravelMins = nearbyEntry.travelMins;
    }
  } else {
    clearReachability();
  }
  renderStopOptions();
  updateAutoRefreshTimer();
  loadArrivals();
});

shareButton.addEventListener("click", shareApp);
fromStopSelect.addEventListener("change", () =>
  handleStopSelectionChange(fromStopSelect)
);
toStopSelect.addEventListener("change", () =>
  handleStopSelectionChange(toStopSelect)
);
modeSelector.addEventListener("click", (event) => {
  const button =
    event.target instanceof Element
      ? event.target.closest("[data-mode]")
      : null;
  if (button) {
    setTransitMode(button.dataset.mode);
  }
});
fullDayToggle.addEventListener("change", () => {
  includePastToday = fullDayToggle.checked;
  loadArrivals();
});
languageToggle.addEventListener("click", () => {
  setLanguage(currentLanguage === "en" ? "ml" : "en");
});

document.addEventListener("visibilitychange", () => {
  updateAutoRefreshTimer();
  if (document.visibilityState === "visible" && hasValidJourney()) {
    loadArrivals({ preserveExisting: true });
  }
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

setupStopSearch();
updateAutoRefreshTimer();
initialize();
