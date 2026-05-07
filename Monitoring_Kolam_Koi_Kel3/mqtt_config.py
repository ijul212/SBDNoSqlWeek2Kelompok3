import paho.mqtt.client as mqtt

BROKER_HOST = "170.106.137.233"
BROKER_PORT = 34423
KEEPALIVE   = 60

MQTT_USERNAME = "c1"
MQTT_PASSWORD = "apaan"

TOPIK_SENSOR = "kolam/koi/sensor"
TOPIK_ALERT  = "kolam/koi/alert"
TOPIK_STATUS = "kolam/koi/status"

MONGO_HOST = "170.106.137.233"
MONGO_PORT = 948
MONGO_USER = "c1"
MONGO_PASS = "apaan"
MONGO_URI  = f"mongodb://{MONGO_USER}:{MONGO_PASS}@{MONGO_HOST}:{MONGO_PORT}/"

DB_NAME    = "monitoring_kolam_koi"
COL_DATA   = "kualitas_air"
COL_ALERT  = "alert"


def buat_mqtt_client(client_id: str) -> mqtt.Client:
    
    client = mqtt.Client(client_id=client_id, protocol=mqtt.MQTTv311)
    client.username_pw_set(MQTT_USERNAME, MQTT_PASSWORD)
    return client


