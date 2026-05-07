import json
import sys
from pymongo import MongoClient
from pymongo.errors import PyMongoError

from mqtt_config import (
    BROKER_HOST, BROKER_PORT, TOPIK_SENSOR,
    KEEPALIVE, MONGO_URI, DB_NAME, buat_mqtt_client
)

COL_DATA  = "kualitas_air"
COL_ALERT = "alert"

BATAS = {
    "suhu_min": 22,
    "suhu_max": 30,

    "oksigen_min": 4,

    "ph_min": 6.5,
    "ph_max": 8.5,

    "debit_min": 10,

    "kekeruhan_max": 100
}


def init_mongo():
    try:
        client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
        client.server_info()

        db = client[DB_NAME]

        print(f"[OK] MongoDB terhubung — DB: '{DB_NAME}'")

        return db[COL_DATA], db[COL_ALERT]

    except PyMongoError as e:
        print(f"[!!] Gagal koneksi MongoDB: {e}")
        sys.exit(1)


def simpan_alert(col_alert, data: dict, parameter: str, nilai, pesan: str):

    doc = {
        "sensor_id": data["sensor_id"],
        "lokasi": data["lokasi"],
        "parameter": parameter,
        "nilai": nilai,
        "timestamp": data["timestamp"],
        "pesan": pesan
    }

    try:
        col_alert.insert_one(doc)
        print(f"[ALERT] {parameter} tersimpan ke MongoDB")

    except PyMongoError as e:
        print(f"[!] Gagal simpan alert: {e}")

    garis = "!" * 65

    print(f"\n{garis}")
    print("  *** PERINGATAN KONDISI AIR KOLAM KOI ***")
    print(f"  Sensor    : {data['sensor_id']}")
    print(f"  Lokasi    : {data['lokasi']}")
    print(f"  Parameter : {parameter}")
    print(f"  Nilai     : {nilai}")
    print(f"  Waktu     : {data['timestamp']}")
    print(f"  Pesan     : {pesan}")
    print(f"{garis}\n")


def buat_on_message(col_data, col_alert):

    FIELD_WAJIB = [
        "sensor_id",
        "lokasi",
        "suhu",
        "oksigen",
        "ph",
        "debit_air",
        "kekeruhan",
        "timestamp"
    ]

    def on_message(client, userdata, msg):

        if msg.topic != TOPIK_SENSOR:
            return

        try:
            payload = json.loads(msg.payload.decode("utf-8"))

        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            print(f"[!] Gagal parse pesan: {e}")
            return

        if not all(f in payload for f in FIELD_WAJIB):
            print(f"[!] Payload tidak lengkap: {list(payload.keys())}")
            return

        try:
            col_data.insert_one(payload)

            print(
                f"[OK] {payload['sensor_id']} | "
                f"{payload['lokasi']:<22} | "
                f"Suhu={payload['suhu']}°C | "
                f"DO={payload['oksigen']} mg/L | "
                f"pH={payload['ph']} | "
                f"Debit={payload['debit_air']} L/m | "
                f"Keruh={payload['kekeruhan']} NTU"
            )

        except PyMongoError as e:
            print(f"[!] Gagal simpan data: {e}")
            return


        if payload["suhu"] > BATAS["suhu_max"]:

            simpan_alert(
                col_alert,
                payload,
                "suhu",
                payload["suhu"],
                f"Suhu terlalu tinggi ({payload['suhu']}°C)"
            )

        elif payload["suhu"] < BATAS["suhu_min"]:

            simpan_alert(
                col_alert,
                payload,
                "suhu",
                payload["suhu"],
                f"Suhu terlalu rendah ({payload['suhu']}°C)"
            )

        if payload["oksigen"] < BATAS["oksigen_min"]:

            simpan_alert(
                col_alert,
                payload,
                "oksigen",
                payload["oksigen"],
                f"Oksigen terlarut rendah ({payload['oksigen']} mg/L)"
            )

        if payload["ph"] < BATAS["ph_min"]:

            simpan_alert(
                col_alert,
                payload,
                "ph",
                payload["ph"],
                f"pH terlalu asam ({payload['ph']})"
            )

        elif payload["ph"] > BATAS["ph_max"]:

            simpan_alert(
                col_alert,
                payload,
                "ph",
                payload["ph"],
                f"pH terlalu basa ({payload['ph']})"
            )

        if payload["debit_air"] < BATAS["debit_min"]:

            simpan_alert(
                col_alert,
                payload,
                "debit_air",
                payload["debit_air"],
                f"Debit air terlalu rendah ({payload['debit_air']} L/m)"
            )

        if payload["kekeruhan"] > BATAS["kekeruhan_max"]:

            simpan_alert(
                col_alert,
                payload,
                "kekeruhan",
                payload["kekeruhan"],
                f"Kekeruhan berbahaya ({payload['kekeruhan']} NTU)"
            )

    return on_message


def on_connect(client, userdata, flags, rc):

    if rc == 0:

        print(f"[OK] Terhubung ke broker {BROKER_HOST}:{BROKER_PORT}")

        client.subscribe(TOPIK_SENSOR, qos=1)

        print(f"[OK] Subscribe ke topik: '{TOPIK_SENSOR}'")

    else:
        print(f"[!!] Gagal terhubung, kode: {rc}")


def on_disconnect(client, userdata, rc):

    if rc != 0:
        print(f"[!] Koneksi terputus (kode={rc}). Mencoba reconnect...")


def main():

    col_data, col_alert = init_mongo()

    client = buat_mqtt_client(client_id="subscriber_koi")

    client.on_connect    = on_connect
    client.on_disconnect = on_disconnect
    client.on_message    = buat_on_message(col_data, col_alert)

    print("=" * 60)
    print("  SUBSCRIBER SENSOR KOLAM KOI — MQTT + TLS")
    print("=" * 60)
    print(f"  Broker   : {BROKER_HOST}:{BROKER_PORT}")
    print(f"  Topik    : {TOPIK_SENSOR}")
    print("=" * 60 + "\n")

    try:
        client.connect(
            BROKER_HOST,
            BROKER_PORT,
            keepalive=KEEPALIVE
        )

        client.loop_forever()

    except KeyboardInterrupt:
        print("\n[!] Subscriber dihentikan.")

    except Exception as e:
        print(f"[!!] Error: {e}")

    finally:
        client.disconnect()

if __name__ == "__main__":
    main()