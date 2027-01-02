import csv
import math
import os
import re
import unicodedata
from collections import Counter, defaultdict
from difflib import SequenceMatcher


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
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
RAIL_MATCH_RADIUS_METERS = 3000.0
BUS_MATCH_RADIUS_METERS = 400.0
BUS_FUZZY_NAME_THRESHOLD = 0.92
BUS_SPATIAL_CELL_METERS = 350.0
PRIMARY_RAIL_CODES = {
    "ALLP-RAIL",
    "TVC-RAIL",
    "ERS-RAIL",
    "QLN-RAIL",
    "KYJ-RAIL",
}
DIRECTION_QUALIFIERS = {
    "east",
    "west",
    "north",
    "south",
    "northeast",
    "northwest",
    "southeast",
    "southwest",
    "inbound",
    "outbound",
    "to",
    "from",
    "towards",
}
RAIL_NAME_SUFFIXES = (
    ("railway", "station"),
    ("junction",),
    ("central",),
    ("jn",),
)


def _read_csv(path, expected_headers):
    with open(path, "r", encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        if reader.fieldnames != expected_headers:
            raise ValueError(
                f"{os.path.basename(path)} has unexpected CSV headers"
            )
        return list(reader)


def _normalize_name(value):
    normalized = unicodedata.normalize("NFKC", str(value or "")).casefold()
    normalized = re.sub(r"\bjn\b", "junction", normalized)
    normalized = re.sub(r"\bbusstop\b", "bus stop", normalized)
    normalized = re.sub(r"\bbusstand\b", "bus stand", normalized)
    normalized = re.sub(r"\bbusstation\b", "bus station", normalized)
    normalized = re.sub(
        r"(?<=[a-z])(?=\d)|(?<=\d)(?=[a-z])", " ", normalized
    )
    return " ".join(
        "".join(character if character.isalnum() else " " for character in normalized).split()
    )


def _strip_suffix(tokens, suffixes):
    tokens = list(tokens)
    changed = True
    while changed:
        changed = False
        for suffix in suffixes:
            if len(tokens) >= len(suffix) and tuple(tokens[-len(suffix) :]) == suffix:
                del tokens[-len(suffix) :]
                changed = True
                break
    return tokens


def _normalize_rail_name(value):
    return " ".join(_strip_suffix(_normalize_name(value).split(), RAIL_NAME_SUFFIXES))


def _bus_name_parts(value):
    tokens = _normalize_name(value).split()
    qualifiers = tuple(
        sorted(
            token
            for token in tokens
            if token in DIRECTION_QUALIFIERS or token.isdigit()
        )
    )
    core = " ".join(
        sorted(
            token
            for token in tokens
            if token not in DIRECTION_QUALIFIERS and not token.isdigit()
        )
    )
    return core, qualifiers


def _rail_code_base(stop_code):
    code = str(stop_code or "").strip().upper()
    if code.endswith("-RAIL"):
        code = code[:-5]
    return re.sub(r"-\d+$", "", code)


def _coordinates(row):
    try:
        lat = float(row["lat"])
        lon = float(row["lon"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(
            f"Invalid coordinates for stop {row.get('stop_code', '')!r}"
        ) from error
    if not math.isfinite(lat) or not math.isfinite(lon):
        raise ValueError(
            f"Non-finite coordinates for stop {row.get('stop_code', '')!r}"
        )
    return lat, lon


def _distance_meters(first, second):
    lat1, lon1 = map(math.radians, first)
    lat2, lon2 = map(math.radians, second)
    lat_delta = lat2 - lat1
    lon_delta = lon2 - lon1
    haversine = (
        math.sin(lat_delta / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(lon_delta / 2) ** 2
    )
    haversine = min(1.0, max(0.0, haversine))
    return 6371000.0 * 2 * math.atan2(
        math.sqrt(haversine), math.sqrt(1 - haversine)
    )


def rail_station_match_distance(first, second):
    same_code = (
        _rail_code_base(first.get("stop_code"))
        and _rail_code_base(first.get("stop_code"))
        == _rail_code_base(second.get("stop_code"))
    )
    first_name = _normalize_rail_name(first.get("name_en"))
    same_name = first_name and first_name == _normalize_rail_name(
        second.get("name_en")
    )
    if not (same_code or same_name):
        return None
    distance = _distance_meters(_coordinates(first), _coordinates(second))
    return distance if distance <= RAIL_MATCH_RADIUS_METERS else None


def _route_usage(routes):
    references = Counter()
    route_indices_by_code = defaultdict(set)
    for route_index, route in enumerate(routes):
        codes = route["stop_sequence_list"].split("|")
        for code in codes:
            if code:
                references[code] += 1
                route_indices_by_code[code].add(route_index)
    return references, route_indices_by_code


def _keeper_key(record, route_references, is_rail):
    row = record["row"]
    code = str(row.get("stop_code") or "").strip()
    populated_names = bool(str(row.get("name_en") or "").strip()) and bool(
        str(row.get("name_ml") or "").strip()
    )
    if is_rail:
        return (
            0 if code.upper() in PRIMARY_RAIL_CODES else 1,
            0 if _rail_code_base(code) == code.upper().removesuffix("-RAIL") else 1,
            -route_references[code],
            0 if populated_names else 1,
            code.casefold(),
            record["index"],
        )
    return (
        -route_references[code],
        0 if populated_names else 1,
        0 if str(row.get("name_ml") or "").strip() else 1,
        code.casefold(),
        record["index"],
    )


def _route_conflict(candidate_code, kept_record, route_indices_by_code):
    if not candidate_code or candidate_code in kept_record["member_codes"]:
        return False
    candidate_routes = route_indices_by_code.get(candidate_code, set())
    for member_code in kept_record["member_codes"]:
        if candidate_routes & route_indices_by_code.get(member_code, set()):
            return True
    return False


def _deduplicate_rail(stops, indices, route_references, route_indices_by_code):
    records = []
    for index in indices:
        row = stops[index]
        records.append(
            {
                "index": index,
                "row": dict(row),
                "coordinates": _coordinates(row),
                "member_codes": {str(row.get("stop_code", "")).strip()},
            }
        )
    records.sort(key=lambda record: _keeper_key(record, route_references, True))

    kept = []
    code_remap = {}
    merged = 0
    for record in records:
        candidates = []
        for keeper in kept:
            distance = rail_station_match_distance(
                record["row"], keeper["row"]
            )
            if distance is None:
                continue
            if _route_conflict(
                str(record["row"].get("stop_code", "")).strip(),
                keeper,
                route_indices_by_code,
            ):
                continue
            candidates.append((distance, keeper))

        if not candidates:
            kept.append(record)
            continue

        _, keeper = min(
            candidates,
            key=lambda candidate: (
                _keeper_key(candidate[1], route_references, True),
                candidate[0],
            ),
        )
        _merge_missing_fields(keeper["row"], record["row"])
        old_code = str(record["row"].get("stop_code", "")).strip()
        kept_code = str(keeper["row"].get("stop_code", "")).strip()
        if old_code and old_code != kept_code:
            code_remap[old_code] = kept_code
        keeper["member_codes"].update(record["member_codes"])
        merged += 1

    return sorted(kept, key=lambda record: record["index"]), code_remap, merged


def _spatial_cell(coordinates):
    lat, lon = coordinates
    x = lon * 111320.0 * math.cos(math.radians(lat))
    y = lat * 111320.0
    return (
        math.floor(x / BUS_SPATIAL_CELL_METERS),
        math.floor(y / BUS_SPATIAL_CELL_METERS),
    )


def _bus_names_match(first, second):
    first_core, first_qualifiers = first
    second_core, second_qualifiers = second
    if first_core == second_core and first_qualifiers == second_qualifiers:
        return True
    if (
        not first_core
        or not second_core
        or first_qualifiers != second_qualifiers
    ):
        return False
    return (
        SequenceMatcher(None, first_core, second_core).ratio()
        >= BUS_FUZZY_NAME_THRESHOLD
    )


def _deduplicate_bus(stops, indices, route_references, route_indices_by_code):
    records = []
    for index in indices:
        row = stops[index]
        records.append(
            {
                "index": index,
                "row": dict(row),
                "coordinates": _coordinates(row),
                "name_parts": _bus_name_parts(row.get("name_en", "")),
                "member_codes": {str(row.get("stop_code", "")).strip()},
            }
        )
    records.sort(key=lambda record: _keeper_key(record, route_references, False))

    kept = []
    kept_by_cell = defaultdict(list)
    code_remap = {}
    merged = 0
    for record in records:
        cell_x, cell_y = _spatial_cell(record["coordinates"])
        candidates = []
        for delta_x in range(-2, 3):
            for delta_y in range(-2, 3):
                for keeper in kept_by_cell[(cell_x + delta_x, cell_y + delta_y)]:
                    distance = _distance_meters(
                        record["coordinates"], keeper["coordinates"]
                    )
                    if (
                        distance <= BUS_MATCH_RADIUS_METERS
                        and _bus_names_match(
                            record["name_parts"], keeper["name_parts"]
                        )
                        and not _route_conflict(
                            str(record["row"].get("stop_code", "")).strip(),
                            keeper,
                            route_indices_by_code,
                        )
                    ):
                        candidates.append((distance, keeper))

        if not candidates:
            kept.append(record)
            kept_by_cell[(cell_x, cell_y)].append(record)
            continue

        _, keeper = min(
            candidates,
            key=lambda candidate: (
                _keeper_key(candidate[1], route_references, False),
                candidate[0],
            ),
        )
        _merge_missing_fields(keeper["row"], record["row"])
        old_code = str(record["row"].get("stop_code", "")).strip()
        kept_code = str(keeper["row"].get("stop_code", "")).strip()
        if old_code and old_code != kept_code:
            code_remap[old_code] = kept_code
        keeper["member_codes"].update(record["member_codes"])
        merged += 1

    return sorted(kept, key=lambda record: record["index"]), code_remap, merged


def _merge_missing_fields(kept, duplicate):
    for field in ("name_en", "name_ml", "district", "pincode"):
        if not str(kept.get(field) or "").strip() and duplicate.get(field):
            kept[field] = duplicate[field]


def deduplicate_stop_rows(stops, routes):
    route_references, route_indices_by_code = _route_usage(routes)
    rail_indices = [
        index
        for index, row in enumerate(stops)
        if str(row.get("stop_type", "")).strip().lower() == "rail_station"
    ]
    bus_indices = [
        index
        for index, row in enumerate(stops)
        if str(row.get("stop_type", "")).strip().lower() == "bus_stop"
    ]
    other_indices = [
        index
        for index, row in enumerate(stops)
        if str(row.get("stop_type", "")).strip().lower()
        not in {"rail_station", "bus_stop"}
    ]

    rail_kept, rail_remap, rail_merged = _deduplicate_rail(
        stops, rail_indices, route_references, route_indices_by_code
    )
    bus_kept, bus_remap, bus_merged = _deduplicate_bus(
        stops, bus_indices, route_references, route_indices_by_code
    )
    kept_records = rail_kept + bus_kept + [
        {"index": index, "row": dict(stops[index])}
        for index in other_indices
    ]
    kept_stops = [
        record["row"]
        for record in sorted(kept_records, key=lambda record: record["index"])
    ]

    code_remap = {**rail_remap, **bus_remap}
    kept_codes = {row.get("stop_code", "").strip() for row in kept_stops}
    updated_routes = []
    for route in routes:
        updated_route = dict(route)
        stop_codes = route["stop_sequence_list"].split("|")
        remapped_codes = [code_remap.get(code, code) for code in stop_codes]
        if len(remapped_codes) != len(set(remapped_codes)):
            raise ValueError(
                f"Deduplication would repeat a stop in route "
                f"{route.get('route_number', '')!r}"
            )
        missing_codes = [code for code in remapped_codes if code not in kept_codes]
        if missing_codes:
            raise ValueError(
                f"Route {route.get('route_number', '')!r} references missing "
                f"stop codes after deduplication: {', '.join(missing_codes)}"
            )
        expected_count = len(stop_codes)
        for field in ("distances_km_list", "mins_from_origin_list"):
            if len(route[field].split("|")) != expected_count:
                raise ValueError(
                    f"Route {route.get('route_number', '')!r} has misaligned "
                    f"{field}"
                )
        updated_route["stop_sequence_list"] = "|".join(remapped_codes)
        updated_routes.append(updated_route)

    return kept_stops, updated_routes, {
        "rail_stations_merged": rail_merged,
        "bus_stops_merged": bus_merged,
        "code_remap": code_remap,
    }


def _stage_csv(path, headers, rows):
    temporary_path = path + ".tmp"
    try:
        with open(temporary_path, "w", encoding="utf-8", newline="") as csv_file:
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


def _write_csvs_atomically(files):
    originals = {}
    staged = []
    replaced = []
    for path, _, _ in files:
        with open(path, "rb") as csv_file:
            originals[path] = csv_file.read()

    try:
        for path, headers, rows in files:
            staged.append((_stage_csv(path, headers, rows), path))
        for temporary_path, destination in staged:
            os.replace(temporary_path, destination)
            replaced.append(destination)
    except Exception:
        for temporary_path, _ in staged:
            if os.path.exists(temporary_path):
                os.remove(temporary_path)
        try:
            for destination in reversed(replaced):
                restore_path = destination + ".restore.tmp"
                with open(restore_path, "wb") as restore_file:
                    restore_file.write(originals[destination])
                os.replace(restore_path, destination)
        except OSError as restore_error:
            raise RuntimeError(
                "Could not restore all CSV files after deduplication failed"
            ) from restore_error
        raise


def deduplicate_stops(data_dir=DATA_DIR):
    stops_path = os.path.join(data_dir, "stops.csv")
    routes_path = os.path.join(data_dir, "routes.csv")
    stops = _read_csv(stops_path, STOPS_HEADERS)
    routes = _read_csv(routes_path, ROUTES_HEADERS)
    kept_stops, updated_routes, summary = deduplicate_stop_rows(stops, routes)
    _write_csvs_atomically(
        (
            (stops_path, STOPS_HEADERS, kept_stops),
            (routes_path, ROUTES_HEADERS, updated_routes),
        )
    )
    summary["stops_before"] = len(stops)
    summary["stops_after"] = len(kept_stops)
    return summary


if __name__ == "__main__":
    result = deduplicate_stops()
    print(
        "Stop deduplication complete: "
        f"{result['rail_stations_merged']} duplicate rail stations merged, "
        f"{result['bus_stops_merged']} duplicate bus stops merged "
        f"({result['stops_before']} to {result['stops_after']} stops)."
    )
