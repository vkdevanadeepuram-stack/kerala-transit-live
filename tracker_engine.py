import math
import sqlite3
from datetime import datetime, timedelta, timezone


from db_client import DEFAULT_DB_PATH, get_connection


IST = timezone(timedelta(hours=5, minutes=30))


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
    db_path: str = DEFAULT_DB_PATH,
) -> dict:
    """Validate and record a crowd GPS check-in for a trip stop."""
    now_ist = datetime.now(IST)
    service_date = now_ist.strftime("%Y-%m-%d")

    connection = get_connection(db_path)
    try:
        connection.row_factory = sqlite3.Row
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT t.route_id, t.departure_time, rs.mins_from_origin,
                   s.lat, s.lon
            FROM transit_trips AS t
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

        cursor.execute(
            """
            SELECT last_stop_id, crossed_at, confirmations
            FROM transit_live_status
            WHERE trip_id = ? AND service_date = ?
            """,
            (trip_id, service_date),
        )
        live_status = cursor.fetchone()

        if (
            live_status is not None
            and live_status["last_stop_id"] == stop_id
            and abs(
                (
                    now_ist
                    - datetime.fromisoformat(live_status["crossed_at"])
                ).total_seconds()
            )
            <= 10 * 60
        ):
            cursor.execute(
                """
                UPDATE transit_live_status
                SET confirmations = confirmations + 1
                WHERE trip_id = ? AND service_date = ?
                """,
                (trip_id, service_date),
            )
        else:
            cursor.execute(
                """
                INSERT OR REPLACE INTO transit_live_status
                    (trip_id, service_date, last_stop_id, crossed_at,
                     delay_mins, source_type, confirmations)
                VALUES (?, ?, ?, ?, ?, 'crowd_gps', 1)
                """,
                (trip_id, service_date, stop_id, crossed_at, delay_mins),
            )

        connection.commit()
    finally:
        connection.close()

    return {
        "success": True,
        "trip_id": trip_id,
        "stop_id": stop_id,
        "delay_mins": delay_mins,
        "distance_m": round(distance, 1),
    }


def get_upcoming_arrivals(
    from_stop_id: int, to_stop_id: int, db_path: str = DEFAULT_DB_PATH
) -> list[dict]:
    """Return scheduled and live arrival estimates between two route stops."""
    if from_stop_id == to_stop_id:
        return []

    now_ist = datetime.now(IST)
    service_date = now_ist.strftime("%Y-%m-%d")
    weekday = now_ist.weekday()
    arrivals = []

    connection = get_connection(db_path)
    try:
        connection.row_factory = sqlite3.Row
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT r.route_id, r.route_number, r.name_en, r.name_ml, r.mode,
                   from_rs.stop_sequence AS from_stop_sequence,
                   from_rs.mins_from_origin AS from_mins_from_origin,
                   to_rs.stop_sequence AS to_stop_sequence
            FROM transit_routes AS r
            JOIN transit_route_stops AS from_rs
              ON from_rs.route_id = r.route_id AND from_rs.stop_id = ?
            JOIN transit_route_stops AS to_rs
              ON to_rs.route_id = r.route_id AND to_rs.stop_id = ?
            WHERE r.is_active = 1
              AND from_rs.stop_sequence < to_rs.stop_sequence
            """,
            (from_stop_id, to_stop_id),
        )
        routes = cursor.fetchall()

        for route in routes:
            cursor.execute(
                """
                SELECT t.trip_id, t.departure_time, t.days_active, t.vehicle_reg,
                       live.last_stop_id, live.crossed_at, live.delay_mins,
                       live.confirmations,
                       last_rs.stop_sequence AS last_stop_sequence,
                       last_rs.mins_from_origin AS last_mins_from_origin
                FROM transit_trips AS t
                LEFT JOIN transit_live_status AS live
                  ON live.trip_id = t.trip_id AND live.service_date = ?
                LEFT JOIN transit_route_stops AS last_rs
                  ON last_rs.route_id = t.route_id
                 AND last_rs.stop_id = live.last_stop_id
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
                scheduled_arrival_dt = datetime.combine(
                    now_ist.date(), departure_time, tzinfo=IST
                ) + timedelta(minutes=route["from_mins_from_origin"])
                scheduled_arrival = scheduled_arrival_dt.strftime("%H:%M")

                has_live_data = trip["last_stop_id"] is not None
                if (
                    has_live_data
                    and trip["last_stop_sequence"] is not None
                    and trip["last_stop_sequence"] <= route["from_stop_sequence"]
                ):
                    live_eta_dt = datetime.fromisoformat(
                        trip["crossed_at"]
                    ) + timedelta(
                        minutes=(
                            route["from_mins_from_origin"]
                            - trip["last_mins_from_origin"]
                        )
                    )
                    live_eta = live_eta_dt.strftime("%H:%M")
                    is_live = True
                    delay_mins = trip["delay_mins"]
                    confirmations = trip["confirmations"]
                    status = "On Route"
                elif (
                    has_live_data
                    and trip["last_stop_sequence"] is not None
                    and trip["last_stop_sequence"] > route["from_stop_sequence"]
                ):
                    live_eta = scheduled_arrival
                    is_live = True
                    delay_mins = trip["delay_mins"]
                    confirmations = trip["confirmations"]
                    status = "Departed"
                else:
                    live_eta = scheduled_arrival
                    is_live = False
                    delay_mins = 0
                    confirmations = 0
                    status = "Scheduled"

                arrivals.append(
                    {
                        "trip_id": trip["trip_id"],
                        "route_number": route["route_number"],
                        "route_name_en": route["name_en"],
                        "route_name_ml": route["name_ml"],
                        "mode": route["mode"],
                        "vehicle_reg": trip["vehicle_reg"],
                        "scheduled_arrival": scheduled_arrival,
                        "live_eta": live_eta,
                        "is_live": is_live,
                        "delay_mins": delay_mins,
                        "confirmations": confirmations,
                        "status": status,
                    }
                )
    finally:
        connection.close()

    return sorted(arrivals, key=lambda arrival: arrival["live_eta"])


if __name__ == "__main__":
    print(ascii(get_upcoming_arrivals(from_stop_id=2, to_stop_id=3)))
    print(
        submit_crowd_checkin(
            trip_id=1, stop_id=3, user_lat=9.5000, user_lon=76.3300
        )
    )
    print(
        submit_crowd_checkin(
            trip_id=1, stop_id=2, user_lat=9.6845, user_lon=76.3364
        )
    )
