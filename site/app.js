const form = document.querySelector("#boat-form");
const boatNumberInput = document.querySelector("#boat-number");
const statusMessage = document.querySelector("#status");
const boatData = document.querySelector("#boat-data");
const boatTitle = document.querySelector("#boat-title");
const updatedAt = document.querySelector("#updated-at");
const positionTime = document.querySelector("#position-time");
const course = document.querySelector("#course");
const speed = document.querySelector("#speed");
const historyRows = document.querySelector("#history-rows");
const sourceLink = document.querySelector("#source-link");

function setStatus(message, isError = false) {
  statusMessage.textContent = message;
  statusMessage.classList.toggle("error", isError);
}

function formatUtc(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return new Intl.DateTimeFormat(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    timeZone: "UTC",
    timeZoneName: "short",
  }).format(date);
}

function formatNumber(value, digits = 1) {
  return new Intl.NumberFormat(undefined, {
    maximumFractionDigits: digits,
  }).format(value);
}

function renderHistory(readings) {
  historyRows.replaceChildren();
  for (const reading of readings.slice().reverse()) {
    const row = document.createElement("tr");
    const values = [
      formatUtc(reading.position_time_utc),
      `${formatNumber(reading.magnetic_course_deg)}°`,
      `${formatNumber(reading.speed_knots)} kn`,
    ];
    for (const value of values) {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    }
    historyRows.append(row);
  }
}

async function loadBoat(boatNumber, updateUrl) {
  if (!/^[0-9]{1,10}$/.test(boatNumber)) {
    setStatus("Enter a boat number containing 1 to 10 digits.", true);
    boatData.hidden = true;
    return;
  }

  boatNumberInput.value = boatNumber;
  if (updateUrl) {
    const url = new URL(window.location.href);
    url.searchParams.set("nr", boatNumber);
    window.history.pushState({}, "", url);
  }

  setStatus("Loading the latest stored readings…");
  boatData.hidden = true;

  try {
    const response = await fetch(`/data/${encodeURIComponent(boatNumber)}.json`, {
      cache: "no-store",
    });
    if (response.status === 403 || response.status === 404) {
      throw new Error(
        "No readings found. Check the boat number and that it is configured for scanning.",
      );
    }
    if (!response.ok) {
      throw new Error(`Could not load readings (HTTP ${response.status}).`);
    }

    const data = await response.json();
    if (
      data.boat_number !== boatNumber ||
      !Array.isArray(data.readings) ||
      data.readings.length === 0
    ) {
      throw new Error("No valid readings are available for this boat yet.");
    }

    const latest = data.readings[data.readings.length - 1];
    boatTitle.textContent = `Boat ${boatNumber}`;
    updatedAt.textContent = `Scanned ${formatUtc(data.updated_at_utc)}`;
    positionTime.textContent = formatUtc(latest.position_time_utc);
    course.textContent = `${formatNumber(latest.magnetic_course_deg)}°`;
    speed.textContent = `${formatNumber(latest.speed_knots)} kn`;
    sourceLink.href = data.source_url;
    renderHistory(data.readings);
    boatData.hidden = false;
    setStatus("");
  } catch (error) {
    setStatus(error.message, true);
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  loadBoat(boatNumberInput.value.trim(), true);
});

const initialBoatNumber = new URLSearchParams(window.location.search).get("nr");
if (initialBoatNumber) {
  loadBoat(initialBoatNumber, false);
}
