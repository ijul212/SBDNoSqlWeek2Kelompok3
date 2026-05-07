# 🐟 Sistem Monitoring Kualitas Air Kolam Koi

Sistem monitoring real-time berbasis **MQTT + WebSocket + MongoDB** untuk memantau kualitas air kolam koi secara otomatis menggunakan 10 sensor yang tersebar di berbagai titik kolam.

![Dashboard Preview](dashboard_koi.png)

---

## 📋 Daftar Isi

- [Gambaran Umum](#gambaran-umum)
- [Arsitektur Sistem](#arsitektur-sistem)
- [Struktur File](#struktur-file)
- [Parameter yang Dipantau](#parameter-yang-dipantau)
- [Sensor & Lokasi](#sensor--lokasi)
- [Prasyarat](#prasyarat)
- [Instalasi](#instalasi)
- [Konfigurasi](#konfigurasi)
- [Cara Menjalankan](#cara-menjalankan)
- [Batas Ambang Peringatan](#batas-ambang-peringatan)
- [API Endpoint](#api-endpoint)
- [Dashboard Web](#dashboard-web)
- [Analisis & Ekspor Data](#analisis--ekspor-data)

---

## Gambaran Umum

Sistem ini terdiri dari empat komponen utama yang bekerja secara bersamaan:

| Komponen | File | Fungsi |
|----------|------|--------|
| **Publisher** | `pub_koi.py` | Mensimulasikan data sensor & mengirim via MQTT |
| **Subscriber** | `sub_koi.py` | Menerima data MQTT, menyimpan ke MongoDB, memicu alert |
| **Server** | `server.py` | Server FastAPI + WebSocket yang melayani dashboard real-time |
| **Analisis** | `dashboard.py` | Menghasilkan grafik PNG & ekspor CSV dari data 24 jam terakhir |

---

## Arsitektur Sistem

```
┌─────────────────┐        MQTT (QoS 1)        ┌─────────────────────┐
│   pub_koi.py    │ ─────────────────────────► │   MQTT Broker       │
│  (10 Sensor)    │    kolam/koi/sensor         │  170.106.137.233    │
└─────────────────┘                             │  Port: 34423        │
                                                └──────────┬──────────┘
                                                           │
                                        ┌──────────────────┼──────────────────┐
                                        │                  │                  │
                                        ▼                  ▼                  │
                               ┌────────────────┐ ┌────────────────┐         │
                               │  sub_koi.py    │ │   server.py    │         │
                               │  (Subscriber)  │ │  (FastAPI +    │         │
                               └───────┬────────┘ │   WebSocket)   │         │
                                       │          └───────┬────────┘         │
                                       │                  │                  │
                                       ▼                  ▼                  │
                               ┌────────────────┐ ┌────────────────┐         │
                               │    MongoDB     │ │  Browser/      │         │
                               │  (kualitas_air │ │  Dashboard     │         │
                               │   + alert)     │ │  (WebSocket)   │         │
                               └────────────────┘ └────────────────┘         │
                                                                              │
                                                   ┌──────────────────────┐  │
                                                   │   dashboard.py       │◄─┘
                                                   │ (Grafik PNG + CSV)   │
                                                   └──────────────────────┘
```

---

## Struktur File

```
project/
├── mqtt_config.py       # Konfigurasi terpusat (broker, MongoDB, topik)
├── pub_koi.py           # Publisher: simulasi data sensor
├── sub_koi.py           # Subscriber: simpan data + trigger alert
├── server.py            # Backend FastAPI + WebSocket server
├── dashboard.py         # Analisis offline: grafik + CSV
├── dashboard_koi.html   # Halaman dashboard web (dilayani oleh server.py)
├── dashboard_koi.png    # Output grafik (dihasilkan oleh dashboard.py)
└── data_24jam.csv       # Output CSV (dihasilkan oleh dashboard.py)
```

---

## Parameter yang Dipantau

| Parameter | Satuan | Rentang Normal | Rentang Bahaya |
|-----------|--------|----------------|----------------|
| **Suhu** | °C | 22 – 30 | < 22 atau > 30 |
| **Oksigen Terlarut (DO)** | mg/L | ≥ 4 | < 4 |
| **pH Air** | — | 6.5 – 8.5 | < 6.5 atau > 8.5 |
| **Debit Air** | L/menit | ≥ 10 | < 10 |
| **Kekeruhan** | NTU | ≤ 100 | > 100 |

Status kekeruhan dibagi menjadi tiga tingkat:

- 🟢 **NORMAL** — NTU ≤ 30
- 🟡 **WASPADA** — 30 < NTU ≤ 100
- 🔴 **BAHAYA** — NTU > 100

---

## Sensor & Lokasi

Sistem menggunakan **10 sensor** yang dipasang di lokasi berbeda:

| Sensor ID | Lokasi |
|-----------|--------|
| Sensor-A | Kolam Utama Kiri |
| Sensor-B | Kolam Utama Kanan |
| Sensor-C | Kolam Karantina 1 |
| Sensor-D | Kolam Karantina 2 |
| Sensor-E | Kolam Pemijahan |
| Sensor-F | Kolam Pendederan A |
| Sensor-G | Kolam Pendederan B |
| Sensor-H | Saluran Inlet |
| Sensor-I | Saluran Outlet |
| Sensor-J | Bak Filter Utama |

---

## Prasyarat

- Python **3.10+**
- MongoDB (dapat diakses melalui URI yang dikonfigurasi)
- MQTT Broker (Mosquitto atau kompatibel)

### Paket Python

```bash
pip install paho-mqtt pymongo fastapi uvicorn matplotlib
```

---

## Instalasi

```bash
# Clone atau salin semua file ke satu direktori
git clone <repo-url>
cd koi-monitoring

# Install dependensi
pip install paho-mqtt pymongo fastapi uvicorn matplotlib
```

---

## Konfigurasi

Semua konfigurasi terpusat di **`mqtt_config.py`**. Sesuaikan nilai berikut sebelum menjalankan sistem:

```python
# Konfigurasi MQTT Broker
BROKER_HOST = "170.106.137.233"
BROKER_PORT = 34423
MQTT_USERNAME = "c1"
MQTT_PASSWORD = "apaan"

# Konfigurasi MongoDB
MONGO_HOST = "170.106.137.233"
MONGO_PORT = 948
MONGO_USER = "c1"
MONGO_PASS = "apaan"

# Topik MQTT
TOPIK_SENSOR = "kolam/koi/sensor"
TOPIK_ALERT  = "kolam/koi/alert"
TOPIK_STATUS = "kolam/koi/status"

# Database & Koleksi
DB_NAME  = "monitoring_kolam_koi"
COL_DATA = "kualitas_air"
```

---

## Cara Menjalankan

Jalankan masing-masing komponen di terminal terpisah, **sesuai urutan berikut**:

### 1. Jalankan Subscriber (simpan data ke MongoDB)

```bash
python sub_koi.py
```

### 2. Jalankan Server Dashboard

```bash
python server.py
```

Dashboard dapat diakses di: **http://localhost:8000**

### 3. Jalankan Publisher (simulasi sensor)

```bash
python pub_koi.py
```

Publisher mengirim data setiap **10 detik** dari seluruh 10 sensor.

### 4. (Opsional) Jalankan Analisis Offline

```bash
python dashboard.py
```

Menghasilkan file `dashboard_koi.png` dan `data_24jam.csv` dari data 24 jam terakhir di MongoDB.

---

## Batas Ambang Peringatan

Alert otomatis tersimpan ke koleksi MongoDB `alert` ketika nilai sensor melampaui batas berikut (dikonfigurasi di `sub_koi.py`):

```python
BATAS = {
    "suhu_min"     : 22,    # °C
    "suhu_max"     : 30,    # °C
    "oksigen_min"  : 4,     # mg/L
    "ph_min"       : 6.5,
    "ph_max"       : 8.5,
    "debit_min"    : 10,    # L/menit
    "kekeruhan_max": 100,   # NTU
}
```

Setiap alert mencatat: `sensor_id`, `lokasi`, `parameter`, `nilai`, `timestamp`, dan `pesan` penjelasan.

---

## API Endpoint

Server FastAPI (`server.py`) menyediakan endpoint REST berikut:

| Method | Endpoint | Deskripsi |
|--------|----------|-----------|
| `GET` | `/` | Halaman dashboard HTML |
| `GET` | `/api/latest` | Data terbaru dari semua sensor |
| `GET` | `/api/history/{sensor_id}` | Riwayat data sensor tertentu |
| `GET` | `/api/history` | Riwayat semua sensor (20 data terakhir) |
| `WS` | `/ws` | Koneksi WebSocket untuk data real-time |

### Contoh Response `/api/latest`

```json
{
  "data": [
    {
      "sensor_id": "Sensor-A",
      "lokasi": "Kolam Utama Kiri",
      "suhu": 26.5,
      "oksigen": 6.8,
      "ph": 7.4,
      "debit_air": 32.1,
      "kekeruhan": 18.5,
      "timestamp": "2025-01-01T10:00:00+00:00",
      "status": "NORMAL"
    }
  ]
}
```

### WebSocket — Tipe Pesan

| Tipe | Arah | Keterangan |
|------|------|------------|
| `initial_snapshot` | Server → Client | Snapshot awal saat koneksi pertama |
| `sensor_update` | Server → Client | Update data sensor real-time |
| `ping` / `pong` | Client ↔ Server | Keepalive koneksi |
| `request_history` | Client → Server | Meminta riwayat sensor tertentu |

---

## Dashboard Web

Dashboard web (`dashboard_koi.html`) menampilkan data secara real-time melalui koneksi WebSocket ke `server.py`. Fitur yang ditampilkan:

- Kartu status per sensor dengan indikator warna
- Grafik tren untuk setiap parameter
- Notifikasi alert kondisi berbahaya secara langsung

---

## Analisis & Ekspor Data

Script `dashboard.py` berjalan secara independen (tidak memerlukan server yang aktif). Script ini:

1. Terhubung langsung ke MongoDB
2. Mengambil data **24 jam terakhir**
3. Melakukan agregasi rata-rata per jam per sensor
4. Menghasilkan grafik `dashboard_koi.png` (5 panel parameter)
5. Mengekspor semua data mentah ke `data_24jam.csv`

```bash
python dashboard.py
```

Output:
- `dashboard_koi.png` — Grafik visual semua parameter
- `data_24jam.csv` — Data mentah siap analisis lanjutan

---

## Skema Data MongoDB

### Koleksi `kualitas_air`

```json
{
  "sensor_id"  : "Sensor-A",
  "lokasi"     : "Kolam Utama Kiri",
  "suhu"       : 26.5,
  "oksigen"    : 6.8,
  "ph"         : 7.4,
  "debit_air"  : 32.1,
  "kekeruhan"  : 18.5,
  "timestamp"  : "2025-01-01T10:00:00+00:00"
}
```

### Koleksi `alert`

```json
{
  "sensor_id"  : "Sensor-A",
  "lokasi"     : "Kolam Utama Kiri",
  "parameter"  : "suhu",
  "nilai"      : 31.5,
  "timestamp"  : "2025-01-01T10:00:00+00:00",
  "pesan"      : "Suhu terlalu tinggi (31.5°C)"
}
```

---

## Lisensi

Proyek ini dikembangkan untuk keperluan monitoring kolam koi berbasis IoT.
