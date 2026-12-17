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

function formatHourUtc(value) {
  return new Intl.DateTimeFormat(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
    timeZone: "UTC",
    timeZoneName: "short",
  }).format(value);
}

function formatDayUtc(value) {
  return new Intl.DateTimeFormat(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    timeZone: "UTC",
    timeZoneName: "short",
  }).format(value);
}

function formatNumber(value, digits = 1) {
  return new Intl.NumberFormat(undefined, {
    maximumFractionDigits: digits,
  }).format(value);
}

function averageHeading(readings) {
  let sinTotal = 0;
  let cosTotal = 0;
  for (const reading of readings) {
    const radians = (reading.magnetic_course_deg * Math.PI) / 180;
    sinTotal += Math.sin(radians);
    cosTotal += Math.cos(radians);
  }
  if (Math.hypot(sinTotal, cosTotal) < 1e-10) {
    return null;
  }
  return ((Math.atan2(sinTotal, cosTotal) * 180) / Math.PI + 360) % 360;
}

function appendReadingRow(tableBody, reading) {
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
  tableBody.append(row);
}

function renderHistory(readings) {
  historyRows.replaceChildren();
  const days = new Map();
  for (const reading of readings) {
    const timestamp = new Date(reading.position_time_utc).getTime();
    if (Number.isNaN(timestamp)) {
      throw new Error("A reading has an invalid position time.");
    }
    const dayStart = Math.floor(timestamp / 86400000) * 86400000;
    if (!days.has(dayStart)) {
      days.set(dayStart, new Map());
    }
    const hourEnd = Math.ceil(timestamp / 3600000) * 3600000;
    const hours = days.get(dayStart);
    if (!hours.has(hourEnd)) {
      hours.set(hourEnd, []);
    }
    hours.get(hourEnd).push(reading);
  }

  const sortedDays = [...days.entries()].sort(
    (first, second) => second[0] - first[0],
  );
  for (const [dayStart, hours] of sortedDays) {
    const dayReadings = [...hours.values()].flat();
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 3;
    const dayDetails = document.createElement("details");
    dayDetails.className = "day-group";
    dayDetails.open = dayStart === sortedDays[0][0];

    const daySummary = document.createElement("summary");
    daySummary.className = "day-summary";
    const dayHeading = averageHeading(dayReadings);
    const dayAverageSpeed =
      dayReadings.reduce((total, reading) => total + reading.speed_knots, 0) /
      dayReadings.length;
    for (const value of [
      formatDayUtc(new Date(dayStart)),
      dayHeading === null ? "—" : `${formatNumber(dayHeading)}°`,
      `${formatNumber(dayAverageSpeed)} kn`,
    ]) {
      const item = document.createElement("span");
      item.textContent = value;
      daySummary.append(item);
    }

    const hourGroups = document.createElement("div");
    hourGroups.className = "day-detail";
    for (const [hourEnd, hourReadings] of [...hours.entries()].sort(
      (first, second) => second[0] - first[0],
    )) {
      hourReadings.sort(
        (first, second) =>
          new Date(second.position_time_utc) -
          new Date(first.position_time_utc),
      );

      const hourDetails = document.createElement("details");
      hourDetails.className = "hour-group";
      const hourSummary = document.createElement("summary");
      hourSummary.className = "hour-summary";
      const hourHeading = averageHeading(hourReadings);
      const hourAverageSpeed =
        hourReadings.reduce((total, reading) => total + reading.speed_knots, 0) /
        hourReadings.length;
      for (const value of [
        formatHourUtc(new Date(hourEnd)),
        hourHeading === null ? "—" : `${formatNumber(hourHeading)}°`,
        `${formatNumber(hourAverageSpeed)} kn`,
      ]) {
        const item = document.createElement("span");
        item.textContent = value;
        hourSummary.append(item);
      }

      const detailWrap = document.createElement("div");
      detailWrap.className = "table-wrap hour-detail";
      const detailTable = document.createElement("table");
      const detailHead = document.createElement("thead");
      const headerRow = document.createElement("tr");
      for (const label of [
        "Position time (UTC)",
        "Magnetic heading",
        "Speed",
      ]) {
        const header = document.createElement("th");
        header.scope = "col";
        header.textContent = label;
        headerRow.append(header);
      }
      detailHead.append(headerRow);
      const detailBody = document.createElement("tbody");
      for (const reading of hourReadings) {
        appendReadingRow(detailBody, reading);
      }
      detailTable.append(detailHead, detailBody);
      detailWrap.append(detailTable);
      hourDetails.append(hourSummary, detailWrap);
      hourGroups.append(hourDetails);
    }

    dayDetails.append(daySummary, hourGroups);
    cell.append(dayDetails);
    row.append(cell);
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
