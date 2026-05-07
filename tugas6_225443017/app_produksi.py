import os
import logging
import pandas as pd
from pymongo import MongoClient
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()

logging.basicConfig(
    filename="app.log",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

try:
    client = MongoClient(os.getenv("MONGO_URI"), serverSelectionTimeoutMS=3000)
    client.admin.command('ping')
    db = client["tugas6_225443017"] 
    collection = db["produksi"]
    logging.info("Koneksi MongoDB berhasil")
except Exception as e:
    logging.error(f"Koneksi gagal: {e}")
    print("Database tidak terhubung!")
    exit()

def input_data():
    try:
        batch = input("Batch: ")
        mesin = input("Mesin: ")
        jumlah = int(input("Jumlah: "))
        reject = int(input("Reject: "))
        tanggal = input("Tanggal (YYYY-MM-DD): ")

        doc = {
            "batch": batch,
            "mesin": mesin,
            "jumlah": jumlah,
            "reject": reject,
            "tanggal": datetime.fromisoformat(tanggal)
        }

        collection.insert_one(doc)

        logging.info(f"Insert data: {doc}")
        print("Data berhasil disimpan!")

    except Exception as e:
        logging.error(f"Insert gagal: {e}")
        print("Error input data:", e)

def tampilkan_mesin():
    try:
        mesin = input("Masukkan mesin: ")

        data = list(collection.find({"mesin": mesin}, {"_id": 0}))

        if not data:
            print("Data tidak ditemukan!")
            return

        df = pd.DataFrame(data)
        print("\nDATA PRODUKSI")
        print(df)

        logging.info(f"Query data mesin: {mesin}")

    except Exception as e:
        logging.error(f"Query gagal: {e}")
        print("Error:", e)


def reject_rate():
    try:
        pipeline = [
            {
                "$project": {
                    "_id": 0,
                    "batch": 1,
                    "mesin": 1,
                    "jumlah": 1,
                    "reject": 1,
                    "reject_rate": {
                        "$multiply": [
                            {"$divide": ["$reject", "$jumlah"]},
                            100
                        ]
                    }
                }
            },
            {"$match": {"reject_rate": {"$gt": 5}}},
            {"$sort": {"reject_rate": -1}}
        ]

        data = list(collection.aggregate(pipeline))

        if not data:
            print("Tidak ada reject rate > 5%")
            return

        df = pd.DataFrame(data)
        print("\n=== REJECT RATE > 5% ===")
        print(df)

        logging.info("Menampilkan reject rate > 5%")

    except Exception as e:
        logging.error(f"Agregasi gagal: {e}")
        print("Error:", e)

def export_csv():
    try:
        periode = input("Masukkan bulan-tahun (MM-YYYY): ")
        bulan, tahun = periode.split("-")

        pipeline = [
            {
                "$match": {
                    "$expr": {
                        "$and": [
                            {"$eq": [{"$month": "$tanggal"}, int(bulan)]},
                            {"$eq": [{"$year": "$tanggal"}, int(tahun)]}
                        ]
                    }
                }
            },
            {
                "$group": {
                    "_id": "$mesin",
                    "total_jumlah": {"$sum": "$jumlah"},
                    "total_reject": {"$sum": "$reject"}
                }
            },
            {"$sort": {"_id": 1}}
        ]

        data = list(collection.aggregate(pipeline))

        if not data:
            print("Tidak ada data untuk periode ini")
            return

        df = pd.DataFrame(data)

        filename = f"laporan_{bulan}-{tahun}.csv"
        df.to_csv(filename, index=False)

        print(f"Laporan disimpan: {filename}")
        logging.info(f"Export CSV: {filename}")

    except Exception as e:
        logging.error(f"Export gagal: {e}")
        print("Error export:", e)

def menu():
    while True:
        print("\nMENU PRODUKSI")
        print("1. Input Data Produksi")
        print("2. Tampilkan Data per Mesin")
        print("3. Reject Rate > 5%")
        print("4. Export Laporan Bulanan")
        print("5. Keluar")

        pilih = input("Pilih menu (1-5): ")

        if pilih == "1":
            input_data()
        elif pilih == "2":
            tampilkan_mesin()
        elif pilih == "3":
            reject_rate()
        elif pilih == "4":
            export_csv()
        elif pilih == "5":
            print("Keluar program...")
            break
        else:
            print("Pilihan tidak valid!")


if __name__ == "__main__":
    menu()
    client.close()