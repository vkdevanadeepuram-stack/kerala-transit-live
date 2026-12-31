import os
import sqlite3

import uvicorn
import tracker_engine
from db_client import get_connection
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel


DB_PATH = tracker_engine.DEFAULT_DB_PATH

app = FastAPI(title="Kerala Hyper-Local Transit API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CheckinRequest(BaseModel):
    trip_id: int
    stop_id: int
    user_lat: float
    user_lon: float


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
) -> list[dict]:
    if from_stop_id == to_stop_id:
        raise HTTPException(
            status_code=400,
            detail="Origin and destination stops must be different",
        )
    return tracker_engine.get_upcoming_arrivals(
        from_stop_id, to_stop_id, db_path=DB_PATH
    )


@app.post("/checkin")
def post_checkin(payload: CheckinRequest) -> dict:
    result = tracker_engine.submit_crowd_checkin(
        payload.trip_id,
        payload.stop_id,
        payload.user_lat,
        payload.user_lon,
        db_path=DB_PATH,
    )
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result)
    return result


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
