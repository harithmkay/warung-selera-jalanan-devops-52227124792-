
import os
import json
import time
import random
from datetime import datetime, timezone

import paho.mqtt.client as mqtt

# MQTT configuration
MQTT_HOST = os.getenv("MQTT_HOST", "broker")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_USER = os.getenv("MQTT_USER", "stall")
MQTT_PASS = os.getenv("MQTT_PASS", "")

# Fridge configuration
FRIDGE_ID = os.getenv("FRIDGE_ID", "fridge-01")
TOPIC_PREFIX = os.getenv("TOPIC_PREFIX", "stall")
INTERVAL = int(os.getenv("PUBLISH_INTERVAL_S", "5"))

BASE_TEMP = float(os.getenv("BASE_TEMP_C", "4.0"))
THRESHOLD = float(os.getenv("ALERT_THRESHOLD_C", "5.0"))

consecutive_high = 0

# Create MQTT client
client = mqtt.Client(
    callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
    client_id="fridge-simulator"
)

client.username_pw_set(MQTT_USER, MQTT_PASS)


def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        print("Connected to MQTT broker successfully!")
    else:
        print(f"MQTT connection failed: {reason_code}")


client.on_connect = on_connect


def main():
    global consecutive_high

    # Connect to MQTT broker
    while True:
        try:
            client.connect(MQTT_HOST, MQTT_PORT, 60)
            client.loop_start()
            break
        except Exception as error:
            print(f"Waiting for broker: {error}")
            time.sleep(5)

    try:
        while True:
            # Generate simulated temperature
            temperature = round(
                BASE_TEMP + random.uniform(-0.3, 0.3), 2
            )

            # Count consecutive high-temperature readings
            if temperature > THRESHOLD:
                consecutive_high += 1
            else:
                consecutive_high = 0

            # Prepare telemetry data
            reading = {
                "fridge_id": FRIDGE_ID,
                "temperature": temperature,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "door_open": False
            }

            telemetry_topic = (
                f"{TOPIC_PREFIX}/fridge/{FRIDGE_ID}/telemetry"
            )

            client.publish(
                telemetry_topic,
                json.dumps(reading)
            )

            print(f"Temperature: {temperature}°C")

            # Send alert after 3 consecutive high readings
            if consecutive_high >= 3:
                alert = {
                    "fridge_id": FRIDGE_ID,
                    "temperature": temperature,
                    "consecutive_readings": consecutive_high,
                    "message": "Fridge temperature is too high!"
                }

                alert_topic = (
                    f"{TOPIC_PREFIX}/fridge/{FRIDGE_ID}/alert"
                )

                client.publish(
                    alert_topic,
                    json.dumps(alert)
                )

                print("WARNING: High temperature alert!")

            time.sleep(INTERVAL)

    except KeyboardInterrupt:
        print("Fridge simulator stopped.")

    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
