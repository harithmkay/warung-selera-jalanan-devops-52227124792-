import os
import json
import uuid
import sqlite3
import threading
import time
from datetime import datetime

import paho.mqtt.client as mqtt
from flask import Flask, request, redirect, url_for, render_template_string, jsonify

app = Flask(__name__)

# ------------------------- Configuration -------------------------
STALL_NAME = os.getenv("STALL_NAME", "Warung Selera Jalanan")
PORT = int(os.getenv("PORT", "8080"))
DB_PATH = os.getenv("DB_PATH", "/data/orders.db")

MQTT_HOST = os.getenv("MQTT_HOST", "broker.mqttdashboard.com")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_USER = os.getenv("MQTT_USER", "")
MQTT_PASS = os.getenv("MQTT_PASS", "")
MQTT_TLS = os.getenv("MQTT_TLS", "false").lower() == "true"
TOPIC_PREFIX = os.getenv("TOPIC_PREFIX", "stall")
ALERT_THRESHOLD_C = float(os.getenv("ALERT_THRESHOLD_C", "5"))

MENU = {
    "Nasi Lemak": 5.50,
    "Nasi Goreng": 7.00,
    "Mee Goreng": 6.00,
    "Chicken Rice": 8.00,
    "Roti Canai": 2.00,
    "Roti Telur": 3.50,
    "Teh Tarik": 2.50,
    "Milo Ais": 3.00,
    "Kopi O": 2.00,
    "Sirap Bandung": 3.00,
}

latest_fridge = {}
fridge_alerts = []
mqtt_connected = False
db_lock = threading.Lock()

# ------------------------- Database -------------------------
def get_db():
    folder = os.path.dirname(DB_PATH)
    if folder:
        os.makedirs(folder, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT PRIMARY KEY,
                customer_name TEXT NOT NULL,
                items TEXT NOT NULL,
                total REAL NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        db.commit()


initialize_database()

# ------------------------- MQTT -------------------------
def on_connect(client, userdata, flags, reason_code, properties=None):
    global mqtt_connected
    if reason_code == 0:
        mqtt_connected = True
        print("Connected to MQTT broker")
        client.subscribe([
            (f"{TOPIC_PREFIX}/fridge/+/telemetry", 0),
            (f"{TOPIC_PREFIX}/fridge/+/alert", 0),
            (f"{TOPIC_PREFIX}/orders/+/status", 0),
        ])
    else:
        mqtt_connected = False
        print("MQTT connection failed:", reason_code)


def on_disconnect(client, userdata, disconnect_flags, reason_code, properties=None):
    global mqtt_connected
    mqtt_connected = False
    print("Disconnected from MQTT broker")


def on_message(client, userdata, message):
    global latest_fridge
    try:
        payload = json.loads(message.payload.decode())
        topic = message.topic

        if topic.endswith("/telemetry"):
            latest_fridge = payload
        elif topic.endswith("/alert"):
            fridge_alerts.append(payload)
            if len(fridge_alerts) > 20:
                del fridge_alerts[:-20]
        elif topic.endswith("/status"):
            parts = topic.split("/")
            if len(parts) >= 3:
                order_id = parts[-2]
                status = payload.get("status", "Unknown")
                with db_lock:
                    with get_db() as db:
                        db.execute(
                            "UPDATE orders SET status = ? WHERE order_id = ?",
                            (status, order_id),
                        )
                        db.commit()

        print("MQTT message received:", topic, payload)
    except Exception as error:
        print("MQTT message error:", error)


mqtt_client = mqtt.Client(
    callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
    client_id=f"stall-web-{uuid.uuid4().hex[:8]}",
)
if MQTT_USER:
    mqtt_client.username_pw_set(MQTT_USER, MQTT_PASS)
if MQTT_TLS:
    mqtt_client.tls_set()

mqtt_client.on_connect = on_connect
mqtt_client.on_disconnect = on_disconnect
mqtt_client.on_message = on_message


def start_mqtt():
    while True:
        try:
            mqtt_client.connect_async(MQTT_HOST, MQTT_PORT, 60)
            mqtt_client.loop_start()
            break
        except Exception as error:
            print("MQTT connection retry:", error)
            time.sleep(5)


threading.Thread(target=start_mqtt, daemon=True).start()

# ------------------------- Shared page styling -------------------------
STYLE = r"""
:root {
  color-scheme: light;
  --bg: #F7F9FC; --panel: #FFFFFF; --panel2: #EAF2FF;
  --line: #DCE5F1; --text: #14243A; --muted: #607086;
  --orange: #1557B0; --green: #168653; --red: #C8323E; --yellow: #FFD629;
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0; background: var(--bg);
  color: var(--text); font-family: Inter, ui-sans-serif, system-ui, -apple-system, "Segoe UI", Arial, sans-serif;
  line-height: 1.55;
}
a { color: var(--blue, #1557B0); text-decoration: none; }
a:hover { color: #ffd0a5; }
.container { width: min(1160px, calc(100% - 36px)); margin: 0 auto; }
.topbar { border-bottom: 1px solid rgba(255,255,255,.08); background: #1557B0; position: sticky; top: 0; z-index: 5; backdrop-filter: blur(12px); }
.nav { min-height: 72px; display: flex; align-items: center; justify-content: space-between; gap: 20px; flex-wrap: wrap; }
.brand { display: flex; align-items: center; gap: 12px; font-weight: 800; color: white; }
.brand:hover { color: white; }
.brand-mark { display: grid; place-items: center; width: 38px; height: 38px; border-radius: 12px; background: var(--yellow); color: #103D7A; font-weight: 950; }
.brand small { display: block; color: var(--muted); font-size: 10px; font-weight: 700; letter-spacing: 1.5px; text-transform: uppercase; }
.navlinks { display: flex; gap: 7px; flex-wrap: wrap; }
.navlinks a { color: #c6c9d0; padding: 9px 13px; border-radius: 9px; font-size: 14px; font-weight: 700; }
.navlinks a:hover, .navlinks a.active { background: rgba(255,255,255,.16); color: white; }
main { padding: 34px 0 60px; }
.eyebrow { color: #1557B0; text-transform: uppercase; letter-spacing: 2px; font-size: 11px; font-weight: 850; }
h1 { font-size: clamp(30px, 4vw, 46px); line-height: 1.1; margin: 9px 0 12px; letter-spacing: -1.2px; }
h2 { font-size: 22px; margin: 0 0 16px; }
h3 { margin: 0 0 8px; }
.lead { color: var(--muted); max-width: 680px; margin: 0; }
.hero { padding: clamp(28px, 5vw, 56px); border: 1px solid var(--line); border-radius: 22px; background: linear-gradient(115deg, #FFF1A8, #FFE36B 58%, #FFF8D8); position: relative; overflow: hidden; }
.hero:after { content: "WSJ"; position: absolute; right: 25px; bottom: -42px; font-size: clamp(110px, 20vw, 220px); font-weight: 950; color: rgba(255,255,255,.035); letter-spacing: -15px; pointer-events: none; }
.hero-content { position: relative; z-index: 1; max-width: 700px; }
.actions { display: flex; gap: 12px; flex-wrap: wrap; margin-top: 24px; }
.btn { display: inline-flex; align-items: center; justify-content: center; gap: 8px; padding: 12px 18px; border: 0; border-radius: 10px; cursor: pointer; background: #1557B0; color: white; font-weight: 850; font-size: 14px; }
.btn:hover { background: #ff9e47; color: #1b130c; }
.btn.secondary { background: white; color: #1557B0; border: 1px solid #B8CBE5; }
.btn.secondary:hover { background: #3a3f49; }
.section-head { display: flex; justify-content: space-between; align-items: end; gap: 15px; margin: 34px 0 16px; }
.section-head p { color: var(--muted); margin: 0; font-size: 13px; }
.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(215px, 1fr)); gap: 15px; }
.card { background: #FFFFFF; border: 1px solid var(--line); border-radius: 16px; padding: 20px; box-shadow: 0 12px 30px rgba(0,0,0,.12); }
.menu-card { display: flex; flex-direction: column; min-height: 168px; }
.menu-icon { width: 42px; height: 42px; border-radius: 12px; display: grid; place-items: center; background: #FFF4BF; font-size: 22px; margin-bottom: 15px; }
.menu-card p, .muted { color: var(--muted); }
.menu-card p { margin: 4px 0 14px; font-size: 13px; }
.price { color: #1557B0; font-weight: 900; font-size: 19px; margin-top: auto; }
.form-card { max-width: 680px; }
label { display: block; color: #d9dbe0; font-size: 13px; font-weight: 750; margin: 14px 0 7px; }
input, select { width: 100%; background: white; color: var(--text); border: 1px solid #C9D6E7; padding: 12px 13px; border-radius: 9px; font: inherit; outline: none; }
input:focus, select:focus { border-color: #1557B0; box-shadow: 0 0 0 3px rgba(255,138,36,.12); }
.order-card { margin-top: 12px; }
.order-top { display: flex; justify-content: space-between; gap: 15px; flex-wrap: wrap; }
.pill { display: inline-block; padding: 5px 10px; border-radius: 99px; font-size: 11px; font-weight: 850; text-transform: uppercase; letter-spacing: .5px; background: #343943; color: #e8eaf0; }
.pill.placed { background: rgba(255,200,87,.14); color: var(--yellow); }
.pill.preparing { background: rgba(255,138,36,.14); color: #ffad63; }
.pill.out_for_delivery { background: rgba(78,155,255,.14); color: #83baff; }
.pill.delivered { background: rgba(53,201,129,.14); color: #65e3a5; }
.stat { min-height: 145px; }
.stat-label { color: var(--muted); font-size: 12px; font-weight: 850; letter-spacing: 1px; }
.stat-value { font-size: clamp(30px, 5vw, 42px); font-weight: 950; letter-spacing: -1px; margin: 9px 0 2px; }
.stat-note { color: var(--muted); font-size: 12px; }
.stat-icon { float: right; font-size: 23px; }
.status-good { color: var(--green); } .status-bad { color: var(--red); }
.alert-box { border: 1px solid rgba(255,89,100,.35); border-left: 4px solid var(--red); background: rgba(255,89,100,.10); color: #ffd5d8; padding: 16px 18px; border-radius: 12px; margin: 10px 0; }
.safe-box { border: 1px solid rgba(53,201,129,.25); border-left: 4px solid var(--green); background: rgba(53,201,129,.08); color: #baf5d7; padding: 16px 18px; border-radius: 12px; }
.bar-track { height: 8px; background: #343943; border-radius: 20px; overflow: hidden; margin-top: 12px; }
.bar-fill { height: 100%; border-radius: 20px; background: linear-gradient(90deg, var(--green), var(--orange), var(--red)); }
.timeline { display: flex; gap: 8px; align-items: center; margin: 22px 0 8px; }
.step { flex: 1; text-align: center; color: #777e8b; font-size: 11px; font-weight: 800; }
.step-dot { width: 13px; height: 13px; border-radius: 50%; background: #454b56; margin: 0 auto 8px; }
.step.done { color: var(--green); } .step.done .step-dot { background: var(--green); box-shadow: 0 0 0 4px rgba(53,201,129,.12); }
.step-line { height: 2px; flex: .4; background: #3b404a; margin-top: -18px; }
.empty { color: var(--muted); text-align: center; padding: 28px 10px; }
.footer { color: #747b87; font-size: 12px; padding: 25px 0 35px; border-top: 1px solid rgba(255,255,255,.07); }

.shop-layout { display:grid; grid-template-columns:minmax(0, 1fr) 360px; gap:22px; align-items:start; }
.shop-menu .grid { grid-template-columns:repeat(auto-fit,minmax(220px,1fr)); }
.menu-item-top { display:flex; justify-content:space-between; align-items:flex-start; gap:10px; }
.menu-item-top h3 { font-size:17px; }
.menu-item-top .price { margin:0; white-space:nowrap; font-size:16px; }
.menu-actions { display:flex; align-items:center; justify-content:space-between; gap:10px; margin-top:auto; padding-top:12px; border-top:1px solid var(--line); }
.add-btn { padding:9px 15px; }
.cart-panel { position:sticky; top:92px; border:2px solid #F0CE55; border-radius:20px; padding:22px; }
.cart-heading { display:flex; justify-content:space-between; align-items:center; gap:12px; padding-bottom:16px; border-bottom:1px solid var(--line); }
.cart-title { font-size:19px; font-weight:900; }
.clear-btn { border:0; background:transparent; color:#B32632; font-weight:800; cursor:pointer; }
.cart-item { display:flex; align-items:center; justify-content:space-between; gap:8px; padding:13px 0; border-bottom:1px solid var(--line); }
.cart-item-info { display:flex; flex-direction:column; min-width:0; flex:1; font-size:13px; }
.cart-item-info strong { overflow-wrap:anywhere; }
.cart-item-info span { color:var(--muted); font-size:12px; }
.quantity-control { display:flex; align-items:center; gap:9px; }
.quantity-control button { width:29px; height:29px; border:1px solid var(--line); border-radius:50%; background:#fff; color:#1557B0; font-size:18px; font-weight:900; cursor:pointer; }
.cart-line-total { min-width:64px; text-align:right; font-size:12px; font-weight:800; }
.cart-total { display:flex; justify-content:space-between; align-items:center; gap:10px; padding:18px 0; font-weight:800; }
.cart-total strong { font-size:24px; white-space:nowrap; }
.cart-panel label { color:var(--muted); }
.checkout-btn,.whatsapp-btn { width:100%; margin-top:12px; }
.whatsapp-btn { background:#168A50; }
.whatsapp-btn:hover { background:#117341; color:#fff; }
.cart-footnote { color:var(--muted); text-align:center; font-size:11px; margin:13px 0 0; }
@media (max-width: 900px) { .shop-layout { grid-template-columns:1fr; } .cart-panel { position:static; grid-row:1; } }
@media (max-width: 650px) { .nav { padding: 12px 0; } .navlinks { width: 100%; } .navlinks a { padding: 8px 10px; } main { padding-top: 22px; } .timeline { gap: 3px; } .step { font-size: 9px; } }
"""

# Each page body is rendered first, then inserted into the shared shell.
SHELL = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#1557B0">
  <title>{{ page_title }} | {{ stall }}</title>
  <style>""" + STYLE + """</style>
  {% if auto_refresh %}<meta http-equiv="refresh" content="5">{% endif %}
</head>
<body>
<header class="topbar">
  <div class="container nav">
    <a class="brand" href="/">
      <span class="brand-mark">W</span>
      <span>{{ stall }}<small>Street food • made fresh</small></span>
    </a>
    <nav class="navlinks">
      <a href="/" class="{{ 'active' if active == 'home' else '' }}">Home</a>
      <a href="/fridge" class="{{ 'active' if active == 'fridge' else '' }}">Fridge Monitor</a>
      <a href="/delivery" class="{{ 'active' if active == 'delivery' else '' }}">Delivery Tracking</a>
      <a class="whatsapp" style="background:#FFD629;color:#103D7A" href="https://wa.me/60197567340?text=Hi%20Warung%20Selera%20Jalanan%2C%20I%20would%20like%20to%20order." target="_blank" rel="noopener">WhatsApp Order</a>
    </nav>
  </div>
</header>
<main class="container">{{ content|safe }}</main>
<footer class="container footer">{{ stall }} · Fresh food, reliable service.</footer>
</body>
</html>
"""


def render_page(body_template, page_title, active, auto_refresh=False, **context):
    body = render_template_string(body_template, **context)
    return render_template_string(
        SHELL, page_title=page_title, active=active, stall=STALL_NAME,
        content=body, auto_refresh=auto_refresh
    )


# ------------------------- Home and menu -------------------------
HOME_BODY = """
<section class="hero">
  <div class="hero-content">
    <div class="eyebrow">Good food. Good mood.</div>
    <h1>Your favourite local flavours,<br>made fresh every day.</h1>
    <p class="lead">Welcome to {{ stall }}. Add your favourites to the cart and send your order in just a few clicks.</p>
    <div class="actions">
      <a class="btn" href="#menu">Explore menu →</a>
      <a class="btn secondary" href="/fridge">View live fridge status</a>
    </div>
  </div>
</section>

<div class="section-head" id="menu">
  <div><div class="eyebrow">Made for your cravings</div><h2>Our menu</h2></div>
  <p>Choose your favourites · Prices in RM</p>
</div>
<div class="shop-layout">
  <div class="shop-menu">
    <div class="grid">
    {% for item, price in menu.items() %}
      <article class="card menu-card">
        <div class="menu-icon">{{ '🍛' if loop.index <= 4 else ('🥞' if loop.index <= 6 else '🥤') }}</div>
        <div class="menu-item-top"><h3>{{ item }}</h3><div class="price">RM {{ "%.2f"|format(price) }}</div></div>
        <p>Local favourite, prepared fresh to order.</p>
        <div class="menu-actions"><span class="muted">Freshly prepared</span><button class="btn add-btn" type="button" onclick='addToCart({{ item|tojson }}, {{ price }})'>＋ Add</button></div>
      </article>
    {% endfor %}
    </div>
  </div>

  <aside class="card cart-panel" id="cart">
    <div class="cart-heading">
      <div><div class="cart-title">🛒 Your Order Cart</div><div class="muted">Tap Add to select items</div></div>
      <button class="clear-btn" type="button" onclick="clearCart()">Clear</button>
    </div>
    <div id="cart-items"><div class="empty">Your cart is empty.<br>Add food or drinks to get started.</div></div>
    <div class="cart-total"><span>Estimated Total</span><strong id="cart-total">RM 0.00</strong></div>
    <form id="checkout-form" action="/order" method="POST" onsubmit="return prepareCheckout()">
      <label for="customer_name">Your Name</label>
      <input id="customer_name" name="customer_name" maxlength="80" placeholder="Enter your name" required>
      <label for="pickup_note">Pickup Note (Optional)</label>
      <input id="pickup_note" name="pickup_note" maxlength="160" placeholder="e.g. Pickup at 8:30 PM">
      <input type="hidden" name="cart_json" id="cart_json">
      <button class="btn checkout-btn" type="submit">Place Order</button>
      <button class="btn whatsapp-btn" type="button" onclick="sendWhatsAppOrder()">☏ Send Order via WhatsApp</button>
    </form>
    <p class="cart-footnote">Pay via Cash or DuitNow QR at the stall upon pickup.</p>
  </aside>
</div>

<div class="section-head">
  <div><div class="eyebrow">Order activity</div><h2>Recent orders</h2></div>
  <p>{{ orders|length }} order(s)</p>
</div>
{% for order in orders %}
<article class="card order-card">
  <div class="order-top">
    <div><strong>Order #{{ order['order_id'] }}</strong><div class="muted">{{ order['customer_name'] }} · {{ order['items'] }}</div></div>
    <span class="pill {{ order['status']|lower|replace(' ', '_') }}">{{ order['status'] }}</span>
  </div>
  <div class="price">RM {{ "%.2f"|format(order['total']) }}</div>
</article>
{% else %}
<div class="card empty">No orders yet. Your first meal is just a few clicks away.</div>
{% endfor %}

<script>
const cart = {};
const whatsappNumber = "60197567340";
function money(value) { return "RM " + Number(value).toFixed(2); }
function addToCart(name, price) {
  if (!cart[name]) cart[name] = {price: Number(price), quantity: 0};
  cart[name].quantity += 1;
  renderCart();
}
function changeQuantity(name, amount) {
  if (!cart[name]) return;
  cart[name].quantity += amount;
  if (cart[name].quantity <= 0) delete cart[name];
  renderCart();
}
function clearCart() { Object.keys(cart).forEach(name => delete cart[name]); renderCart(); }
function cartTotal() { return Object.values(cart).reduce((sum, item) => sum + item.price * item.quantity, 0); }
function renderCart() {
  const container = document.getElementById('cart-items');
  const names = Object.keys(cart);
  if (!names.length) {
    container.innerHTML = '<div class="empty">Your cart is empty.<br>Add food or drinks to get started.</div>';
  } else {
    container.innerHTML = names.map(name => {
      const item = cart[name];
      const safeName = name.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
      return `<div class="cart-item"><div class="cart-item-info"><strong>${safeName}</strong><span>${money(item.price)} each</span></div><div class="quantity-control"><button type="button" aria-label="Decrease ${safeName}" onclick='changeQuantity(${JSON.stringify(name)}, -1)'>−</button><strong>${item.quantity}</strong><button type="button" aria-label="Increase ${safeName}" onclick='changeQuantity(${JSON.stringify(name)}, 1)'>＋</button></div><div class="cart-line-total">${money(item.price * item.quantity)}</div></div>`;
    }).join('');
  }
  document.getElementById('cart-total').textContent = money(cartTotal());
}
function cartDescription() {
  return Object.entries(cart).map(([name, item]) => `${name} x ${item.quantity} = ${money(item.price * item.quantity)}`).join('\\n');
}
function prepareCheckout() {
  if (!Object.keys(cart).length) { alert('Please add at least one item to your cart.'); return false; }
  document.getElementById('cart_json').value = JSON.stringify(Object.entries(cart).map(([name, item]) => ({item: name, quantity: item.quantity})));
  return true;
}
function sendWhatsAppOrder() {
  const customer = document.getElementById('customer_name').value.trim();
  if (!Object.keys(cart).length) { alert('Please add at least one item to your cart.'); return; }
  if (!customer) { alert('Please enter your name first.'); document.getElementById('customer_name').focus(); return; }
  const note = document.getElementById('pickup_note').value.trim();
  const message = `Hello, I would like to place an order at {{ stall }}.\nName: ${customer}\n\n${cartDescription()}\n\nEstimated Total: ${money(cartTotal())}${note ? `\nPickup Note: ${note}` : ''}`;
  window.open(`https://wa.me/${whatsappNumber}?text=${encodeURIComponent(message)}`, '_blank', 'noopener');
}
renderCart();
</script>
"""


@app.route("/")
def home():
    with get_db() as db:
        orders = db.execute(
            "SELECT * FROM orders ORDER BY created_at DESC LIMIT 20"
        ).fetchall()
    return render_page(
        HOME_BODY, "Home", "home", stall=STALL_NAME, menu=MENU, orders=orders
    )


# ------------------------- Place order -------------------------
@app.route("/order", methods=["POST"])
def place_order():
    customer = request.form.get("customer_name", "").strip()
    pickup_note = request.form.get("pickup_note", "").strip()
    try:
        requested_items = json.loads(request.form.get("cart_json", "[]"))
    except (TypeError, ValueError):
        return "Invalid cart data", 400

    if not customer or not isinstance(requested_items, list) or not requested_items:
        return "Please provide your name and at least one cart item", 400

    order_lines = []
    total = 0.0
    for entry in requested_items:
        if not isinstance(entry, dict):
            return "Invalid cart item", 400
        item = entry.get("item")
        try:
            quantity = int(entry.get("quantity", 0))
        except (TypeError, ValueError):
            return "Invalid quantity", 400
        if item not in MENU or quantity < 1 or quantity > 100:
            return "Invalid cart item or quantity", 400
        line_total = MENU[item] * quantity
        total += line_total
        order_lines.append(f"{item} x {quantity}")

    items = ", ".join(order_lines)
    if pickup_note:
        items += f" (Note: {pickup_note})"
    order_id = uuid.uuid4().hex[:8]
    created_at = datetime.now().astimezone().isoformat(timespec="seconds")

    with db_lock:
        with get_db() as db:
            db.execute(
                """INSERT INTO orders
                (order_id, customer_name, items, total, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?)""",
                (order_id, customer, items, total, "placed", created_at),
            )
            db.commit()

    payload = {
        "orderId": order_id,
        "customer_name": customer,
        "items": order_lines,
        "total": round(total, 2),
        "pickup_note": pickup_note,
    }
    try:
        if mqtt_connected:
            mqtt_client.publish(f"{TOPIC_PREFIX}/orders/new", json.dumps(payload), qos=1)
    except Exception as error:
        print("Order MQTT publish error:", error)

    return redirect(url_for("home"))


# ------------------------- Fridge monitor -------------------------
FRIDGE_BODY = """
<div class="section-head">
  <div>
    <div class="eyebrow">Live IoT monitoring</div>
    <h1>Fridge Monitor</h1>
    <p class="lead">Real-time temperature and humidity readings from your storage unit.</p>
  </div>
  <span class="pill {{ 'delivered' if mqtt_connected else 'placed' }}">{{ 'MQTT connected' if mqtt_connected else 'MQTT reconnecting' }}</span>
</div>

{% set temp = reading.get('temperature') if reading else none %}
{% set humidity = reading.get('humidity') if reading else none %}
{% set hot = temp is not none and temp|float > threshold %}
<div class="grid">
  <section class="card stat">
    <span class="stat-icon">🌡️</span><div class="stat-label">TEMPERATURE</div>
    <div class="stat-value {{ 'status-bad' if hot else 'status-good' }}">{{ (temp|string + ' °C') if temp is not none else '-- °C' }}</div>
    <div class="stat-note">Target: {{ threshold }}°C or below</div>
    <div class="bar-track"><div class="bar-fill" style="width: {{ [((temp|float / 15) * 100), 100]|min if temp is not none else 0 }}%"></div></div>
  </section>
  <section class="card stat">
    <span class="stat-icon">💧</span><div class="stat-label">HUMIDITY</div>
    <div class="stat-value">{{ (humidity|string + ' %') if humidity is not none else '-- %' }}</div>
    <div class="stat-note">Latest sensor humidity reading</div>
  </section>
  <section class="card stat">
    <span class="stat-icon">🚪</span><div class="stat-label">DOOR STATUS</div>
    <div class="stat-value" style="font-size:30px">{{ 'OPEN' if reading and reading.get('door_open') else 'CLOSED' if reading else 'UNKNOWN' }}</div>
    <div class="stat-note">Fridge: {{ reading.get('fridge_id', 'fridge-01') if reading else 'Waiting for sensor' }}</div>
  </section>
</div>

<div class="section-head">
  <div><div class="eyebrow">Storage condition</div><h2>Temperature status</h2></div>
  <p>Auto-refresh every 5 seconds</p>
</div>
{% if not reading %}
  <section class="card empty">Waiting for the first sensor message from your fridge simulator.</section>
{% elif hot %}
  <div class="alert-box"><strong>⚠ HIGH TEMPERATURE WARNING</strong><br>Fridge temperature is above {{ threshold }}°C. Please inspect the fridge and its contents.</div>
{% else %}
  <div class="safe-box"><strong>✓ Temperature within threshold</strong><br>The latest temperature reading is within the configured limit.</div>
{% endif %}

<div class="section-head">
  <div><div class="eyebrow">Event history</div><h2>Recent fridge alerts</h2></div>
  <p>{{ alerts|length }} alert(s) received</p>
</div>
{% for alert in alerts|reverse %}
  <div class="alert-box">
    <div class="order-top"><strong>⚠ HIGH TEMPERATURE ALERT</strong><span class="pill placed">{{ alert.get('fridge_id', 'Fridge') }}</span></div>
    <p>{{ alert.get('message', 'Fridge temperature is too high!') }}</p>
    <strong>{{ alert.get('temperature', 'N/A') }} °C</strong>
    <span class="muted"> · Consecutive readings: {{ alert.get('consecutive_readings', 'N/A') }}</span>
  </div>
{% else %}
  <div class="card empty">No alerts received. The fridge is being monitored.</div>
{% endfor %}
<div class="muted" style="font-size:12px;margin-top:18px">Last sensor timestamp: {{ reading.get('timestamp', 'No reading yet') if reading else 'No reading yet' }}</div>
"""


@app.route("/fridge")
def fridge():
    return render_page(
        FRIDGE_BODY, "Fridge Monitor", "fridge", auto_refresh=True,
        reading=latest_fridge.copy(), alerts=list(fridge_alerts),
        mqtt_connected=mqtt_connected, threshold=ALERT_THRESHOLD_C
    )


# ------------------------- Delivery tracking -------------------------
DELIVERY_BODY = """
<div class="section-head">
  <div>
    <div class="eyebrow">From our kitchen to you</div>
    <h1>Delivery Tracking</h1>
    <p class="lead">Follow the progress of every order. This page refreshes automatically every five seconds.</p>
  </div>
  <span class="pill placed">{{ orders|length }} order(s)</span>
</div>
{% for order in orders %}
  {% set current = order['status']|lower|replace(' ', '_') %}
  {% set stages = ['placed', 'preparing', 'out_for_delivery', 'delivered'] %}
  {% set position = stages.index(current) if current in stages else 0 %}
  <section class="card order-card">
    <div class="order-top">
      <div><div class="eyebrow">Order reference</div><h2 style="margin:4px 0">#{{ order['order_id'] }}</h2><div class="muted">{{ order['customer_name'] }} · {{ order['items'] }}</div></div>
      <span class="pill {{ current }}">{{ order['status'] }}</span>
    </div>
    <div class="price">RM {{ "%.2f"|format(order['total']) }}</div>
    <div class="timeline">
    {% for stage in stages %}
      <div class="step {{ 'done' if loop.index0 <= position else '' }}"><div class="step-dot"></div>{{ stage|replace('_', ' ')|title }}</div>
      {% if not loop.last %}<div class="step-line"></div>{% endif %}
    {% endfor %}
    </div>
    <div class="muted" style="font-size:12px">Created: {{ order['created_at'] }}</div>
  </section>
{% else %}
  <section class="card empty">No orders to track yet. Place an order from the home page to get started.</section>
{% endfor %}
"""


@app.route("/delivery")
def delivery():
    with get_db() as db:
        orders = db.execute(
            "SELECT * FROM orders ORDER BY created_at DESC"
        ).fetchall()
    return render_page(
        DELIVERY_BODY, "Delivery Tracking", "delivery",
        auto_refresh=True, orders=orders
    )


# ------------------------- Docker health check -------------------------
@app.route("/health")
def health():
    try:
        with get_db() as db:
            db.execute("SELECT 1")
        return jsonify({
            "status": "healthy",
            "mqtt_connected": mqtt_connected
        }), 200
    except Exception as error:
        return jsonify({"status": "unhealthy", "error": str(error)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT)

