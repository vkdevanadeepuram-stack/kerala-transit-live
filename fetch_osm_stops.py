import sys
import os
import re
import csv
import json
import math
import urllib.request
import urllib.parse


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STOPS_PATH = os.path.join(BASE_DIR, "data", "stops.csv")
OVERPASS_URL = "https://overpass-api.de/api/interpreter"
HEADERS = [
    "stop_code",
    "name_en",
    "name_ml",
    "district",
    "pincode",
    "lat",
    "lon",
    "stop_type",
]
EARTH_RADIUS_METERS = 6371000.0


def distance_meters(lat1, lon1, lat2, lon2):
    """Return the Haversine distance between two coordinates in meters."""
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    lat_delta = math.radians(lat2 - lat1)
    lon_delta = math.radians(lon2 - lon1)
    haversine = (
        math.sin(lat_delta / 2) ** 2
        + math.cos(lat1_rad)
        * math.cos(lat2_rad)
        * math.sin(lon_delta / 2) ** 2
    )
    haversine = min(1.0, max(0.0, haversine))
    central_angle = 2 * math.atan2(math.sqrt(haversine), math.sqrt(1 - haversine))
    return EARTH_RADIUS_METERS * central_angle


def normalize_name(name):
    return re.sub(r"\s+", " ", name.strip().lower())


def clean_name(name):
    return re.sub(r"\s+", " ", re.sub(r"[\r\n]+", " ", name).strip())


def build_query(district):
    safe_district = district.replace("\\", "\\\\").replace('"', '\\"')
    return f"""[out:json][timeout:40];
area["ISO3166-2"="IN-KL"]->.kerala;
area["name"="{safe_district}"]["boundary"="administrative"](area.kerala)->.dist;
(
  node["highway"="bus_stop"](area.dist);
  node["amenity"="bus_station"](area.dist);
);
out body;"""


def fetch_elements(district):
    query = build_query(district)
    request = urllib.request.Request(
        OVERPASS_URL,
        data=urllib.parse.urlencode({"data": query}).encode("utf-8"),
        headers={"User-Agent": "KeralaTransitLive/1.0"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=45) as response:
        payload = json.loads(response.read().decode("utf-8"))
    elements = payload.get("elements")
    if not isinstance(elements, list):
        raise ValueError("Overpass response does not contain an elements list")
    return elements


def load_existing_rows():
    with open(STOPS_PATH, "r", encoding="utf-8", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        if reader.fieldnames != HEADERS:
            raise ValueError("data/stops.csv has unexpected headers")
        rows = list(reader)
    return rows


def existing_locations(rows):
    locations = []
    for row in rows:
        try:
            lat = float(row["lat"])
            lon = float(row["lon"])
        except (TypeError, ValueError):
            continue
        locations.append((normalize_name(row["name_en"]), lat, lon))
    return locations


def merge_elements(rows, elements, district):
    stop_codes = {row["stop_code"] for row in rows}
    locations = existing_locations(rows)
    added = 0

    for element in elements:
        if not isinstance(element, dict) or "id" not in element:
            continue
        tags = element.get("tags") or {}
        if not isinstance(tags, dict):
            continue

        raw_name_en = tags.get("name:en") or tags.get("name") or ""
        name_en = clean_name(raw_name_en)
        if not name_en or normalize_name(name_en) == "bus stop":
            continue

        try:
            lat = round(float(element["lat"]), 5)
            lon = round(float(element["lon"]), 5)
        except (KeyError, TypeError, ValueError):
            continue

        stop_code = f"OSM-{element['id']}"
        if stop_code in stop_codes:
            continue

        normalized_name = normalize_name(name_en)
        if any(
            existing_name == normalized_name
            and distance_meters(lat, lon, existing_lat, existing_lon) <= 80.0
            for existing_name, existing_lat, existing_lon in locations
        ):
            continue

        name_ml = clean_name(tags.get("name:ml") or "")
        row = {
            "stop_code": stop_code,
            "name_en": name_en,
            "name_ml": name_ml,
            "district": district,
            "pincode": (tags.get("addr:postcode") or "").strip(),
            "lat": lat,
            "lon": lon,
            "stop_type": "bus_stop",
        }
        rows.append(row)
        stop_codes.add(stop_code)
        locations.append((normalized_name, lat, lon))
        added += 1

    return added


def write_rows_atomically(rows):
    temporary_path = os.path.join(
        os.path.dirname(STOPS_PATH), f".stops.csv.{os.getpid()}.tmp"
    )
    try:
        with open(temporary_path, "w", encoding="utf-8", newline="") as csv_file:
            writer = csv.DictWriter(
                csv_file, fieldnames=HEADERS, lineterminator="\n"
            )
            writer.writeheader()
            writer.writerows(rows)
        os.replace(temporary_path, STOPS_PATH)
    finally:
        if os.path.exists(temporary_path):
            os.remove(temporary_path)


def main():
    district_argument = sys.argv[1] if len(sys.argv) > 1 else "Alappuzha"
    district = district_argument.strip().title()
    if not district:
        print("District name cannot be empty.", file=sys.stderr)
        return 1

    try:
        rows = load_existing_rows()
        elements = fetch_elements(district)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"Could not fetch stops for {district}: {error}", file=sys.stderr)
        return 1

    added = merge_elements(rows, elements, district)
    try:
        write_rows_atomically(rows)
    except OSError as error:
        print(f"Could not update data/stops.csv: {error}", file=sys.stderr)
        return 1

    print(
        f"District: {district} | Fetched: {len(elements)} | Added: {added} "
        f"| Total stops in CSV: {len(rows)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
