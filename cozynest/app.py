"""
CozyNest - Home Decor E-Commerce Website (Flask)

Runs in TWO modes automatically:
  1. LOCAL mode  (no Azure settings)  -> uses built-in sample products + local images.
     Perfect for testing in VS Code before touching Azure.
  2. AZURE mode  (app settings present) -> Azure SQL for data, Blob Storage for images,
     Key Vault for secrets, Order service behind an Internal Load Balancer.

App settings (Azure App Service -> Environment variables):
  SQL_SERVER      e.g. sql-cozynest-123.database.windows.net
  SQL_DATABASE    e.g. sqldb-cozynest
  SQL_USER        e.g. cozyadmin
  KEY_VAULT_NAME  e.g. kv-cozynest-123
  STORAGE_ACCOUNT e.g. stcozynest123
  BLOB_CONTAINER  product-images
  ORDER_API_URL   e.g. http://10.0.2.10
"""
import logging
import mimetypes
import os
import uuid

# Optional: Application Insights telemetry (starts only when the connection string app
# setting exists - Azure adds it when you turn on Application Insights in Phase 9).
if os.environ.get("APPLICATIONINSIGHTS_CONNECTION_STRING"):
    try:
        from azure.monitor.opentelemetry import configure_azure_monitor
        configure_azure_monitor()
    except Exception as exc:
        logging.warning("Application Insights not started: %s", exc)

import requests
from flask import (Flask, Response, abort, flash, jsonify, redirect,
                   render_template, request, send_from_directory, session, url_for)
from werkzeug.utils import secure_filename

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("cozynest")

# ----------------------------------------------------------------------------
# Settings (read from environment variables - never hard-code secrets!)
# ----------------------------------------------------------------------------
SQL_SERVER = os.environ.get("SQL_SERVER")
SQL_DATABASE = os.environ.get("SQL_DATABASE", "sqldb-cozynest")
SQL_USER = os.environ.get("SQL_USER", "cozyadmin")
KEY_VAULT_NAME = os.environ.get("KEY_VAULT_NAME")
STORAGE_ACCOUNT = os.environ.get("STORAGE_ACCOUNT")
BLOB_CONTAINER = os.environ.get("BLOB_CONTAINER", "product-images")
ORDER_API_URL = os.environ.get("ORDER_API_URL")

USE_SQL = bool(SQL_SERVER)

# ----------------------------------------------------------------------------
# Secrets from Azure Key Vault (using the web app's Managed Identity)
# ----------------------------------------------------------------------------
_credential = None
_secret_cache = {}


def get_credential():
    """DefaultAzureCredential = Managed Identity in Azure, your 'az login'/VS Code login locally."""
    global _credential
    if _credential is None:
        from azure.identity import DefaultAzureCredential
        _credential = DefaultAzureCredential()
    return _credential


def get_secret(secret_name, env_name):
    """1) environment variable (local testing) 2) Key Vault (Azure)."""
    value = os.environ.get(env_name)
    if value:
        return value
    if not KEY_VAULT_NAME:
        return None
    if secret_name not in _secret_cache:
        from azure.keyvault.secrets import SecretClient
        client = SecretClient(
            vault_url=f"https://{KEY_VAULT_NAME}.vault.azure.net",
            credential=get_credential())
        _secret_cache[secret_name] = client.get_secret(secret_name).value
    return _secret_cache[secret_name]


app = Flask(__name__)
try:
    app.secret_key = get_secret("flask-secret-key", "FLASK_SECRET_KEY") or "local-dev-only-secret"
except Exception as exc:  # Key Vault unreachable -> do not crash the whole site
    log.error("Could not read flask-secret-key from Key Vault: %s", exc)
    app.secret_key = os.urandom(24)

# ----------------------------------------------------------------------------
# Data layer: Azure SQL (pymssql) or local sample data
# ----------------------------------------------------------------------------
SAMPLE_PRODUCTS = [
    {"ProductId": 1, "Name": "Boho Macrame Wall Hanging", "Category": "Wall Art",
     "Price": 1299, "ImageFile": "product-01.png", "Stock": 25,
     "Description": "Hand-knotted cotton macrame that adds a soft, earthy texture to any bare wall."},
    {"ProductId": 2, "Name": "Abstract Canvas Painting", "Category": "Wall Art",
     "Price": 2499, "ImageFile": "product-02.png", "Stock": 12,
     "Description": "Large 24x36 inch canvas in calming sage, sand and terracotta tones."},
    {"ProductId": 3, "Name": "Rattan Pendant Lamp", "Category": "Lighting",
     "Price": 3199, "ImageFile": "product-03.png", "Stock": 9,
     "Description": "Woven rattan shade that casts warm, patterned light across your living room."},
    {"ProductId": 4, "Name": "Warm Glow Table Lamp", "Category": "Lighting",
     "Price": 1899, "ImageFile": "product-04.png", "Stock": 18,
     "Description": "Ceramic base table lamp with a linen shade - ideal for bedside tables."},
    {"ProductId": 5, "Name": "Velvet Cushion Cover Set (2)", "Category": "Cushions & Throws",
     "Price": 799, "ImageFile": "product-05.png", "Stock": 40,
     "Description": "Super-soft velvet covers, 16x16 inch, concealed zip, machine washable."},
    {"ProductId": 6, "Name": "Chunky Knit Throw Blanket", "Category": "Cushions & Throws",
     "Price": 1599, "ImageFile": "product-06.png", "Stock": 22,
     "Description": "Oversized chunky knit throw to keep your sofa corner cozy all winter."},
    {"ProductId": 7, "Name": "Ceramic Vase - Matte Sage", "Category": "Vases & Planters",
     "Price": 999, "ImageFile": "product-07.png", "Stock": 30,
     "Description": "Minimal matte-finish ceramic vase, perfect for dried pampas or fresh flowers."},
    {"ProductId": 8, "Name": "Terracotta Planter Set (3)", "Category": "Vases & Planters",
     "Price": 1199, "ImageFile": "product-08.png", "Stock": 35,
     "Description": "Three hand-finished terracotta planters in graduated sizes with drainage holes."},
    {"ProductId": 9, "Name": "Jute Round Rug", "Category": "Rugs",
     "Price": 2799, "ImageFile": "product-09.png", "Stock": 14,
     "Description": "4-foot natural jute rug with braided edge - durable and beautifully textured."},
    {"ProductId": 10, "Name": "Wooden Wall Clock", "Category": "Wall Art",
     "Price": 1499, "ImageFile": "product-10.png", "Stock": 20,
     "Description": "Silent-sweep quartz clock in sheesham wood with a matte black frame."},
]
LOCAL_ORDERS = []


def db_connection():
    import pymssql
    return pymssql.connect(
        server=SQL_SERVER,
        user=SQL_USER,
        password=get_secret("sql-admin-password", "SQL_PASSWORD"),
        database=SQL_DATABASE,
        login_timeout=10,
        timeout=15,
        as_dict=True,
    )


def list_products(category=None):
    if not USE_SQL:
        return [p for p in SAMPLE_PRODUCTS if not category or p["Category"] == category]
    conn = db_connection()
    try:
        cur = conn.cursor()
        sql = "SELECT ProductId, Name, Category, Description, Price, ImageFile, Stock FROM Products"
        if category:
            cur.execute(sql + " WHERE Category = %s ORDER BY ProductId", (category,))
        else:
            cur.execute(sql + " ORDER BY ProductId")
        return cur.fetchall()
    finally:
        conn.close()


def get_product(product_id):
    for p in list_products():
        if p["ProductId"] == product_id:
            return p
    return None


def save_order(customer, items, total, order_ref, processed_by):
    """Stores the order. Returns the new OrderId."""
    if not USE_SQL:
        order_id = 1001 + len(LOCAL_ORDERS)
        LOCAL_ORDERS.append({"id": order_id, "ref": order_ref, "customer": customer,
                             "items": items, "total": total})
        return order_id
    conn = db_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO Orders (OrderRef, CustomerName, Email, Address, TotalAmount, ProcessedBy) "
            "OUTPUT INSERTED.OrderId VALUES (%s, %s, %s, %s, %s, %s)",
            (order_ref, customer["name"], customer["email"], customer["address"], total, processed_by),
        )
        order_id = cur.fetchone()["OrderId"]
        for it in items:
            cur.execute(
                "INSERT INTO OrderItems (OrderId, ProductId, Quantity, UnitPrice) VALUES (%s, %s, %s, %s)",
                (order_id, it["id"], it["qty"], it["price"]),
            )
        conn.commit()
        return order_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ----------------------------------------------------------------------------
# Cart helpers (cart lives in the browser session)
# ----------------------------------------------------------------------------
def cart_items():
    cart = session.get("cart", {})
    items, total = [], 0.0
    for pid, qty in cart.items():
        product = get_product(int(pid))
        if not product:
            continue
        price = float(product["Price"])
        items.append({"id": product["ProductId"], "name": product["Name"], "image": product["ImageFile"],
                      "price": price, "qty": qty, "subtotal": price * qty})
        total += price * qty
    return items, total


@app.context_processor
def inject_cart_count():
    return {"cart_count": sum(session.get("cart", {}).values())}


@app.template_filter("inr")
def inr(value):
    return "\u20b9{:,.0f}".format(float(value))


# ----------------------------------------------------------------------------
# Pages
# ----------------------------------------------------------------------------
@app.route("/")
def home():
    category = request.args.get("category")
    try:
        products = list_products(category)
        categories = sorted({p["Category"] for p in list_products()})
    except Exception as exc:
        log.exception("Database error: %s", exc)
        msg = "We could not load products right now. Please try again shortly."
        return render_template("error.html", message=msg), 503
    return render_template("index.html", products=products, categories=categories, active=category)


@app.route("/product/<int:product_id>")
def product_detail(product_id):
    product = get_product(product_id)
    if not product:
        abort(404)
    return render_template("product.html", p=product)


@app.route("/cart")
def cart():
    items, total = cart_items()
    return render_template("cart.html", items=items, total=total)


@app.route("/cart/add/<int:product_id>", methods=["POST"])
def cart_add(product_id):
    if not get_product(product_id):
        abort(404)
    cart_data = session.get("cart", {})
    cart_data[str(product_id)] = cart_data.get(str(product_id), 0) + 1
    session["cart"] = cart_data
    flash("Added to your cart.")
    return redirect(request.referrer or url_for("home"))


@app.route("/cart/remove/<int:product_id>", methods=["POST"])
def cart_remove(product_id):
    cart_data = session.get("cart", {})
    cart_data.pop(str(product_id), None)
    session["cart"] = cart_data
    return redirect(url_for("cart"))


def call_order_service(payload):
    """Calls the Order Processing API on the VMs through the INTERNAL load balancer."""
    if not ORDER_API_URL:
        return {"status": "confirmed", "order_ref": "LOCAL-" + uuid.uuid4().hex[:6].upper(),
                "processed_by": "local-dev"}
    response = requests.post(f"{ORDER_API_URL}/api/process-order", json=payload, timeout=5)
    response.raise_for_status()
    return response.json()


@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    items, total = cart_items()
    if not items:
        flash("Your cart is empty.")
        return redirect(url_for("home"))
    if request.method == "POST":
        customer = {"name": request.form["name"].strip(), "email": request.form["email"].strip(),
                    "address": request.form["address"].strip()}
        if not all(customer.values()):
            flash("Please fill in all the fields.")
            return render_template("checkout.html", items=items, total=total)
        try:
            result = call_order_service({"customer": customer["name"], "total": total, "items": len(items)})
            order_id = save_order(customer, items, total, result["order_ref"], result["processed_by"])
        except Exception as exc:
            log.exception("Checkout failed: %s", exc)
            flash("Sorry, we could not place your order right now. Please try again.")
            return render_template("checkout.html", items=items, total=total), 503
        session["cart"] = {}
        session["last_order"] = {"id": order_id, "ref": result["order_ref"],
                                 "processed_by": result["processed_by"], "total": total}
        return redirect(url_for("order_success"))
    return render_template("checkout.html", items=items, total=total)


@app.route("/order-success")
def order_success():
    order = session.get("last_order")
    if not order:
        return redirect(url_for("home"))
    return render_template("success.html", order=order)


# ----------------------------------------------------------------------------
# Product images (served from private Blob Storage using Managed Identity)
# ----------------------------------------------------------------------------
_blob_service = None


@app.route("/img/<path:filename>")
def product_image(filename):
    global _blob_service
    filename = secure_filename(filename)
    if not filename:
        abort(404)
    if not STORAGE_ACCOUNT:  # local mode
        return send_from_directory(os.path.join(app.root_path, "static", "img"), filename)
    try:
        if _blob_service is None:
            from azure.storage.blob import BlobServiceClient
            _blob_service = BlobServiceClient(
                account_url=f"https://{STORAGE_ACCOUNT}.blob.core.windows.net", credential=get_credential())
        data = _blob_service.get_blob_client(BLOB_CONTAINER, filename).download_blob().readall()
    except Exception as exc:
        log.warning("Image %s could not be read from Blob Storage: %s", filename, exc)
        abort(404)
    resp = Response(data, mimetype=mimetypes.guess_type(filename)[0] or "application/octet-stream")
    resp.headers["Cache-Control"] = "public, max-age=3600"
    return resp


# ----------------------------------------------------------------------------
# Health + status endpoints (handy for demos, monitoring and troubleshooting)
# ----------------------------------------------------------------------------
@app.route("/health")
def health():
    return "OK", 200


@app.route("/status")
def status():
    """Shows which Azure services are wired up. Never returns secrets."""
    return jsonify({
        "app": "CozyNest",
        "database": "azure-sql" if USE_SQL else "local-sample-data",
        "images": "azure-blob" if STORAGE_ACCOUNT else "local-files",
        "secrets": "azure-key-vault" if KEY_VAULT_NAME else "environment-variables",
        "order_service": ORDER_API_URL or "local-simulation",
    })


@app.errorhandler(404)
def not_found(_):
    return render_template("error.html", message="That page could not be found."), 404


if __name__ == "__main__":
    app.run(debug=True)
