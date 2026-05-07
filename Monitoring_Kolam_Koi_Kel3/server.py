import json
import asyncio
import logging
from datetime import datetime, timezone, timedelta
from collections import defaultdict, deque
from typing import Set

import uvicorn

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
import paho.mqtt.client as mqtt
from pymongo import MongoClient
from pymongo.errors import PyMongoError

try:
    from mqtt_config import (
        BROKER_HOST, BROKER_PORT, KEEPALIVE,
        MQTT_USERNAME, MQTT_PASSWORD,
        TOPIK_SENSOR, TOPIK_ALERT,
        MONGO_URI, DB_NAME, COL_DATA,
    )
    print("[✔] Konfigurasi dimuat dari mqtt_config.py")
except ImportError:
    print("[!] mqtt_config.py tidak ditemukan, menggunakan konfigurasi default")
    BROKER_HOST    = "170.106.137.233"
    BROKER_PORT    = 34423
    KEEPALIVE      = 60
    MQTT_USERNAME  = "c1"
    MQTT_PASSWORD  = "apaan"
    TOPIK_SENSOR   = "kolam/koi/sensor"
    TOPIK_ALERT    = "kolam/koi/alert"
    MONGO_URI      = "mongodb://c1:apaan@170.106.137.233:948/"
    DB_NAME        = "monitoring_kolam_koi"
    COL_DATA       = "kualitas_air"

SERVER_HOST    = "0.0.0.0"
SERVER_PORT    = 8000
HISTORY_SIZE   = 200          
BATAS_BAHAYA   = 100          

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S"
)
log = logging.getLogger(__name__)

latest_data: dict[str, dict] = {}

history: dict[str, deque] = defaultdict(lambda: deque(maxlen=HISTORY_SIZE))

ws_clients: Set[WebSocket] = set()

main_loop: asyncio.AbstractEventLoop | None = None


app = FastAPI(title="Koi Pond Dashboard")


async def broadcast(message: dict):
    if not ws_clients:
        return
    data_str = json.dumps(message, ensure_ascii=False)
    disconnected = set()
    for ws in ws_clients:
        try:
            await ws.send_text(data_str)
        except Exception:
            disconnected.add(ws)
    ws_clients -= disconnected


def broadcast_sync(message: dict):
    if main_loop and not main_loop.is_closed():
        asyncio.run_coroutine_threadsafe(broadcast(message), main_loop)


def on_connect(client, userdata, flags, rc):
    codes = {
        0: "Terhubung",
        1: "Versi protokol ditolak",
        2: "Client ID tidak valid",
        3: "Broker tidak tersedia",
        4: "Username/password salah",
        5: "Tidak diizinkan",
    }
    if rc == 0:
        log.info(f"MQTT terhubung ke {BROKER_HOST}:{BROKER_PORT}")
        client.subscribe(TOPIK_SENSOR, qos=1)
        log.info(f"Subscribe ke topik: {TOPIK_SENSOR}")
    else:
        log.error(f"MQTT gagal terhubung: {codes.get(rc, rc)}")


def on_disconnect(client, userdata, rc):
    if rc != 0:
        log.warning(f"MQTT terputus (rc={rc}), mencoba reconnect...")


def on_message(client, userdata, msg):
    try:
        payload = json.loads(msg.payload.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        log.warning(f"Gagal parse payload MQTT: {e}")
        return

    required = ["sensor_id", "lokasi", "suhu", "oksigen",
                 "ph", "debit_air", "kekeruhan", "timestamp"]
    if not all(k in payload for k in required):
        log.warning(f"Payload tidak lengkap: {list(payload.keys())}")
        return

    sid = payload["sensor_id"]

    latest_data[sid] = payload
    history[sid].append(payload)

    ntu = payload["kekeruhan"]
    if ntu <= 30:
        status = "NORMAL"
    elif ntu <= BATAS_BAHAYA:
        status = "WASPADA"
    else:
        status = "BAHAYA"
    payload["status"] = status

    log.info(
        f"[{status}] {sid} | {payload['lokasi']:<22} | "
        f"Keruh={ntu:>6} NTU | Suhu={payload['suhu']}°C | "
        f"pH={payload['ph']} | DO={payload['oksigen']} mg/L"
    )

    broadcast_sync({
        "type": "sensor_update",
        "payload": payload,
        "latest_all": latest_data,
    })


def create_mqtt_client() -> mqtt.Client:
    client = mqtt.Client(client_id="dashboard_koi", protocol=mqtt.MQTTv311)
    client.username_pw_set(MQTT_USERNAME, MQTT_PASSWORD)
    client.on_connect    = on_connect
    client.on_disconnect = on_disconnect
    client.on_message    = on_message
    return client


def load_initial_data():
    
    try:
        client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
        col    = client[DB_NAME][COL_DATA]
        batas  = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
        docs   = list(col.find(
            {"timestamp": {"$gte": batas}},
            {"_id": 0}
        ).sort("timestamp", 1))

        for doc in docs:
            sid = doc.get("sensor_id")
            if not sid:
                continue
            latest_data[sid] = doc
            history[sid].append(doc)

        log.info(f"[✔] Loaded {len(docs)} dokumen dari MongoDB sebagai initial state")
    except PyMongoError as e:
        log.warning(f"[!] MongoDB tidak tersedia (skip): {e}")


mqtt_client: mqtt.Client | None = None


@app.on_event("startup")
async def startup():
    global main_loop, mqtt_client

    main_loop = asyncio.get_event_loop()

    load_initial_data()

    mqtt_client = create_mqtt_client()
    try:
        mqtt_client.connect(BROKER_HOST, BROKER_PORT, keepalive=KEEPALIVE)
        mqtt_client.loop_start()
        log.info("MQTT loop dimulai")
    except Exception as e:
        log.error(f"Gagal connect MQTT: {e}")


@app.on_event("shutdown")
async def shutdown():
    if mqtt_client:
        mqtt_client.loop_stop()
        mqtt_client.disconnect()
        log.info("MQTT disconnected")


@app.get("/api/latest")
async def api_latest():
    return {"data": list(latest_data.values())}


@app.get("/api/history/{sensor_id}")
async def api_history(sensor_id: str, limit: int = 50):
    """Riwayat data sensor tertentu."""
    h = list(history.get(sensor_id, []))[-limit:]
    return {"sensor_id": sensor_id, "data": h}


@app.get("/api/history")
async def api_history_all(limit: int = 20):
    return {
        sid: list(h)[-limit:]
        for sid, h in history.items()
    }


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    ws_clients.add(ws)
    client_ip = ws.client.host if ws.client else "unknown"
    log.info(f"WebSocket client terhubung: {client_ip} (total: {len(ws_clients)})")

    if latest_data:
        await ws.send_text(json.dumps({
            "type": "initial_snapshot",
            "latest_all": latest_data,
            "history": {sid: list(h) for sid, h in history.items()},
        }, ensure_ascii=False))

    try:
        while True:
            msg = await ws.receive_text()
            try:
                cmd = json.loads(msg)
                if cmd.get("type") == "ping":
                    await ws.send_text(json.dumps({"type": "pong"}))
                elif cmd.get("type") == "request_history":
                    sid = cmd.get("sensor_id")
                    h   = list(history.get(sid, []))
                    await ws.send_text(json.dumps({
                        "type": "history_response",
                        "sensor_id": sid,
                        "data": h,
                    }, ensure_ascii=False))
            except json.JSONDecodeError:
                pass
    except WebSocketDisconnect:
        ws_clients.discard(ws)
        log.info(f"WebSocket client disconnect: {client_ip} (sisa: {len(ws_clients)})")


@app.get("/", response_class=HTMLResponse)
async def serve_dashboard():
    try:
        with open("dashboard_koi.html", "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read())
    except FileNotFoundError:
        return HTMLResponse(
            content="<h2>❌ dashboard_koi.html tidak ditemukan di direktori ini.</h2>"
                    "<p>Letakkan <code>dashboard_koi.html</code> di folder yang sama dengan <code>server.py</code>.</p>",
            status_code=404
        )


if __name__ == "__main__":
    print("=" * 60)
    print("  🐟  KOI POND DASHBOARD SERVER")
    print("=" * 60)
    print(f"  URL         : http://localhost:{SERVER_PORT}")
    print(f"  WebSocket   : ws://localhost:{SERVER_PORT}/ws")
    print(f"  API latest  : http://localhost:{SERVER_PORT}/api/latest")
    print(f"  MQTT Broker : {BROKER_HOST}:{BROKER_PORT}")
    print(f"  Topik MQTT  : {TOPIK_SENSOR}")
    print("=" * 60)
    uvicorn.run("server:app", host=SERVER_HOST, port=SERVER_PORT, reload=False)