import json
import logging
import os
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urlencode
from urllib.request import Request, urlopen


LOGGER = logging.getLogger()
LOGGER.setLevel(logging.INFO)

BOAT_PAGE_URL = "https://sailaway.world/cgi-bin/sailaway3/page.pl"
BOAT_NUMBER_PATTERN = re.compile(r"^[0-9]{1,10}$")
POSITION_TIME_PATTERN = re.compile(
    r"Last\s+position\s+update\s*:\s*"
    r"([0-9]{4}-[0-9]{2}-[0-9]{2}\s+[0-9]{2}:[0-9]{2})\s+UTC",
    re.IGNORECASE,
)
MAGNETIC_HEADING_PATTERN = re.compile(
    r"([0-9]{1,3}(?:\.[0-9]+)?)\s*°\s*,\s*"
    r"([0-9]+(?:\.[0-9]+)?)\s*kn\b",
    re.IGNORECASE,
)


class BoatPageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.page_text = []
        self.rows = []
        self._row_stack = []
        self._cell_stack = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "tr":
            self._row_stack.append([])
        elif tag.lower() == "td":
            self._cell_stack.append([])

    def handle_data(self, data):
        self.page_text.append(data)
        if self._cell_stack:
            self._cell_stack[-1].append(data)

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag == "td" and self._cell_stack:
            cell = normalize_text(" ".join(self._cell_stack.pop()))
            if self._row_stack:
                self._row_stack[-1].append(cell)
        elif tag == "tr" and self._row_stack:
            self.rows.append(self._row_stack.pop())


def normalize_text(value):
    return " ".join(value.split())


def validate_boat_number(boat_number):
    boat_number = str(boat_number).strip()
    if not BOAT_NUMBER_PATTERN.fullmatch(boat_number):
        raise ValueError("Boat number must contain 1 to 10 digits.")
    return boat_number


def parse_boat_numbers(value):
    boat_numbers = []
    seen = set()
    for item in value.split(","):
        boat_number = validate_boat_number(item)
        if boat_number not in seen:
            boat_numbers.append(boat_number)
            seen.add(boat_number)
    if not boat_numbers:
        raise ValueError("Configure at least one boat number.")
    return boat_numbers


def build_boat_page_url(boat_number):
    boat_number = validate_boat_number(boat_number)
    return BOAT_PAGE_URL + "?" + urlencode(
        {"p": "boat", "nr": boat_number, "nr2": ""}
    )


def parse_boat_page(html, boat_number):
    boat_number = validate_boat_number(boat_number)
    parser = BoatPageParser()
    parser.feed(html)
    page_text = normalize_text(" ".join(parser.page_text))

    position_match = POSITION_TIME_PATTERN.search(page_text)
    if position_match is None:
        raise ValueError("Boat page did not contain a UTC last-position time.")

    heading_speed = None
    for row in parser.rows:
        if len(row) >= 2 and row[0].casefold() == "heading (magnetic)/speed":
            heading_speed = MAGNETIC_HEADING_PATTERN.search(row[1])
            break
    if heading_speed is None:
        raise ValueError("Boat page did not contain magnetic heading and speed.")

    course = float(heading_speed.group(1))
    speed = float(heading_speed.group(2))
    if not 0 <= course <= 360:
        raise ValueError("Magnetic heading must be between 0 and 360 degrees.")

    position_time = datetime.strptime(
        position_match.group(1), "%Y-%m-%d %H:%M"
    ).replace(tzinfo=timezone.utc)

    return {
        "boat_number": boat_number,
        "source_url": build_boat_page_url(boat_number),
        "position_time_utc": position_time.isoformat().replace("+00:00", "Z"),
        "magnetic_course_deg": course,
        "speed_knots": speed,
    }


def fetch_boat_page(boat_number):
    request = Request(
        build_boat_page_url(boat_number),
        headers={"User-Agent": "Sailaway2Logger/1.0"},
    )
    with urlopen(request, timeout=15) as response:
        body = response.read(1_000_001)
        if len(body) > 1_000_000:
            raise ValueError("Boat page response exceeded the 1 MB limit.")
        charset = response.headers.get_content_charset() or "utf-8"
        return body.decode(charset)


def append_reading(history, reading, history_limit, captured_at_utc):
    readings = history["readings"]
    if not readings or any(
        readings[-1].get(key) != reading[key]
        for key in (
            "position_time_utc",
            "magnetic_course_deg",
            "speed_knots",
        )
    ):
        readings.append(
            {
                "position_time_utc": reading["position_time_utc"],
                "captured_at_utc": captured_at_utc,
                "magnetic_course_deg": reading["magnetic_course_deg"],
                "speed_knots": reading["speed_knots"],
            }
        )
    history["boat_number"] = reading["boat_number"]
    history["source_url"] = reading["source_url"]
    history["updated_at_utc"] = captured_at_utc
    history["readings"] = readings[-history_limit:]
    return history


def load_history(s3_client, bucket, key, boat_number):
    listing = s3_client.list_objects_v2(
        Bucket=bucket,
        Prefix=key,
        MaxKeys=1,
    )
    objects = listing.get("Contents", [])
    if not objects or objects[0]["Key"] != key:
        return {"boat_number": boat_number, "readings": []}

    response = s3_client.get_object(Bucket=bucket, Key=key)
    history = json.loads(response["Body"].read().decode("utf-8"))
    if not isinstance(history, dict) or not isinstance(
        history.get("readings"), list
    ):
        raise ValueError("Stored boat history has an invalid format.")
    return history


def store_reading(s3_client, bucket, boat_number, reading, history_limit):
    key = "data/{}.json".format(boat_number)
    history = load_history(s3_client, bucket, key, boat_number)
    captured_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    history = append_reading(history, reading, history_limit, captured_at)
    s3_client.put_object(
        Bucket=bucket,
        Key=key,
        Body=json.dumps(history, separators=(",", ":")).encode("utf-8"),
        ContentType="application/json; charset=utf-8",
        CacheControl="no-cache, max-age=0, must-revalidate",
    )
    return key


def lambda_handler(event, context):
    import boto3

    bucket = os.environ["DATA_BUCKET"]
    boat_numbers = parse_boat_numbers(os.environ["BOAT_NUMBERS"])
    history_limit = int(os.environ.get("HISTORY_LIMIT", "1000"))
    if history_limit < 1:
        raise ValueError("HISTORY_LIMIT must be a positive integer.")

    s3_client = boto3.client("s3")
    updated = []
    for boat_number in boat_numbers:
        reading = parse_boat_page(
            fetch_boat_page(boat_number), boat_number
        )
        key = store_reading(
            s3_client, bucket, boat_number, reading, history_limit
        )
        LOGGER.info(
            "Stored reading for boat %s at s3://%s/%s",
            boat_number,
            bucket,
            key,
        )
        updated.append(boat_number)

    return {"updated_boats": updated}
