from fastapi import FastAPI, UploadFile, File
from fastapi.responses import JSONResponse
from io import BytesIO
import fitdecode
import os

app = FastAPI()

def field_dict(frame):
    return {field.name: field.value for field in frame.fields}

def iso(value):
    return value.isoformat() if hasattr(value, "isoformat") else value

def parse_fit_file(file_bytes: bytes, file_name: str) -> dict:
    activity_data = {}
    laps = []
    heart_rate_records = []
    first_record_timestamp = None

    fit_file = fitdecode.FitReader(BytesIO(file_bytes))

    for frame in fit_file:
        if not hasattr(frame, "name") or not hasattr(frame, "fields"):
            continue

        data = field_dict(frame)

        if frame.name == "session":
            activity_data["sport_type"] = str(data.get("sport")) if data.get("sport") is not None else None
            activity_data["total_distance_m"] = data.get("total_distance")
            activity_data["moving_time_s"] = data.get("total_timer_time")
            activity_data["avg_heart_rate"] = data.get("avg_heart_rate")
            activity_data["max_heart_rate"] = data.get("max_heart_rate")
            activity_data["avg_speed"] = data.get("enhanced_avg_speed") or data.get("avg_speed")
            activity_data["start_date"] = iso(data.get("start_time"))

        elif frame.name == "lap":
            lap = {
                "lap_index": data.get("message_index"),
                "start_time": iso(data.get("start_time")),
                "total_distance_m": data.get("total_distance"),
                "avg_heart_rate": data.get("avg_heart_rate"),
                "max_heart_rate": data.get("max_heart_rate"),
                "min_heart_rate": data.get("min_heart_rate"),
                "avg_cadence": data.get("avg_cadence"),
                "max_cadence": data.get("max_cadence"),
                "enhanced_avg_speed": data.get("enhanced_avg_speed"),
                "enhanced_max_speed": data.get("enhanced_max_speed"),
            }
            laps.append(lap)

        elif frame.name == "record":
            timestamp = data.get("timestamp")
            heart_rate = data.get("heart_rate")

            if first_record_timestamp is None and timestamp is not None:
                first_record_timestamp = timestamp

            if timestamp is not None and heart_rate is not None:
                heart_rate_records.append({
                    "timestamp": iso(timestamp),
                    "heart_rate": heart_rate
                })

    if not activity_data.get("start_date") and first_record_timestamp:
        activity_data["start_date"] = iso(first_record_timestamp)

    activity_id = os.path.splitext(file_name)[0]

    activity_data["activity_id"] = activity_id
    activity_data["activity_name"] = activity_id
    activity_data["file_name"] = file_name

    for lap in laps:
        lap["activity_id"] = activity_id

    for record in heart_rate_records:
        record["activity_id"] = activity_id

    return {
        "activity": activity_data,
        "laps": laps,
        "heart_rate_records": heart_rate_records
    }

@app.post("/parse-fit")
async def parse_fit(file: UploadFile = File(...)):
    try:
        file_bytes = await file.read()

        if not file_bytes:
            return JSONResponse(status_code=400, content={"error": "Archivo vacío"})

        result = parse_fit_file(file_bytes, file.filename)

        return JSONResponse(status_code=200, content=result)

    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@app.get("/health")
async def health():
    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
