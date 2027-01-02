import csv
import math
import os

from deduplicate_stops import (
    deduplicate_stop_rows,
    rail_station_match_distance,
)


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
KERALA_BOUNDS = (8.15, 12.85, 74.80, 77.65)
EARTH_RADIUS_KM = 6371.0
TRACK_FACTOR = 1.15

STOPS_HEADERS = [
    "stop_code",
    "name_en",
    "name_ml",
    "district",
    "pincode",
    "lat",
    "lon",
    "stop_type",
]
ROUTES_HEADERS = [
    "route_number",
    "name_en",
    "name_ml",
    "mode",
    "stop_sequence_list",
    "distances_km_list",
    "mins_from_origin_list",
]
TRIPS_HEADERS = [
    "route_number",
    "departure_time",
    "days_active",
    "vehicle_reg",
]
CALENDAR_DAY_FIELDS = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)


def read_csv_rows(path, required_headers=None, expected_headers=None):
    with open(path, "r", encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        headers = reader.fieldnames or []
        if expected_headers is not None and headers != expected_headers:
            raise ValueError(
                f"{os.path.basename(path)} has unexpected CSV headers"
            )
        missing_headers = [
            header for header in (required_headers or []) if header not in headers
        ]
        if missing_headers:
            raise ValueError(
                f"{os.path.basename(path)} is missing required columns: "
                + ", ".join(missing_headers)
            )
        return list(reader)


def haversine_meters(lat1, lon1, lat2, lon2):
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
    central_angle = 2 * math.atan2(
        math.sqrt(haversine), math.sqrt(1 - haversine)
    )
    return EARTH_RADIUS_KM * central_angle * 1000


def is_in_kerala(lat, lon):
    south, north, west, east = KERALA_BOUNDS
    return south <= lat <= north and west <= lon <= east


def normalize_station_code(value):
    normalized = []
    previous_separator = False
    for character in str(value or "").strip().upper():
        if character.isalnum():
            normalized.append(character)
            previous_separator = False
        elif not previous_separator:
            normalized.append("-")
            previous_separator = True
    station_code = "".join(normalized).strip("-")
    if station_code.endswith("-RAIL"):
        station_code = station_code[:-5].rstrip("-")
    return station_code or "STATION"


def _new_station_code(gtfs_stop, used_codes):
    candidates = [
        gtfs_stop.get("stop_code", ""),
        gtfs_stop.get("stop_id", ""),
    ]
    for candidate in candidates:
        base = normalize_station_code(candidate)
        code = f"{base}-RAIL"
        if code not in used_codes:
            return code

    base = normalize_station_code(gtfs_stop.get("stop_id", "STATION"))
    suffix = 2
    while f"{base}-{suffix}-RAIL" in used_codes:
        suffix += 1
    return f"{base}-{suffix}-RAIL"


def map_kerala_stops(gtfs_stops, existing_stops):
    rail_stations = [
        row
        for row in existing_stops
        if str(row.get("stop_type", "")).strip().lower() == "rail_station"
    ]
    used_codes = {
        str(row.get("stop_code", ""))
        for row in existing_stops
        if row.get("stop_code")
    }
    stop_id_to_station = {}
    added_stations = []
    reused_station_count = 0

    for gtfs_stop in gtfs_stops:
        stop_id = str(gtfs_stop.get("stop_id", "")).strip()
        if not stop_id:
            continue
        lat_text = str(gtfs_stop.get("stop_lat", "")).strip()
        lon_text = str(gtfs_stop.get("stop_lon", "")).strip()
        if not lat_text or not lon_text:
            continue
        try:
            lat = float(lat_text)
            lon = float(lon_text)
        except ValueError as error:
            raise ValueError(
                f"Invalid coordinates for GTFS stop {stop_id!r}"
            ) from error
        if not math.isfinite(lat) or not math.isfinite(lon):
            raise ValueError(f"Non-finite coordinates for GTFS stop {stop_id!r}")
        if not is_in_kerala(lat, lon):
            continue
        if stop_id in stop_id_to_station:
            continue

        closest_station = None
        closest_distance = math.inf
        station_name = (
            gtfs_stop.get("stop_name_en")
            or gtfs_stop.get("stop_name")
            or stop_id
        )
        station_code = normalize_station_code(
            gtfs_stop.get("stop_code") or stop_id
        ) + "-RAIL"
        candidate_station = {
            "stop_code": station_code,
            "name_en": station_name,
            "lat": lat,
            "lon": lon,
        }
        for station in rail_stations:
            try:
                distance = rail_station_match_distance(
                    candidate_station, station
                )
            except (KeyError, TypeError, ValueError):
                continue
            if distance is not None and distance < closest_distance:
                closest_station = station
                closest_distance = distance

        if closest_station is not None:
            stop_id_to_station[stop_id] = {
                "stop_code": closest_station["stop_code"],
                "lat": lat,
                "lon": lon,
            }
            reused_station_count += 1
            continue

        code = _new_station_code(gtfs_stop, used_codes)
        station = {
            "stop_code": code,
            "name_en": station_name or code,
            "name_ml": gtfs_stop.get("stop_name_ml", ""),
            "district": "",
            "pincode": "",
            "lat": lat_text,
            "lon": lon_text,
            "stop_type": "rail_station",
        }
        added_stations.append(station)
        rail_stations.append(station)
        used_codes.add(code)
        stop_id_to_station[stop_id] = {
            "stop_code": code,
            "lat": lat,
            "lon": lon,
        }

    return stop_id_to_station, added_stations, reused_station_count


def parse_gtfs_time(value):
    parts = str(value or "").strip().split(":")
    if len(parts) not in (2, 3):
        raise ValueError(f"Invalid GTFS time: {value!r}")
    try:
        hours = int(parts[0])
        minutes = int(parts[1])
        seconds = int(parts[2]) if len(parts) == 3 else 0
    except ValueError as error:
        raise ValueError(f"Invalid GTFS time: {value!r}") from error
    if hours < 0 or not 0 <= minutes < 60 or not 0 <= seconds < 60:
        raise ValueError(f"Invalid GTFS time: {value!r}")
    return hours * 3600 + minutes * 60 + seconds


def format_clock_time(seconds):
    minutes = (seconds // 60) % (24 * 60)
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def format_number(value):
    rounded = round(value, 1)
    if abs(rounded - round(rounded)) < 0.000001:
        return str(int(round(rounded)))
    return f"{rounded:.1f}"


def build_days_active(service_id, service_days):
    days = service_days.get(service_id)
    if days is None:
        raise ValueError(
            f"GTFS service {service_id!r} is missing from calendar.txt"
        )
    return "".join(
        "1" if str(days.get(day, "")).strip() == "1" else "0"
        for day in CALENDAR_DAY_FIELDS
    )


def route_number_for_gtfs(route_id):
    route_id = str(route_id or "").strip()
    if route_id.upper().startswith("RAIL-"):
        route_id = route_id[5:]
    return f"RAIL-{route_id or 'UNKNOWN'}"


def _pattern_for_route(route):
    sequence = str(route.get("stop_sequence_list", "")).strip()
    return tuple(code for code in sequence.split("|") if code)


def _make_route_number(base_number, pattern, route_number_patterns):
    if base_number not in route_number_patterns:
        return base_number
    if route_number_patterns[base_number] == pattern:
        return base_number
    suffix = 2
    while f"{base_number}-{suffix}" in route_number_patterns:
        suffix += 1
    return f"{base_number}-{suffix}"


def _time_for_stop(stop_time, field):
    value = str(stop_time.get(field, "")).strip()
    if not value:
        alternate = "departure_time" if field == "arrival_time" else "arrival_time"
        value = str(stop_time.get(alternate, "")).strip()
    return parse_gtfs_time(value)


def build_trip_pattern(stop_times, stop_id_to_station, trip_id):
    ordered_stop_times = sorted(
        enumerate(stop_times),
        key=lambda item: (float(item[1].get("stop_sequence", 0) or 0), item[0]),
    )
    segment = []
    for _, stop_time in ordered_stop_times:
        station = stop_id_to_station.get(str(stop_time.get("stop_id", "")).strip())
        if station is None:
            continue
        entry = {
            "station": station,
            "stop_time": stop_time,
        }
        if (
            segment
            and segment[-1]["station"]["stop_code"] == station["stop_code"]
        ):
            if not segment[-1]["stop_time"].get("departure_time") and stop_time.get(
                "departure_time"
            ):
                segment[-1]["stop_time"] = stop_time
            continue
        segment.append(entry)

    if len(segment) < 2:
        return None

    try:
        departure_seconds = _time_for_stop(
            segment[0]["stop_time"], "departure_time"
        )
        previous_seconds = departure_seconds
        cumulative_km = 0.0
        previous_station = None
        stop_codes = []
        distances = []
        minutes = []

        for index, entry in enumerate(segment):
            station = entry["station"]
            stop_time = entry["stop_time"]
            if index == 0:
                event_seconds = departure_seconds
                elapsed_minutes = 0
            else:
                event_seconds = _time_for_stop(stop_time, "arrival_time")
                while event_seconds < previous_seconds:
                    event_seconds += 24 * 60 * 60
                previous_seconds = event_seconds
                elapsed_minutes = int(
                    math.floor(
                        (event_seconds - departure_seconds) / 60.0 + 0.5
                    )
                )

            if previous_station is not None:
                cumulative_km += (
                    haversine_meters(
                        previous_station["lat"],
                        previous_station["lon"],
                        station["lat"],
                        station["lon"],
                    )
                    / 1000.0
                    * TRACK_FACTOR
                )
            stop_codes.append(station["stop_code"])
            distances.append(format_number(cumulative_km))
            minutes.append(str(elapsed_minutes))
            previous_station = station
    except ValueError as error:
        raise ValueError(f"Invalid stop time in GTFS trip {trip_id!r}") from error

    return {
        "pattern": tuple(stop_codes),
        "stop_sequence_list": "|".join(stop_codes),
        "distances_km_list": "|".join(distances),
        "mins_from_origin_list": "|".join(minutes),
        "departure_time": format_clock_time(departure_seconds),
    }


def _stage_csv(path, headers, rows):
    temporary_path = path + ".tmp"
    try:
        with open(
            temporary_path, "w", encoding="utf-8", newline=""
        ) as csv_file:
            writer = csv.DictWriter(
                csv_file, fieldnames=headers, lineterminator="\n"
            )
            writer.writeheader()
            writer.writerows(rows)
    except Exception:
        if os.path.exists(temporary_path):
            os.remove(temporary_path)
        raise
    return temporary_path


def write_csvs_atomically(files):
    original_contents = {}
    staged_files = []
    replaced_paths = []
    for path, _, _ in files:
        with open(path, "rb") as csv_file:
            original_contents[path] = csv_file.read()

    try:
        for path, headers, rows in files:
            staged_files.append((_stage_csv(path, headers, rows), path))
        for temporary_path, destination_path in staged_files:
            os.replace(temporary_path, destination_path)
            replaced_paths.append(destination_path)
    except Exception:
        for temporary_path, _ in staged_files:
            if os.path.exists(temporary_path):
                os.remove(temporary_path)
        if replaced_paths:
            try:
                for destination_path in reversed(replaced_paths):
                    restore_path = destination_path + ".restore.tmp"
                    with open(restore_path, "wb") as restore_file:
                        restore_file.write(original_contents[destination_path])
                    os.replace(restore_path, destination_path)
            except OSError as restore_error:
                raise RuntimeError(
                    "Could not restore all CSV files after a failed GTFS sync"
                ) from restore_error
        raise


def sync_rail_gtfs(data_dir=DATA_DIR, gtfs_dir=None):
    gtfs_dir = gtfs_dir or os.path.join(data_dir, "gtfs_rail")
    stops_path = os.path.join(data_dir, "stops.csv")
    routes_path = os.path.join(data_dir, "routes.csv")
    trips_path = os.path.join(data_dir, "trips.csv")
    required_gtfs_files = (
        "stops.txt",
        "routes.txt",
        "trips.txt",
        "stop_times.txt",
        "calendar.txt",
    )
    missing_gtfs_files = [
        filename
        for filename in required_gtfs_files
        if not os.path.isfile(os.path.join(gtfs_dir, filename))
    ]
    if missing_gtfs_files:
        raise FileNotFoundError(
            f"Missing GTFS files in {gtfs_dir}: "
            + ", ".join(missing_gtfs_files)
        )

    existing_stops = read_csv_rows(stops_path, expected_headers=STOPS_HEADERS)
    routes = read_csv_rows(routes_path, expected_headers=ROUTES_HEADERS)
    trips = read_csv_rows(trips_path, expected_headers=TRIPS_HEADERS)
    existing_stops, routes, dedup_before_sync = deduplicate_stop_rows(
        existing_stops, routes
    )
    gtfs_stops = read_csv_rows(
        os.path.join(gtfs_dir, "stops.txt"),
        required_headers=("stop_id", "stop_name", "stop_lat", "stop_lon"),
    )
    gtfs_routes = read_csv_rows(
        os.path.join(gtfs_dir, "routes.txt"),
        required_headers=("route_id",),
    )
    gtfs_trips = read_csv_rows(
        os.path.join(gtfs_dir, "trips.txt"),
        required_headers=("route_id", "service_id", "trip_id"),
    )
    stop_times_rows = read_csv_rows(
        os.path.join(gtfs_dir, "stop_times.txt"),
        required_headers=(
            "trip_id",
            "arrival_time",
            "departure_time",
            "stop_id",
            "stop_sequence",
        ),
    )
    calendar_rows = read_csv_rows(
        os.path.join(gtfs_dir, "calendar.txt"),
        required_headers=("service_id",) + CALENDAR_DAY_FIELDS,
    )

    stop_id_to_station, new_stations, reused_station_count = map_kerala_stops(
        gtfs_stops, existing_stops
    )
    service_days = {
        str(row["service_id"]): row
        for row in calendar_rows
        if row.get("service_id")
    }
    route_rows_by_id = {
        str(row["route_id"]): row
        for row in gtfs_routes
        if row.get("route_id")
    }
    stop_times_by_trip = {}
    for row in stop_times_rows:
        stop_times_by_trip.setdefault(str(row["trip_id"]), []).append(row)

    pattern_to_route_number = {}
    route_number_patterns = {}
    for route in routes:
        if str(route.get("mode", "")).strip().lower() != "rail":
            continue
        pattern = _pattern_for_route(route)
        route_number = str(route.get("route_number", "")).strip()
        if len(pattern) >= 2 and route_number:
            pattern_to_route_number.setdefault(pattern, route_number)
            route_number_patterns.setdefault(route_number, pattern)

    existing_trip_keys = {
        (
            str(row.get("route_number", "")),
            str(row.get("departure_time", "")),
            str(row.get("days_active", "")),
            str(row.get("vehicle_reg", "")),
        )
        for row in trips
    }
    new_routes = []
    new_trips = []
    seen_trip_keys = set()
    trip_pattern_cache = {}

    for trip in gtfs_trips:
        trip_id = str(trip.get("trip_id", "")).strip()
        route_id = str(trip.get("route_id", "")).strip()
        if not trip_id:
            raise ValueError("trips.txt contains a row without a trip_id")
        if route_id not in route_rows_by_id:
            raise ValueError(
                f"GTFS trip {trip_id!r} references missing route {route_id!r}"
            )
        if trip_id not in trip_pattern_cache:
            trip_pattern_cache[trip_id] = build_trip_pattern(
                stop_times_by_trip.get(trip_id, []),
                stop_id_to_station,
                trip_id,
            )
        trip_pattern = trip_pattern_cache[trip_id]
        if trip_pattern is None:
            continue

        pattern = trip_pattern["pattern"]
        route_number = pattern_to_route_number.get(pattern)
        if route_number is None:
            route_number = _make_route_number(
                route_number_for_gtfs(route_id),
                pattern,
                route_number_patterns,
            )
            route_info = route_rows_by_id[route_id]
            headsign = str(trip.get("trip_headsign", "")).strip()
            route_name = (
                str(route_info.get("route_long_name", "")).strip()
                or str(route_info.get("route_short_name", "")).strip()
                or headsign
                or route_id
            )
            new_routes.append(
                {
                    "route_number": route_number,
                    "name_en": route_name,
                    "name_ml": str(
                        route_info.get("route_long_name_ml", "")
                    ).strip(),
                    "mode": "rail",
                    "stop_sequence_list": trip_pattern["stop_sequence_list"],
                    "distances_km_list": trip_pattern["distances_km_list"],
                    "mins_from_origin_list": trip_pattern[
                        "mins_from_origin_list"
                    ],
                }
            )
            pattern_to_route_number[pattern] = route_number
            route_number_patterns[route_number] = pattern

        days_active = build_days_active(
            str(trip.get("service_id", "")), service_days
        )
        trip_key = (
            route_number,
            trip_pattern["departure_time"],
            days_active,
            "",
        )
        if trip_key in existing_trip_keys or trip_key in seen_trip_keys:
            continue
        seen_trip_keys.add(trip_key)
        new_trips.append(
            {
                "route_number": route_number,
                "departure_time": trip_pattern["departure_time"],
                "days_active": days_active,
                "vehicle_reg": "",
            }
        )

    updated_stops = existing_stops + new_stations
    updated_routes = routes + new_routes
    updated_trips = trips + new_trips
    updated_stops, updated_routes, dedup_after_sync = deduplicate_stop_rows(
        updated_stops, updated_routes
    )
    write_csvs_atomically(
        (
            (stops_path, STOPS_HEADERS, updated_stops),
            (routes_path, ROUTES_HEADERS, updated_routes),
            (trips_path, TRIPS_HEADERS, updated_trips),
        )
    )

    return {
        "new_stations": max(0, len(updated_stops) - len(existing_stops)),
        "reused_stations": reused_station_count,
        "new_routes": len(new_routes),
        "new_trips": len(new_trips),
        "merged_rail_stations": (
            dedup_before_sync["rail_stations_merged"]
            + dedup_after_sync["rail_stations_merged"]
        ),
        "merged_bus_stops": (
            dedup_before_sync["bus_stops_merged"]
            + dedup_after_sync["bus_stops_merged"]
        ),
    }


if __name__ == "__main__":
    summary = sync_rail_gtfs()
    print(
        "GTFS rail sync complete: "
        f"{summary['new_stations']} new Kerala stations, "
        f"{summary['reused_stations']} existing stations reused, "
        f"{summary['new_routes']} routes, "
        f"{summary['new_trips']} trips added, "
        f"{summary['merged_rail_stations']} duplicate rail stations merged, "
        f"{summary['merged_bus_stops']} duplicate bus stops merged."
    )
