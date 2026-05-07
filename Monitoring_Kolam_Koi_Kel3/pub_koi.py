import json
import random
import time
from datetime import datetime, timezone
 
from mqtt_config import (
    BROKER_HOST, BROKER_PORT, TOPIK_SENSOR,
    KEEPALIVE, buat_mqtt_client
)
 
INTERVAL = 10   
 
SENSOR_LIST = [
    {"sensor_id": "Sensor-A", "lokasi": "Kolam Utama Kiri"},
    {"sensor_id": "Sensor-B", "lokasi": "Kolam Utama Kanan"},
    {"sensor_id": "Sensor-C", "lokasi": "Kolam Karantina 1"},
    {"sensor_id": "Sensor-D", "lokasi": "Kolam Karantina 2"},
    {"sensor_id": "Sensor-E", "lokasi": "Kolam Pemijahan"},
    {"sensor_id": "Sensor-F", "lokasi": "Kolam Pendederan A"},
    {"sensor_id": "Sensor-G", "lokasi": "Kolam Pendederan B"},
    {"sensor_id": "Sensor-H", "lokasi": "Saluran Inlet"},
    {"sensor_id": "Sensor-I", "lokasi": "Saluran Outlet"},
    {"sensor_id": "Sensor-J", "lokasi": "Bak Filter Utama"},
]
 
 
def buat_data_sensor(sensor: dict) -> dict:

    kondisi_bahaya = random.random() < 0.05

    if kondisi_bahaya:
        suhu       = round(random.uniform(31.0, 35.0), 2)
        oksigen    = round(random.uniform(2.0, 3.9), 2)
        ph         = round(random.uniform(5.0, 6.4), 2)
        debit_air  = round(random.uniform(3.0, 9.0), 2)
        kekeruhan  = round(random.uniform(101, 180), 2)
    else:
        suhu       = round(random.uniform(24.0, 29.0), 2)
        oksigen    = round(random.uniform(5.0, 8.0), 2)
        ph         = round(random.uniform(6.8, 8.0), 2)
        debit_air  = round(random.uniform(15.0, 45.0), 2)
        kekeruhan  = round(random.uniform(5, 50), 2)

    return {
        "sensor_id" : sensor["sensor_id"],
        "lokasi"    : sensor["lokasi"],
        "suhu"      : suhu,
        "oksigen"   : oksigen,
        "ph"        : ph,
        "debit_air" : debit_air,
        "kekeruhan" : kekeruhan,
        "timestamp" : datetime.now(timezone.utc).isoformat(),
    }
 
 
def on_connect(client, userdata, flags, rc):
    kode_pesan = {
        0: "Terhubung",
        1: "Versi protokol ditolak",
        2: "Client ID tidak valid",
        3: "Broker tidak tersedia",
        4: "Username/password salah",
        5: "Tidak diizinkan (ACL)",
    }
    if rc == 0:
        print(f"[OK] Terhubung ke broker {BROKER_HOST}:{BROKER_PORT} (TLS aktif)")
    else:
        print(f"[!!] Gagal: {kode_pesan.get(rc, rc)}")
 
 
def main():
    print("=" * 60)
    print("  PUBLISHER SENSOR KOLAM KOI — MQTT + TLS")
    print("=" * 60)
    print(f"  Broker   : {BROKER_HOST}:{BROKER_PORT}")
    print(f"  Topik    : {TOPIK_SENSOR}")
    print(f"  Enkripsi : TLS/SSL port 8883")
    print(f"  Auth     : Username/Password + Client Certificate")
    print("=" * 60 + "\n")
 
    client = buat_mqtt_client(client_id="publisher_koi")
    client.on_connect = on_connect
 
    try:
        client.connect(BROKER_HOST, BROKER_PORT, keepalive=KEEPALIVE)
        client.loop_start()
        time.sleep(1)
 
        while True:
            for sensor in SENSOR_LIST:
                payload = buat_data_sensor(sensor)
                result  = client.publish(TOPIK_SENSOR, json.dumps(payload), qos=1)
                result.wait_for_publish()
 
                tanda = "[BAHAYA]" if payload["kekeruhan"] > 100 else "[->]"
                print(f"{tanda} {payload['sensor_id']} | {payload['lokasi']:<22} | "
                      f"Keruh={payload['kekeruhan']:>6} NTU | "
                      f"Suhu={payload['suhu']}C | pH={payload['ph']} | "
                      f"DO={payload['oksigen']} mg/L")
 
            print(f"\n  Menunggu {INTERVAL} detik ...\n")
            time.sleep(INTERVAL)
 
    except KeyboardInterrupt:
        print("\n[!] Publisher dihentikan.")
    except Exception as e:
        print(f"[!!] Error: {e}")
    finally:
        client.loop_stop()
        client.disconnect()
 
 
if __name__ == "__main__":
    main()