import csv
import sys
from datetime import datetime, timedelta, timezone
from collections import defaultdict
 
import matplotlib
matplotlib.use("Agg")   
import matplotlib.pyplot as plt
import matplotlib.dates  as mdates
from pymongo import MongoClient
from pymongo.errors import PyMongoError
 
MONGO_URI      = "mongodb://c1:apaan@170.106.137.233:948/"
DB_NAME        = "monitoring_kolam_koi"
COL_DATA       = "kualitas_air"
 
OUTPUT_GRAFIK  = "dashboard_koi.png"
OUTPUT_CSV     = "data_24jam.csv"
 
PARAMETER_LIST = ["suhu", "oksigen", "ph", "debit_air", "kekeruhan"]
 
LABEL_PARAM = {
    "suhu"      : "Suhu (°C)",
    "oksigen"   : "Oksigen Terlarut / DO (mg/L)",
    "ph"        : "pH Air",
    "debit_air" : "Debit Air (L/menit)",
    "kekeruhan" : "Kekeruhan (NTU)",
}
 
WARNA_LOKASI = [
    "#e63946", "#457b9d", "#2a9d8f", "#e9c46a", "#f4a261",
    "#264653", "#a8dadc", "#6d6875", "#b5838d", "#e07a5f",
]
 
 
def koneksi_mongo():
    try:
        client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
        client.server_info()
        return client[DB_NAME][COL_DATA]
    except PyMongoError as e:
        print(f"[✘] Gagal koneksi MongoDB: {e}")
        sys.exit(1)
 
 
def ambil_data_24jam(koleksi) -> list:
    batas_waktu = datetime.now(timezone.utc) - timedelta(hours=24)
    dokumen = list(
        koleksi.find(
            {"timestamp": {"$gte": batas_waktu.isoformat()}},
            {"_id": 0}
        ).sort("timestamp", 1)
    )
    print(f"[✔] Ditemukan {len(dokumen)} dokumen dalam 24 jam terakhir.")
    return dokumen
 
 
def agregasi_per_jam(data: list) -> dict:
    
    akumulasi = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
 
    for dok in data:
        lokasi = dok.get("lokasi", "Tidak Diketahui")
        ts_raw = dok.get("timestamp", "")
        try:
            ts = datetime.fromisoformat(ts_raw)
            jam = ts.replace(minute=0, second=0, microsecond=0)
        except (ValueError, TypeError):
            continue
 
        for param in PARAMETER_LIST:
            nilai = dok.get(param)
            if isinstance(nilai, (int, float)):
                akumulasi[lokasi][jam][param].append(nilai)
 
    hasil = defaultdict(dict)
    for lokasi, per_jam in akumulasi.items():
        for jam, per_param in per_jam.items():
            hasil[lokasi][jam] = {
                param: round(sum(v) / len(v), 3)
                for param, v in per_param.items()
                if v
            }
    return hasil
 
 
def plot_dashboard(hasil_agregasi: dict):
    
    n_param = len(PARAMETER_LIST)
    fig, axes = plt.subplots(n_param, 1, figsize=(14, 4 * n_param), sharex=False)
    fig.suptitle(
        fontsize=16, fontweight="bold", y=1.01
    )
 
    lokasi_list = sorted(hasil_agregasi.keys())
    warna_map   = {lok: WARNA_LOKASI[i % len(WARNA_LOKASI)]
                   for i, lok in enumerate(lokasi_list)}
 
    for idx, param in enumerate(PARAMETER_LIST):
        ax = axes[idx]
        ada_data = False
 
        for lokasi in lokasi_list:
            per_jam = hasil_agregasi.get(lokasi, {})
            titik_waktu = sorted(per_jam.keys())
            nilai_list  = [per_jam[t].get(param) for t in titik_waktu]
 
            pasangan = [(t, v) for t, v in zip(titik_waktu, nilai_list)
                        if v is not None]
            if not pasangan:
                continue
 
            x_vals, y_vals = zip(*pasangan)
            ax.plot(x_vals, y_vals,
                    marker="o", markersize=4, linewidth=1.5,
                    label=lokasi, color=warna_map[lokasi])
            ada_data = True
 
        ax.set_title(LABEL_PARAM[param], fontsize=11, fontweight="bold")
        ax.set_ylabel(LABEL_PARAM[param], fontsize=9)
        ax.grid(True, linestyle="--", alpha=0.4)
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
        ax.xaxis.set_major_locator(mdates.HourLocator(interval=2))
        plt.setp(ax.xaxis.get_majorticklabels(), rotation=30, ha="right")
 
        if ada_data:
            ax.legend(fontsize=7, loc="upper right", ncol=2)
 
    plt.tight_layout()
    plt.savefig(OUTPUT_GRAFIK, dpi=150, bbox_inches="tight")
    print(f"[✔] Grafik dashboard disimpan: '{OUTPUT_GRAFIK}'")
    plt.close()
 
 
def ekspor_csv(data: list):
    
    if not data:
        print("[!] Tidak ada data untuk diekspor ke CSV.")
        return
 
    kolom = ["sensor_id", "lokasi", "suhu", "oksigen",
              "ph", "debit_air", "kekeruhan", "timestamp"]
 
    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=kolom, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(data)
 
    print(f"[✔] Data CSV diekspor: '{OUTPUT_CSV}' ({len(data)} baris)")
 
 
def main():
    
    print("=" * 60)
    print("  📊  ANALISIS & DASHBOARD KUALITAS AIR KOLAM KOI")
    print("=" * 60)
 
    koleksi = koneksi_mongo()
    data    = ambil_data_24jam(koleksi)
 
    if not data:
        print("[!] Tidak ada data dalam 24 jam terakhir. Keluar.")
        sys.exit(0)
 
    hasil_agregasi = agregasi_per_jam(data)
    plot_dashboard(hasil_agregasi)
    ekspor_csv(data)
 
    print("\n[✔] Analisis selesai.")
 
 
if __name__ == "__main__":
    main()