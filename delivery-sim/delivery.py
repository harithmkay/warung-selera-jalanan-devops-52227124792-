
import os
import json
import time
import paho.mqtt.client as mqtt

MQTT_HOST = os.getenv("MQTT_HOST", "broker.mqttdashboard.com")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_USER = os.getenv("MQTT_USER", "")
MQTT_PASS = os.getenv("MQTT_PASS", "")
TOPIC_PREFIX = os.getenv("TOPIC_PREFIX", "stall")

def on_connect(client, userdata, flags, reason_code, properties):
    print("Connected to MQTT broker:", reason_code)
    client.subscribe(f"{TOPIC_PREFIX}/orders/new")

def on_message(client, userdata, msg):
    try:
        order = json.loads(msg.payload.decode())
        order_id = (
        order.get("id")
        or order.get("order_id")
        or order.get("orderId")
)

        if not order_id:
            print("Order received without an ID")
            return

        statuses = [
            "preparing",
            "out_for_delivery",
            "delivered"
        ]

        for status in statuses:
            time.sleep(5)
            payload = {
                "order_id": order_id,
                "status": status
            }

            client.publish(
                f"{TOPIC_PREFIX}/orders/{order_id}/status",
                json.dumps(payload),
                qos=1
            )
            print("Order", order_id, "->", status)

    except Exception as error:
        print("Error processing order:", error)

client = mqtt.Client(
    callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
    client_id="stall-delivery-simulator"
)

if MQTT_USER:
    client.username_pw_set(MQTT_USER, MQTT_PASS)

client.on_connect = on_connect
client.on_message = on_message

client.connect(MQTT_HOST, MQTT_PORT, 60)
client.loop_forever()
