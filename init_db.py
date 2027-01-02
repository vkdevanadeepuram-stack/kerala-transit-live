from datetime import datetime, timezone, timedelta

from db_client import DEFAULT_DB_PATH, get_connection


DB_NAME = DEFAULT_DB_PATH
IST = timezone(timedelta(hours=5, minutes=30))


def ensure_trip_uniqueness(connection):
    cursor = connection.cursor()
    table_row = cursor.execute(
        "SELECT sql FROM sqlite_master "
        "WHERE type = 'table' AND name = 'transit_trips'"
    ).fetchone()
    if table_row is None:
        return

    table_sql = "".join(
        str(table_row[0] or "").lower().replace('"', "").split()
    )
    unique_indexes = set()
    for index_row in cursor.execute(
        "PRAGMA index_list('transit_trips')"
    ).fetchall():
        if not index_row[2]:
            continue
        index_name = str(index_row[1]).replace('"', '""')
        index_columns = tuple(
            row[2]
            for row in cursor.execute(
                f'PRAGMA index_info("{index_name}")'
            ).fetchall()
        )
        unique_indexes.add(index_columns)

    old_unique_key = ("route_id", "departure_time", "vehicle_reg")
    new_unique_key = (
        "route_id",
        "departure_time",
        "days_active",
        "vehicle_reg",
    )
    has_old_unique_key = (
        "unique(route_id,departure_time,vehicle_reg)" in table_sql
        or old_unique_key in unique_indexes
    )
    has_new_unique_key = (
        "unique(route_id,departure_time,days_active,vehicle_reg)" in table_sql
        or new_unique_key in unique_indexes
    )
    if has_new_unique_key and not has_old_unique_key:
        return

    live_status_columns = {
        row[1]
        for row in cursor.execute(
            "PRAGMA table_info('transit_live_status')"
        ).fetchall()
    }
    try:
        cursor.execute("BEGIN")
        cursor.execute("DROP TABLE IF EXISTS transit_live_status_migration")
        cursor.execute("DROP TABLE IF EXISTS transit_trips_migration")
        cursor.execute(
            """
            CREATE TABLE transit_trips_migration (
                trip_id INTEGER PRIMARY KEY AUTOINCREMENT,
                route_id INTEGER NOT NULL
                    REFERENCES transit_routes(route_id) ON DELETE CASCADE,
                departure_time TEXT NOT NULL,
                days_active TEXT DEFAULT '1111111',
                vehicle_reg TEXT,
                status TEXT DEFAULT 'scheduled',
                UNIQUE(route_id, departure_time, days_active, vehicle_reg)
            )
            """
        )
        cursor.execute(
            """
            INSERT INTO transit_trips_migration
                (trip_id, route_id, departure_time, days_active,
                 vehicle_reg, status)
            SELECT trip_id, route_id, departure_time,
                   COALESCE(days_active, '1111111'), vehicle_reg, status
            FROM transit_trips
            """
        )
        if live_status_columns:
            cursor.execute(
                """
                CREATE TABLE transit_live_status_migration (
                    status_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    trip_id INTEGER NOT NULL
                        REFERENCES transit_trips_migration(trip_id)
                        ON DELETE CASCADE,
                    service_date TEXT NOT NULL,
                    last_stop_id INTEGER NOT NULL
                        REFERENCES transit_stops(stop_id),
                    crossed_at TEXT NOT NULL,
                    delay_mins INTEGER DEFAULT 0,
                    source_type TEXT DEFAULT 'crowd_gps',
                    confirmations INTEGER DEFAULT 1,
                    reporter_ids_json TEXT DEFAULT '[]',
                    UNIQUE(trip_id, service_date)
                )
                """
            )
            live_status_fields = (
                "status_id",
                "trip_id",
                "service_date",
                "last_stop_id",
                "crossed_at",
                "delay_mins",
                "source_type",
                "confirmations",
                "reporter_ids_json",
            )
            missing_live_status_fields = set(live_status_fields[:-1]) - (
                live_status_columns
            )
            if missing_live_status_fields:
                raise RuntimeError(
                    "Cannot migrate transit_live_status; missing columns: "
                    + ", ".join(sorted(missing_live_status_fields))
                )
            live_status_select = ", ".join(
                field
                if field in live_status_columns
                else "'[]'"
                for field in live_status_fields
            )
            cursor.execute(
                "INSERT INTO transit_live_status_migration "
                f"({', '.join(live_status_fields)}) "
                f"SELECT {live_status_select} FROM transit_live_status"
            )
            cursor.execute("DROP TABLE transit_live_status")
        cursor.execute("DROP TABLE transit_trips")
        cursor.execute(
            "ALTER TABLE transit_trips_migration RENAME TO transit_trips"
        )
        if live_status_columns:
            cursor.execute(
                "ALTER TABLE transit_live_status_migration "
                "RENAME TO transit_live_status"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_live_date "
                "ON transit_live_status(service_date, trip_id)"
            )
        connection.commit()
    except Exception:
        connection.rollback()
        raise


def create_schema(cursor):
    cursor.executescript("""
    PRAGMA foreign_keys = ON;

    -- 1. Master Stops (Reusable across routes & future civic modules)
    CREATE TABLE IF NOT EXISTS transit_stops (
        stop_id INTEGER PRIMARY KEY AUTOINCREMENT,
        stop_code TEXT UNIQUE NOT NULL,
        name_en TEXT NOT NULL,
        name_ml TEXT,
        district TEXT NOT NULL,
        pincode TEXT,
        lat REAL NOT NULL,
        lon REAL NOT NULL,
        stop_type TEXT DEFAULT 'bus_stop', -- bus_stop, rail_station, jetty
        meta_json TEXT DEFAULT '{}'
    );

    -- 2. Routes (Buses, Trains, Ferries)
    CREATE TABLE IF NOT EXISTS transit_routes (
        route_id INTEGER PRIMARY KEY AUTOINCREMENT,
        route_number TEXT UNIQUE NOT NULL,
        name_en TEXT NOT NULL,
        name_ml TEXT,
        mode TEXT NOT NULL, -- ksrtc, private_bus, rail, ferry
        origin_stop_id INTEGER REFERENCES transit_stops(stop_id),
        dest_stop_id INTEGER REFERENCES transit_stops(stop_id),
        is_active INTEGER DEFAULT 1,
        meta_json TEXT DEFAULT '{}'
    );

    -- 3. Route-Stop Mapping (Ordered sequence & baseline travel times)
    CREATE TABLE IF NOT EXISTS transit_route_stops (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        route_id INTEGER NOT NULL REFERENCES transit_routes(route_id) ON DELETE CASCADE,
        stop_id INTEGER NOT NULL REFERENCES transit_stops(stop_id),
        stop_sequence INTEGER NOT NULL,
        distance_km REAL DEFAULT 0.0,
        mins_from_origin INTEGER NOT NULL,
        UNIQUE(route_id, stop_sequence),
        UNIQUE(route_id, stop_id)
    );

    -- 4. Scheduled Trips (Baseline timetable + optional vehicle tracking)
    CREATE TABLE IF NOT EXISTS transit_trips (
        trip_id INTEGER PRIMARY KEY AUTOINCREMENT,
        route_id INTEGER NOT NULL REFERENCES transit_routes(route_id) ON DELETE CASCADE,
        departure_time TEXT NOT NULL, -- Format: 'HH:MM' (24-hour IST)
        days_active TEXT DEFAULT '1111111', -- Mon to Sun bitmask
        vehicle_reg TEXT, -- Optional e.g., 'KL-15-9876'
        status TEXT DEFAULT 'scheduled', -- scheduled, cancelled, diverted
        UNIQUE(route_id, departure_time, days_active, vehicle_reg)
    );

    -- 5. Live Status & Crowd Check-ins
    CREATE TABLE IF NOT EXISTS transit_live_status (
        status_id INTEGER PRIMARY KEY AUTOINCREMENT,
        trip_id INTEGER NOT NULL REFERENCES transit_trips(trip_id) ON DELETE CASCADE,
        service_date TEXT NOT NULL, -- Format: 'YYYY-MM-DD'
        last_stop_id INTEGER NOT NULL REFERENCES transit_stops(stop_id),
        crossed_at TEXT NOT NULL, -- ISO 8601 timestamp with +05:30
        delay_mins INTEGER DEFAULT 0,
        source_type TEXT DEFAULT 'crowd_gps', -- crowd_gps, automated_feed, operator
        confirmations INTEGER DEFAULT 1,
        reporter_ids_json TEXT DEFAULT '[]',
        UNIQUE(trip_id, service_date)
    );

    -- Indexes for fast statewide lookups
    CREATE INDEX IF NOT EXISTS idx_stops_district ON transit_stops(district);
    CREATE INDEX IF NOT EXISTS idx_route_stops_route ON transit_route_stops(route_id, stop_sequence);
    CREATE INDEX IF NOT EXISTS idx_live_date ON transit_live_status(service_date, trip_id);
    CREATE TABLE IF NOT EXISTS checkin_rate_limits (
        rate_key TEXT PRIMARY KEY,
        checked_at REAL NOT NULL,
        request_token TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_checkin_rate_limits_checked_at
        ON checkin_rate_limits(checked_at);
    """)
    try:
        cursor.execute(
            "ALTER TABLE transit_live_status "
            "ADD COLUMN reporter_ids_json TEXT DEFAULT '[]'"
        )
    except Exception as error:
        if "duplicate column name" not in str(error).lower():
            raise
    ensure_trip_uniqueness(cursor.connection)

def seed_sample_data(cursor):
    # 1. Insert sample stops along NH-66 (Alappuzha -> Cherthala -> Vyttila)
    stops = [
        ("ALP-KSRTC", "Alappuzha KSRTC Stand", "ആലപ്പുഴ കെ.എസ്.ആർ.ടി.സി", "Alappuzha", "688001", 9.4981, 76.3388, "bus_stop"),
        ("CTL-STAND", "Cherthala Bus Stand", "ചേർത്തല ബസ് സ്റ്റാൻഡ്", "Alappuzha", "688524", 9.6845, 76.3364, "bus_stop"),
        ("VYT-HUB", "Vyttila Mobility Hub", "വൈറ്റില മൊബിലിറ്റി ഹബ്", "Ernakulam", "682019", 9.9685, 76.3182, "bus_stop")
    ]
    cursor.executemany("""
        INSERT OR IGNORE INTO transit_stops (stop_code, name_en, name_ml, district, pincode, lat, lon, stop_type)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, stops)

    # Fetch reliable stop IDs dynamically
    cursor.execute("SELECT stop_code, stop_id FROM transit_stops")
    stop_map = dict(cursor.fetchall())

    # 2. Create sample route
    cursor.execute("""
        INSERT OR IGNORE INTO transit_routes (route_number, name_en, name_ml, mode, origin_stop_id, dest_stop_id)
        VALUES ('FP-101', 'Alappuzha - Ernakulam Fast Passenger', 'ആലപ്പുഴ - എറണാകുളം ഫാസ്റ്റ് പാസഞ്ചർ', 'ksrtc', ?, ?)
    """, (stop_map["ALP-KSRTC"], stop_map["VYT-HUB"]))

    cursor.execute("SELECT route_id FROM transit_routes WHERE route_number = 'FP-101'")
    route_id = cursor.fetchone()[0]

    # 3. Map stops with stop_sequence, distance_km, and mins_from_origin
    route_stops = [
        (route_id, stop_map["ALP-KSRTC"], 1, 0.0, 0),    # Stop 1: Alappuzha (0 mins)
        (route_id, stop_map["CTL-STAND"], 2, 22.5, 35),  # Stop 2: Cherthala (35 mins)
        (route_id, stop_map["VYT-HUB"],   3, 54.0, 85)   # Stop 3: Vyttila (85 mins)
    ]
    cursor.executemany("""
        INSERT OR IGNORE INTO transit_route_stops (route_id, stop_id, stop_sequence, distance_km, mins_from_origin)
        VALUES (?, ?, ?, ?, ?)
    """, route_stops)

    # 4. Add a morning trip
    cursor.execute("""
        INSERT OR IGNORE INTO transit_trips (route_id, departure_time, vehicle_reg)
        VALUES (?, '08:00', 'KL-15-9876')
    """, (route_id,))

    cursor.execute("""
        SELECT trip_id
        FROM transit_trips
        WHERE route_id = ? AND departure_time = '08:00' AND vehicle_reg = 'KL-15-9876'
    """, (route_id,))
    trip_row = cursor.fetchone()
    if trip_row is None:
        raise RuntimeError("Could not find the seeded KL-15-9876 trip")
    trip_id = trip_row[0]

    # 5. Simulate a live crowd check-in at Cherthala in IST
    now_ist = datetime.now(IST)
    today_ist = now_ist.strftime("%Y-%m-%d")
    crossed_time_ist = now_ist.isoformat(timespec="seconds")

    cursor.execute("""
        INSERT OR REPLACE INTO transit_live_status (trip_id, service_date, last_stop_id, crossed_at, delay_mins, confirmations)
        VALUES (?, ?, ?, ?, 5, 3)
    """, (trip_id, today_ist, stop_map["CTL-STAND"], crossed_time_ist))

if __name__ == "__main__":
    conn = get_connection(DB_NAME)
    cur = conn.cursor()
    create_schema(cur)
    seed_sample_data(cur)
    conn.commit()
    conn.close()
    print(f"Verified database '{DB_NAME}' created and seeded successfully!")
