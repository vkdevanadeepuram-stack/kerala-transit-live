import hashlib
import hmac
import ipaddress
import math
import os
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
_device_checkins = {}
_ip_checkins = {}
_device_checkins_lock = threading.Lock()

app = FastAPI(title="Kerala Hyper-Local Transit API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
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
    now = time.monotonic()
    with _device_checkins_lock:
        device_last_checkin = _device_checkins.get(device_id)
        ip_last_checkin = _ip_checkins.get(ip_hash)
        if any(
            last_checkin is not None
            and now - last_checkin < _CHECKIN_INTERVAL_SECONDS
            for last_checkin in (device_last_checkin, ip_last_checkin)
        ):
            raise HTTPException(
                status_code=429,
                detail=(
                    "Check-ins are limited to one per device and client IP "
                    "every 30 seconds"
                ),
            )
        cutoff = now - _CHECKIN_INTERVAL_SECONDS
        for cache in (_device_checkins, _ip_checkins):
            if len(cache) >= _MAX_RATE_LIMIT_KEYS:
                for key, timestamp in list(cache.items()):
                    if timestamp < cutoff:
                        del cache[key]
        if (
            device_id not in _device_checkins
            and len(_device_checkins) >= _MAX_RATE_LIMIT_KEYS
        ) or (
            ip_hash not in _ip_checkins
            and len(_ip_checkins) >= _MAX_RATE_LIMIT_KEYS
        ):
            raise HTTPException(
                status_code=429,
                detail="Check-in rate limiter is at capacity; retry shortly",
            )
        _device_checkins[device_id] = now
        _ip_checkins[ip_hash] = now


def get_client_ip_hash(request: Request) -> str:
    forwarded_for = request.headers.get("x-forwarded-for")
    forwarded_ips = (
        [candidate.strip() for candidate in forwarded_for.split(",") if candidate.strip()]
        if forwarded_for
        else []
    )
    forwarded_ip = forwarded_ips[-1] if forwarded_ips else ""
    client_host = request.client.host if request.client is not None else ""
    for candidate in (forwarded_ip, client_host):
        if not candidate:
            continue
        try:
            normalized_ip = ipaddress.ip_address(candidate).compressed
        except ValueError:
            continue
        return hashlib.sha256(normalized_ip.encode("utf-8")).hexdigest()
    raise HTTPException(status_code=400, detail="Could not determine client IP")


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
            SELECT stop_id, stop_code, name_en, name_ml, district, lat, lon, stop_type
            FROM transit_stops
            ORDER BY district, name_en
            """
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


@app.get("/arrivals")
def get_arrivals(
    from_stop_id: int = Query(...),
    to_stop_id: int = Query(...),
    mode: str = Query(default="all"),
    include_past: bool = Query(default=False),
) -> list[dict]:
    if from_stop_id == to_stop_id:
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
    )
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result)
    return result


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
