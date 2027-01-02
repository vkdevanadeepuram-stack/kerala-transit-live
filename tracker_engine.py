import hashlib
import json
import math
import sqlite3
from datetime import datetime, timedelta, timezone


from db_client import DEFAULT_DB_PATH, get_connection


IST = timezone(timedelta(hours=5, minutes=30))
MIN_CROWD_CONFIRMATIONS = 3


def _has_corroborated_live_status(
    source_type: str | None,
    confirmations: int | None,
    reporter_ids_json: str | None,
) -> bool:
    if source_type != "crowd_gps":
        return True

    reporter_ids = json.loads(reporter_ids_json or "[]")
    if not isinstance(reporter_ids, list) or not all(
        isinstance(reporter_id, str) for reporter_id in reporter_ids
    ):
        raise ValueError("Invalid reporter_ids_json in live status")
    unique_ip_reporters = {
        reporter_id[3:]
        for reporter_id in reporter_ids
        if reporter_id.startswith("ip:")
    }
    return (
        (confirmations or 0) >= MIN_CROWD_CONFIRMATIONS
        and len(unique_ip_reporters) >= MIN_CROWD_CONFIRMATIONS
    )


def calculate_distance_meters(
    lat1: float, lon1: float, lat2: float, lon2: float
) -> float:
    """Return the Haversine distance between two GPS coordinates in meters."""
    earth_radius_m = 6371000.0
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
    return earth_radius_m * central_angle


def submit_crowd_checkin(
    trip_id: int,
    stop_id: int,
    user_lat: float,
    user_lon: float,
    device_id: str = "anonymous",
    db_path: str = DEFAULT_DB_PATH,
    source_type: str = "crowd_gps",
    reporter_ip_hash: str | None = None,
) -> dict:
    """Validate and record a crowd GPS check-in for a trip stop."""
    if (
        not isinstance(trip_id, int)
        or isinstance(trip_id, bool)
        or trip_id <= 0
        or not isinstance(stop_id, int)
        or isinstance(stop_id, bool)
        or stop_id <= 0
        or not isinstance(user_lat, (int, float))
        or not isinstance(user_lon, (int, float))
        or not math.isfinite(user_lat)
        or not math.isfinite(user_lon)
        or not -90.0 <= user_lat <= 90.0
        or not -180.0 <= user_lon <= 180.0
        or not isinstance(device_id, str)
        or not 1 <= len(device_id) <= 64
        or not isinstance(source_type, str)
        or source_type not in {"crowd_gps", "verified_driver"}
        or (
            reporter_ip_hash is not None
            and (
                not isinstance(reporter_ip_hash, str)
                or len(reporter_ip_hash) != 64
                or any(
                    character not in "0123456789abcdef"
                    for character in reporter_ip_hash
                )
            )
        )
    ):
        return {"success": False, "error": "Invalid check-in data"}

    device_reporter_id = "device:" + hashlib.sha256(
        device_id.encode("utf-8")
    ).hexdigest()
    effective_ip_hash = reporter_ip_hash or hashlib.sha256(
        f"unattributed:{device_id}".encode("utf-8")
    ).hexdigest()
    ip_reporter_id = "ip:" + effective_ip_hash

    now_ist = datetime.now(IST)
    service_date = now_ist.strftime("%Y-%m-%d")

    connection = get_connection(db_path)
    try:
        connection.row_factory = sqlite3.Row
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT t.route_id, t.departure_time, t.days_active, t.status,
                   r.mode, rs.stop_sequence AS target_stop_sequence,
                   rs.distance_km AS target_distance_km,
                   rs.mins_from_origin,
                   s.lat, s.lon
            FROM transit_trips AS t
            JOIN transit_routes AS r ON r.route_id = t.route_id
            JOIN transit_route_stops AS rs
              ON rs.route_id = t.route_id AND rs.stop_id = ?
            JOIN transit_stops AS s ON s.stop_id = rs.stop_id
            WHERE t.trip_id = ?
            """,
            (stop_id, trip_id),
        )
        trip_stop = cursor.fetchone()
        if trip_stop is None:
            return {"success": False, "error": "Invalid trip or stop for this route"}
        if (
            trip_stop["status"] != "scheduled"
            or trip_stop["days_active"] is None
            or len(trip_stop["days_active"]) <= now_ist.weekday()
            or trip_stop["days_active"][now_ist.weekday()] != "1"
        ):
            return {
                "success": False,
                "error": "Trip is not operating today or is cancelled/diverted",
            }

        distance = calculate_distance_meters(
            user_lat, user_lon, trip_stop["lat"], trip_stop["lon"]
        )
        if distance > 300.0:
            return {
                "success": False,
                "error": "Outside 300m geofence",
                "distance_m": round(distance, 1),
            }

        departure_time = datetime.strptime(
            trip_stop["departure_time"], "%H:%M"
        ).time()
        scheduled_stop_dt = datetime.combine(
            now_ist.date(), departure_time, tzinfo=IST
        ) + timedelta(minutes=trip_stop["mins_from_origin"])
        delay_mins = int((now_ist - scheduled_stop_dt).total_seconds() // 60)
        crossed_at = now_ist.isoformat(timespec="seconds")

        connection.execute("BEGIN IMMEDIATE")
        cursor.execute(
            """
            SELECT live.status_id, live.last_stop_id, live.crossed_at,
                   live.confirmations, live.reporter_ids_json, live.source_type,
                   prev_rs.stop_sequence AS prev_stop_sequence,
                   prev_rs.distance_km AS prev_distance_km
            FROM transit_live_status AS live
            LEFT JOIN transit_route_stops AS prev_rs
              ON prev_rs.route_id = ? AND prev_rs.stop_id = live.last_stop_id
            WHERE live.trip_id = ? AND live.service_date = ?
            """,
            (trip_stop["route_id"], trip_id, service_date),
        )
        live_status = cursor.fetchone()
        reporter_ids = []
        recent_same_stop = False
        if live_status is not None:
            previous_crossed_at = datetime.fromisoformat(live_status["crossed_at"])
            if previous_crossed_at.tzinfo is None:
                previous_crossed_at = previous_crossed_at.replace(tzinfo=IST)
            if (
                live_status["prev_stop_sequence"] is not None
                and live_status["prev_stop_sequence"]
                < trip_stop["target_stop_sequence"]
                and now_ist - previous_crossed_at <= timedelta(minutes=90)
                and _has_corroborated_live_status(
                    live_status["source_type"],
                    live_status["confirmations"],
                    live_status["reporter_ids_json"],
                )
            ):
                elapsed_hours = (
                    now_ist - previous_crossed_at
                ).total_seconds() / 3600.0
                if (
                    trip_stop["target_distance_km"] is None
                    or live_status["prev_distance_km"] is None
                ):
                    return {
                        "success": False,
                        "error": "Unrealistic travel speed between stops",
                    }
                distance_delta_km = (
                    trip_stop["target_distance_km"]
                    - live_status["prev_distance_km"]
                )
                speed_limit_kmh = (
                    140.0 if trip_stop["mode"] == "rail" else 115.0
                )
                if (
                    elapsed_hours <= 0
                    or distance_delta_km / elapsed_hours > speed_limit_kmh
                ):
                    return {
                        "success": False,
                        "error": "Unrealistic travel speed between stops",
                    }
            recent_same_stop = (
                live_status["last_stop_id"] == stop_id
                and abs((now_ist - previous_crossed_at).total_seconds()) <= 10 * 60
            )
            if (
                source_type == "crowd_gps"
                and live_status["source_type"] != "crowd_gps"
            ):
                return {
                    "success": False,
                    "error": "A trusted live status cannot be overwritten by a crowd report",
                }
            if (
                source_type == "verified_driver"
                and live_status["source_type"]
                not in {"crowd_gps", "verified_driver"}
            ):
                return {
                    "success": False,
                    "error": "An existing trusted live status cannot be overwritten",
                }
            try:
                stored_reporter_ids = json.loads(
                    live_status["reporter_ids_json"] or "[]"
                )
            except json.JSONDecodeError as error:
                raise ValueError("Invalid reporter_ids_json in live status") from error
            if not isinstance(stored_reporter_ids, list) or not all(
                isinstance(reporter_id, str)
                for reporter_id in stored_reporter_ids
            ):
                raise ValueError("Invalid reporter_ids_json in live status")
            for reporter_id in stored_reporter_ids:
                if reporter_id.startswith(("device:", "ip:")):
                    reporter_ids.append(reporter_id)
                else:
                    reporter_ids.append(
                        "device:"
                        + hashlib.sha256(
                            reporter_id.encode("utf-8")
                        ).hexdigest()
                    )

        if source_type == "crowd_gps" and recent_same_stop and (
            device_reporter_id in reporter_ids
            or ip_reporter_id in reporter_ids
            or device_id in (stored_reporter_ids if live_status is not None else [])
        ):
            return {
                "success": False,
                "error": "Already confirmed by this device or network",
            }

        if recent_same_stop:
            reporter_ids.extend((device_reporter_id, ip_reporter_id))
            cursor.execute(
                """
                UPDATE transit_live_status
                SET confirmations = confirmations + 1,
                    reporter_ids_json = ?,
                    source_type = ?
                WHERE trip_id = ? AND service_date = ? AND status_id = ?
                  AND last_stop_id = ? AND crossed_at = ? AND confirmations = ?
                  AND reporter_ids_json IS ? AND source_type IS ?
                """,
                (
                    json.dumps(reporter_ids),
                    source_type,
                    trip_id,
                    service_date,
                    live_status["status_id"],
                    live_status["last_stop_id"],
                    live_status["crossed_at"],
                    live_status["confirmations"],
                    live_status["reporter_ids_json"],
                    live_status["source_type"],
                ),
            )
            connection.commit()
            if cursor.rowcount != 1:
                return {
                    "success": False,
                    "error": "Live status changed concurrently; please retry",
                }
        else:
            reporter_ids = [device_reporter_id, ip_reporter_id]
            if live_status is None:
                cursor.execute(
                    """
                    INSERT INTO transit_live_status
                        (trip_id, service_date, last_stop_id, crossed_at,
                         delay_mins, source_type, confirmations,
                         reporter_ids_json)
                    VALUES (?, ?, ?, ?, ?, ?, 1, ?)
                    ON CONFLICT(trip_id, service_date) DO NOTHING
                    """,
                    (
                        trip_id,
                        service_date,
                        stop_id,
                        crossed_at,
                        delay_mins,
                        source_type,
                        json.dumps(reporter_ids),
                    ),
                )
            else:
                cursor.execute(
                    """
                    UPDATE transit_live_status
                    SET last_stop_id = ?, crossed_at = ?, delay_mins = ?,
                        source_type = ?, confirmations = 1,
                        reporter_ids_json = ?
                    WHERE trip_id = ? AND service_date = ? AND status_id = ?
                      AND last_stop_id = ? AND crossed_at = ? AND confirmations = ?
                      AND reporter_ids_json IS ? AND source_type IS ?
                      AND source_type IN ('crowd_gps', 'verified_driver')
                    """,
                    (
                        stop_id,
                        crossed_at,
                        delay_mins,
                        source_type,
                        json.dumps(reporter_ids),
                        trip_id,
                        service_date,
                        live_status["status_id"],
                        live_status["last_stop_id"],
                        live_status["crossed_at"],
                        live_status["confirmations"],
                        live_status["reporter_ids_json"],
                        live_status["source_type"],
                    ),
                )
            connection.commit()
            if cursor.rowcount != 1:
                return {
                    "success": False,
                    "error": "Live status changed concurrently; please retry",
                }
    finally:
        if connection.in_transaction:
            connection.rollback()
        connection.close()

    return {
        "success": True,
        "trip_id": trip_id,
        "stop_id": stop_id,
        "delay_mins": delay_mins,
        "distance_m": round(distance, 1),
    }


def get_upcoming_arrivals(
    from_stop_id: int,
    to_stop_id: int | None = None,
    mode_filter: str = "all",
    include_past: bool = False,
    db_path: str = DEFAULT_DB_PATH,
) -> list[dict]:
    """Return arrival estimates, optionally filtered by mode and past trips."""
    full_timetable = to_stop_id is None
    if to_stop_id is not None and from_stop_id == to_stop_id:
        return []
    if mode_filter not in {"all", "bus", "train"}:
        raise ValueError("mode_filter must be 'all', 'bus', or 'train'")

    now_ist = datetime.now(IST)
    service_date = now_ist.strftime("%Y-%m-%d")
    weekday = now_ist.weekday()
    arrivals = []
    mode_clause = ""
    route_params = [from_stop_id]
    destination_join = ""
    destination_condition = ""
    if not full_timetable:
        destination_join = """
            JOIN transit_route_stops AS to_rs
              ON to_rs.route_id = r.route_id AND to_rs.stop_id = ?
        """
        destination_condition = (
            " AND from_rs.stop_sequence < to_rs.stop_sequence"
        )
        route_params.append(to_stop_id)
    if mode_filter == "bus":
        mode_clause = " AND r.mode IN (?, ?)"
        route_params.extend(("ksrtc", "private_bus"))
    elif mode_filter == "train":
        mode_clause = " AND r.mode = ?"
        route_params.append("rail")

    connection = get_connection(db_path)
    try:
        connection.row_factory = sqlite3.Row
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT r.route_id, r.route_number, r.name_en, r.name_ml, r.mode,
                   from_rs.stop_sequence AS from_stop_sequence,
                   from_rs.mins_from_origin AS from_mins_from_origin,
                   final_rs.stop_id AS final_stop_id,
                   final_stop.name_en AS final_destination_en,
                   final_stop.name_ml AS final_destination_ml
            FROM transit_routes AS r
            JOIN transit_route_stops AS from_rs
              ON from_rs.route_id = r.route_id AND from_rs.stop_id = ?
            """
            + destination_join
            + """
            JOIN transit_route_stops AS final_rs
              ON final_rs.route_id = r.route_id
             AND final_rs.stop_sequence = (
                 SELECT MAX(last_stop.stop_sequence)
                 FROM transit_route_stops AS last_stop
                 WHERE last_stop.route_id = r.route_id
             )
            JOIN transit_stops AS final_stop
              ON final_stop.stop_id = final_rs.stop_id
            WHERE r.is_active = 1
            """
            + destination_condition
            + mode_clause,
            route_params,
        )
        routes = cursor.fetchall()

        for route in routes:
            cursor.execute(
                """
                SELECT rs.stop_sequence, rs.mins_from_origin,
                       rs.stop_id,
                       s.name_en AS stop_name_en, s.name_ml AS stop_name_ml
                FROM transit_route_stops AS rs
                JOIN transit_stops AS s ON s.stop_id = rs.stop_id
                WHERE rs.route_id = ?
                ORDER BY rs.stop_sequence
                """,
                (route["route_id"],),
            )
            route_stops = cursor.fetchall()
            cursor.execute(
                """
                SELECT t.trip_id, t.departure_time, t.days_active, t.vehicle_reg,
                       live.last_stop_id, live.crossed_at, live.delay_mins,
                       live.confirmations, live.source_type,
                       live.reporter_ids_json,
                       last_rs.stop_sequence AS last_stop_sequence,
                       last_stop.name_en AS last_crossed_stop_name,
                       last_stop.name_ml AS last_crossed_stop_name_ml
                FROM transit_trips AS t
                LEFT JOIN transit_live_status AS live
                  ON live.trip_id = t.trip_id AND live.service_date = ?
                LEFT JOIN transit_route_stops AS last_rs
                  ON last_rs.route_id = t.route_id
                 AND last_rs.stop_id = live.last_stop_id
                LEFT JOIN transit_stops AS last_stop
                  ON last_stop.stop_id = live.last_stop_id
                WHERE t.route_id = ? AND t.status = 'scheduled'
                """,
                (service_date, route["route_id"]),
            )

            for trip in cursor.fetchall():
                days_active = trip["days_active"]
                if days_active is None or len(days_active) <= weekday:
                    continue
                if days_active[weekday] != "1":
                    continue

                departure_time = datetime.strptime(
                    trip["departure_time"], "%H:%M"
                ).time()
                origin_departure_dt = datetime.combine(
                    now_ist.date(), departure_time, tzinfo=IST
                )
                scheduled_arrival_dt = datetime.combine(
                    now_ist.date(), departure_time, tzinfo=IST
                ) + timedelta(minutes=route["from_mins_from_origin"])
                scheduled_arrival = scheduled_arrival_dt.strftime("%H:%M")

                crossed_at_dt = None
                if trip["last_stop_id"] is not None and trip["crossed_at"]:
                    crossed_at_dt = datetime.fromisoformat(trip["crossed_at"])
                    if crossed_at_dt.tzinfo is None:
                        crossed_at_dt = crossed_at_dt.replace(tzinfo=IST)
                crossed_at_local = (
                    crossed_at_dt.astimezone(IST)
                    if crossed_at_dt is not None
                    else None
                )
                has_live_data = (
                    crossed_at_dt is not None
                    and timedelta(0)
                    <= now_ist - crossed_at_dt
                    <= timedelta(minutes=90)
                    and trip["last_stop_sequence"] is not None
                    and _has_corroborated_live_status(
                        trip["source_type"],
                        trip["confirmations"],
                        trip["reporter_ids_json"],
                    )
                )
                from_stop_index = next(
                    index
                    for index, route_stop in enumerate(route_stops)
                    if route_stop["stop_sequence"] == route["from_stop_sequence"]
                )
                live_stop_index = next(
                    (
                        index
                        for index, route_stop in enumerate(route_stops)
                        if (
                            has_live_data
                            and route_stop["stop_sequence"]
                            == trip["last_stop_sequence"]
                        )
                    ),
                    None,
                )
                is_live_report = (
                    has_live_data
                    and live_stop_index is not None
                    and crossed_at_local is not None
                )
                estimated_stop_datetimes = []
                live_delay_minutes = 0
                if is_live_report:
                    live_stop = route_stops[live_stop_index]
                    scheduled_live_stop_dt = origin_departure_dt + timedelta(
                        minutes=live_stop["mins_from_origin"]
                    )
                    live_delay_minutes = int(
                        (
                            crossed_at_local - scheduled_live_stop_dt
                        ).total_seconds()
                        // 60
                    )

                for index, route_stop in enumerate(route_stops):
                    scheduled_stop_dt = origin_departure_dt + timedelta(
                        minutes=route_stop["mins_from_origin"]
                    )
                    if is_live_report and index <= live_stop_index:
                        minutes_before_live_stop = (
                            route_stops[live_stop_index]["mins_from_origin"]
                            - route_stop["mins_from_origin"]
                        )
                        estimated_stop_dt = crossed_at_local - timedelta(
                            minutes=minutes_before_live_stop
                        )
                    elif is_live_report:
                        segment_minutes = (
                            route_stop["mins_from_origin"]
                            - route_stops[live_stop_index]["mins_from_origin"]
                        )
                        estimated_stop_dt = crossed_at_local + timedelta(
                            minutes=segment_minutes
                        )
                    else:
                        estimated_stop_dt = scheduled_stop_dt
                    estimated_stop_datetimes.append(estimated_stop_dt)

                trip_started_today = (
                    bool(estimated_stop_datetimes)
                    and estimated_stop_datetimes[0].date() == now_ist.date()
                    and estimated_stop_datetimes[0] <= now_ist
                )
                if (
                    route_stops
                    and estimated_stop_datetimes[-1] <= now_ist
                    and trip_started_today
                ):
                    trip_state = "completed"
                elif estimated_stop_datetimes and estimated_stop_datetimes[0] <= now_ist:
                    trip_state = "en_route"
                else:
                    trip_state = "scheduled"

                is_live = is_live_report
                delay_mins = live_delay_minutes if is_live_report else 0
                confirmations = (
                    trip["confirmations"] if is_live_report else 0
                )
                status_source = (
                    "verified_driver"
                    if is_live_report and trip["source_type"] == "verified_driver"
                    else "crowd_checkin"
                    if is_live_report
                    else "scheduled"
                )
                last_crossed_stop_name = (
                    trip["last_crossed_stop_name"] if is_live_report else None
                )
                last_crossed_stop_name_ml = (
                    trip["last_crossed_stop_name_ml"] if is_live_report else None
                )
                last_crossed_time = (
                    crossed_at_local.strftime("%H:%M")
                    if is_live_report
                    else None
                )
                stops_away = (
                    route["from_stop_sequence"] - trip["last_stop_sequence"]
                    if (
                        is_live_report
                        and trip["last_stop_sequence"]
                        <= route["from_stop_sequence"]
                    )
                    else None
                )
                stop_timeline = []
                for index, route_stop in enumerate(route_stops):
                    scheduled_stop_dt = origin_departure_dt + timedelta(
                        minutes=route_stop["mins_from_origin"]
                    )
                    estimated_stop_dt = estimated_stop_datetimes[index]
                    estimated_time = estimated_stop_dt.strftime("%H:%M")
                    scheduled_time = scheduled_stop_dt.strftime("%H:%M")
                    stop_name_en = route_stop["stop_name_en"]
                    stop_name_ml = route_stop["stop_name_ml"] or stop_name_en
                    passed = estimated_stop_dt <= now_ist
                    mins_away = int(
                        (estimated_stop_dt - now_ist).total_seconds() // 60
                    )
                    eta_suffix_en = ""
                    eta_suffix_ml = ""
                    if not passed and 0 < mins_away <= 60 and index not in {
                        0,
                        len(route_stops) - 1,
                    }:
                        eta_suffix_en = f" • in {mins_away} min"
                        eta_suffix_ml = f" • {mins_away} മിനിറ്റിനകം"

                    if index == 0:
                        status_text = (
                            f"Started from {stop_name_en} at {estimated_time}"
                            if passed
                            else f"Starts from {stop_name_en} at {estimated_time}"
                        )
                        status_text_ml = (
                            f"{stop_name_ml}-ൽ നിന്ന് {estimated_time}-ന് പുറപ്പെട്ടു"
                            if passed
                            else f"{stop_name_ml}-ൽ നിന്ന് {estimated_time}-ന് പുറപ്പെടും"
                        )
                    elif index == len(route_stops) - 1:
                        status_text = (
                            f"Arrived at {stop_name_en} at {estimated_time}"
                            if passed
                            else f"ETA {estimated_time}"
                        )
                        status_text_ml = (
                            f"{stop_name_ml}-ൽ {estimated_time}-ന് എത്തിച്ചേർന്നു"
                            if passed
                            else f"എത്തിച്ചേരുന്ന സമയം {estimated_time}"
                        )
                    elif passed:
                        status_text = f"Passed {stop_name_en} at {estimated_time}"
                        status_text_ml = (
                            f"{stop_name_ml} {estimated_time}-ന് കടന്നു"
                        )
                    else:
                        status_text = f"ETA {estimated_time}{eta_suffix_en}"
                        status_text_ml = (
                            f"എത്തിച്ചേരുന്ന സമയം {estimated_time}{eta_suffix_ml}"
                        )
                    stop_timeline.append(
                        {
                            "stop_id": route_stop["stop_id"],
                            "stop_sequence": route_stop["stop_sequence"],
                            "scheduled_mins_from_origin": route_stop[
                                "mins_from_origin"
                            ],
                            "stop_name_en": stop_name_en,
                            "stop_name_ml": stop_name_ml,
                            "scheduled_time": scheduled_time,
                            "estimated_time": estimated_time,
                            "passed": passed,
                            "mins_away": mins_away if not passed else None,
                            "status_text": status_text,
                            "status_text_ml": status_text_ml,
                        }
                    )

                if trip_state == "completed":
                    final_stop = route_stops[-1]
                    final_arrival_time = estimated_stop_datetimes[-1].strftime(
                        "%H:%M"
                    )
                    progress_headline = (
                        f"Arrived at {final_stop['stop_name_en']} "
                        f"at {final_arrival_time}"
                    )
                    progress_headline_ml = (
                        f"{final_stop['stop_name_ml'] or final_stop['stop_name_en']}-ൽ "
                        f"{final_arrival_time}-ന് എത്തിച്ചേർന്നു"
                    )
                elif is_live_report:
                    crossed_stop = route_stops[live_stop_index]
                    crossed_name_en = crossed_stop["stop_name_en"]
                    crossed_name_ml = (
                        crossed_stop["stop_name_ml"] or crossed_name_en
                    )
                    action_en = "Started from" if live_stop_index == 0 else "Passed"
                    if live_stop_index == 0:
                        progress_headline = (
                            f"{action_en} {crossed_name_en} at {last_crossed_time}"
                        )
                        progress_headline_ml = (
                            f"{crossed_name_ml}-ൽ നിന്ന് {last_crossed_time}-ന് "
                            "പുറപ്പെട്ടു"
                        )
                    else:
                        progress_headline = (
                            f"{action_en} {crossed_name_en} at {last_crossed_time}"
                        )
                        progress_headline_ml = (
                            f"{crossed_name_ml} {last_crossed_time}-ന് കടന്നു"
                        )
                elif trip_state == "en_route":
                    passed_indices = [
                        index
                        for index, stop in enumerate(stop_timeline)
                        if stop["passed"]
                    ]
                    last_passed_index = passed_indices[-1]
                    last_passed_stop = stop_timeline[last_passed_index]
                    if last_passed_index == 0:
                        progress_headline = (
                            f"Started from {last_passed_stop['stop_name_en']} "
                            f"at {last_passed_stop['estimated_time']}"
                        )
                        progress_headline_ml = (
                            f"{last_passed_stop['stop_name_ml']}-ൽ നിന്ന് "
                            f"{last_passed_stop['estimated_time']}-ന് പുറപ്പെട്ടു"
                        )
                    else:
                        progress_headline = (
                            f"Passed {last_passed_stop['stop_name_en']} at "
                            f"{last_passed_stop['estimated_time']} (Scheduled)"
                        )
                        progress_headline_ml = (
                            f"{last_passed_stop['stop_name_ml']} "
                            f"{last_passed_stop['estimated_time']}-ന് കടന്നു (ഷെഡ്യൂൾ)"
                        )
                else:
                    origin_stop = route_stops[0]
                    origin_time = estimated_stop_datetimes[0].strftime("%H:%M")
                    progress_headline = (
                        f"Starts from {origin_stop['stop_name_en']} at {origin_time}"
                    )
                    progress_headline_ml = (
                        f"{origin_stop['stop_name_ml'] or origin_stop['stop_name_en']}-ൽ "
                        f"നിന്ന് {origin_time}-ന് പുറപ്പെടും"
                    )

                live_eta_dt = estimated_stop_datetimes[from_stop_index]
                live_eta = (
                    live_eta_dt.strftime("%H:%M")
                    if is_live_report
                    else scheduled_arrival
                )
                if is_live_report:
                    status = (
                        "On Route"
                        if live_stop_index <= from_stop_index
                        else "Departed"
                    )
                else:
                    status = (
                        "Departed"
                        if now_ist
                        > scheduled_arrival_dt + timedelta(minutes=30)
                        else "Scheduled"
                    )

                effective_arrival_dt = (
                    live_eta_dt if is_live_report else scheduled_arrival_dt
                )

                is_past_today = (
                    effective_arrival_dt < now_ist - timedelta(minutes=15)
                )
                if not include_past and not full_timetable:
                    if trip_state == "completed":
                        continue
                    elif status == "Departed":
                        departed_at_dt = (
                            crossed_at_local
                            if is_live_report
                            else scheduled_arrival_dt
                        )
                        if not (
                            now_ist - timedelta(minutes=10)
                            <= departed_at_dt
                            <= now_ist
                        ):
                            continue
                    elif is_past_today:
                        continue

                arrival = {
                    "trip_id": trip["trip_id"],
                    "route_number": route["route_number"],
                    "route_name_en": route["name_en"],
                    "route_name_ml": route["name_ml"],
                    "mode": route["mode"],
                    "vehicle_reg": trip["vehicle_reg"],
                    "scheduled_arrival": scheduled_arrival,
                    "scheduled_departure": scheduled_arrival,
                    "final_destination_id": route["final_stop_id"],
                    "final_destination_en": route["final_destination_en"],
                    "final_destination_ml": route["final_destination_ml"],
                    "final_arrival_time": estimated_stop_datetimes[-1].strftime(
                        "%H:%M"
                    ),
                    "full_day_timetable": full_timetable,
                    "live_eta": live_eta,
                    "is_live": is_live,
                    "delay_mins": delay_mins,
                    "last_crossed_stop_name": last_crossed_stop_name,
                    "last_crossed_stop_name_ml": last_crossed_stop_name_ml,
                    "last_crossed_time": last_crossed_time,
                    "stops_away": stops_away,
                    "delay_minutes": int(delay_mins or 0),
                    "status_source": status_source,
                    "stop_timeline": stop_timeline,
                    "progress_headline": progress_headline,
                    "progress_headline_ml": progress_headline_ml,
                    "is_live_report": is_live_report,
                    "trip_state": trip_state,
                    "confirmations": confirmations,
                    "status": status,
                }
                if include_past or full_timetable:
                    arrival["is_past_today"] = is_past_today

                arrivals.append(
                    (
                        effective_arrival_dt,
                        arrival,
                    )
                )
    finally:
        connection.close()

    return [
        arrival
        for _, arrival in sorted(arrivals, key=lambda item: item[0])
    ]


if __name__ == "__main__":
    print(ascii(get_upcoming_arrivals(from_stop_id=2, to_stop_id=3)))
    print(
        submit_crowd_checkin(
            trip_id=1, stop_id=3, user_lat=9.5000, user_lon=76.3300
        )
    )
    print(
        submit_crowd_checkin(
            trip_id=1,
            stop_id=2,
            user_lat=9.6845,
            user_lon=76.3364,
            device_id=f"smoke-test-{datetime.now(IST).timestamp()}",
        )
    )
