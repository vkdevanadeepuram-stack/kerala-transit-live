import hashlib
import hmac
import ipaddress
import math
import os
import secrets
import sqlite3
import threading
import time

import uvicorn
import tracker_engine
from db_client import get_connection
from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator


DB_PATH = tracker_engine.DEFAULT_DB_PATH
_CHECKIN_INTERVAL_SECONDS = 30.0
_MAX_RATE_LIMIT_KEYS = 10000
_RATE_LIMIT_SCHEMA_LOCK = threading.Lock()
_RATE_LIMIT_SCHEMA_PATHS = set()
_RATE_LIMIT_TABLE_SQL = """
    CREATE TABLE IF NOT EXISTS checkin_rate_limits (
        rate_key TEXT PRIMARY KEY,
        checked_at REAL NOT NULL,
        request_token TEXT NOT NULL
    )
"""
_TRUSTED_PROXY_NETWORKS = tuple(
    ipaddress.ip_network(cidr.strip(), strict=False)
    for cidr in os.environ.get("TRUSTED_PROXY_CIDRS", "").split(",")
    if cidr.strip()
)

app = FastAPI(title="Kerala Hyper-Local Transit API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://saathi-transit.pages.dev",
        "https://kerala-transit-live.pages.dev",
        "https://transit.saathiworld.in",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ],
    allow_origin_regex=r"https://.*\.(?:pages\.dev|saathiworld\.in)",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CheckinRequest(BaseModel):
    trip_id: int = Field(..., gt=0)
    stop_id: int = Field(..., gt=0)
    user_lat: float = Field(..., ge=-90.0, le=90.0)
    user_lon: float = Field(..., ge=-180.0, le=180.0)
    device_id: str = Field(default="anonymous", max_length=64)

    @field_validator("user_lat", "user_lon")
    @classmethod
    def coordinates_must_be_finite(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("Coordinates must be finite numbers")
        return value


def enforce_checkin_rate_limit(device_id: str, ip_hash: str) -> None:
    now = time.time()
    cutoff = now - _CHECKIN_INTERVAL_SECONDS
    device_identity = (
        f"anonymous:{ip_hash}" if device_id == "anonymous" else device_id
    )
    device_key = "device:" + hashlib.sha256(
        device_identity.encode("utf-8")
    ).hexdigest()
    ip_key = "ip:" + ip_hash
    request_token = secrets.token_hex(16)
    connection = get_connection(DB_PATH)
    try:
        with _RATE_LIMIT_SCHEMA_LOCK:
            if DB_PATH not in _RATE_LIMIT_SCHEMA_PATHS:
                connection.execute(_RATE_LIMIT_TABLE_SQL)
                connection.execute(
                    "CREATE INDEX IF NOT EXISTS "
                    "idx_checkin_rate_limits_checked_at "
                    "ON checkin_rate_limits(checked_at)"
                )
                connection.commit()
                _RATE_LIMIT_SCHEMA_PATHS.add(DB_PATH)

        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            "DELETE FROM checkin_rate_limits WHERE checked_at <= ?",
            (cutoff,),
        )
        ip_cursor = connection.execute(
            """
            INSERT INTO checkin_rate_limits (rate_key, checked_at, request_token)
            SELECT ?, ?, ?
            WHERE (
                SELECT COUNT(*) FROM checkin_rate_limits
            )
            + CASE WHEN EXISTS (
                SELECT 1 FROM checkin_rate_limits WHERE rate_key = ?
            ) THEN 0 ELSE 1 END
            + CASE WHEN EXISTS (
                SELECT 1 FROM checkin_rate_limits WHERE rate_key = ?
            ) THEN 0 ELSE 1 END <= ?
            ON CONFLICT(rate_key) DO UPDATE SET
                checked_at = excluded.checked_at,
                request_token = excluded.request_token
            WHERE checkin_rate_limits.checked_at <= ?
            """,
            (
                ip_key,
                now,
                request_token,
                ip_key,
                device_key,
                _MAX_RATE_LIMIT_KEYS,
                cutoff,
            ),
        )
        device_cursor = connection.execute(
            """
            INSERT INTO checkin_rate_limits (rate_key, checked_at, request_token)
            SELECT ?, ?, ?
            WHERE EXISTS (
                SELECT 1 FROM checkin_rate_limits
                WHERE rate_key = ? AND request_token = ?
            )
              AND ((
                  SELECT COUNT(*) FROM checkin_rate_limits
              ) < ? OR EXISTS (
                  SELECT 1 FROM checkin_rate_limits
                  WHERE rate_key = ?
              ))
            ON CONFLICT(rate_key) DO UPDATE SET
                checked_at = excluded.checked_at,
                request_token = excluded.request_token
            WHERE checkin_rate_limits.checked_at <= ?
            """,
            (
                device_key,
                now,
                request_token,
                ip_key,
                request_token,
                _MAX_RATE_LIMIT_KEYS,
                device_key,
                cutoff,
            ),
        )
        connection.execute(
            """
            DELETE FROM checkin_rate_limits
            WHERE rate_key = ? AND request_token = ?
              AND NOT EXISTS (
                  SELECT 1 FROM checkin_rate_limits
                  WHERE rate_key = ? AND request_token = ?
              )
            """,
            (ip_key, request_token, device_key, request_token),
        )
        connection.commit()
        if ip_cursor.rowcount != 1 or device_cursor.rowcount != 1:
            raise HTTPException(
                status_code=429,
                detail=(
                    "Check-ins are limited to one per device and client IP "
                    "every 30 seconds"
                ),
            )
    except Exception:
        if connection.in_transaction:
            connection.rollback()
        raise
    finally:
        connection.close()


def get_client_ip_hash(request: Request) -> str:
    client_host = request.client.host if request.client is not None else ""
    try:
        peer_ip = ipaddress.ip_address(client_host)
    except ValueError as error:
        raise HTTPException(
            status_code=400, detail="Could not determine client IP"
        ) from error

    client_ip = peer_ip
    peer_is_trusted = any(
        network.version == peer_ip.version and peer_ip in network
        for network in _TRUSTED_PROXY_NETWORKS
    )
    if peer_is_trusted:
        forwarded_for = request.headers.get("x-forwarded-for")
        if not forwarded_for:
            raise HTTPException(
                status_code=400,
                detail="Trusted proxy did not provide X-Forwarded-For",
            )
        forwarded_ips = []
        for candidate in forwarded_for.split(","):
            try:
                forwarded_ips.append(ipaddress.ip_address(candidate.strip()))
            except ValueError as error:
                raise HTTPException(
                    status_code=400, detail="Invalid X-Forwarded-For address"
                ) from error

        for candidate in reversed([*forwarded_ips, peer_ip]):
            is_trusted = any(
                network.version == candidate.version and candidate in network
                for network in _TRUSTED_PROXY_NETWORKS
            )
            if not is_trusted:
                client_ip = candidate
                break
        else:
            raise HTTPException(
                status_code=400, detail="Could not determine client IP"
            )

    return hashlib.sha256(
        client_ip.compressed.encode("utf-8")
    ).hexdigest()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "kerala-transit"}


@app.get("/stops")
def get_stops() -> list[dict]:
    connection = get_connection(DB_PATH)
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            """
            SELECT stops.stop_id, stops.stop_code, stops.name_en, stops.name_ml,
                   stops.district, stops.lat, stops.lon, stops.stop_type,
                   EXISTS (
                       SELECT 1
                       FROM transit_route_stops AS route_stops
                       JOIN transit_routes AS routes
                         ON routes.route_id = route_stops.route_id
                       WHERE route_stops.stop_id = stops.stop_id
                         AND routes.is_active = 1
                   ) AS has_routes
            FROM transit_stops AS stops
            ORDER BY stops.district, stops.name_en
            """
        ).fetchall()
        stops = [dict(row) for row in rows]
        for stop in stops:
            stop["has_routes"] = bool(stop["has_routes"])
        return stops
    finally:
        connection.close()


@app.get("/arrivals")
def get_arrivals(
    from_stop_id: int = Query(...),
    to_stop_id: int | None = Query(default=None),
    mode: str = Query(default="all"),
    include_past: bool = Query(default=False),
) -> list[dict]:
    if to_stop_id is not None and from_stop_id == to_stop_id:
        raise HTTPException(
            status_code=400,
            detail="Origin and destination stops must be different",
        )
    if mode not in {"all", "bus", "train"}:
        raise HTTPException(
            status_code=422,
            detail="Mode must be one of: all, bus, train",
        )
    return tracker_engine.get_upcoming_arrivals(
        from_stop_id,
        to_stop_id,
        mode_filter=mode,
        include_past=include_past,
        db_path=DB_PATH,
    )


@app.post("/checkin")
def post_checkin(
    payload: CheckinRequest,
    request: Request,
    x_driver_key: str | None = Header(default=None),
) -> dict:
    ip_hash = get_client_ip_hash(request)
    enforce_checkin_rate_limit(payload.device_id, ip_hash)
    configured_driver_key = os.environ.get("VERIFIED_DRIVER_KEY")
    source_type = "crowd_gps"
    if configured_driver_key and x_driver_key:
        if hmac.compare_digest(
            configured_driver_key.encode("utf-8"), x_driver_key.encode("utf-8")
        ):
            source_type = "verified_driver"
    result = tracker_engine.submit_crowd_checkin(
        payload.trip_id,
        payload.stop_id,
        payload.user_lat,
        payload.user_lon,
        device_id=payload.device_id,
        db_path=DB_PATH,
        source_type=source_type,
        reporter_ip_hash=ip_hash,
    )
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result)
    return result


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
