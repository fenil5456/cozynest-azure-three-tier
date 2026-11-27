"""CozyNest Order Processing API - runs on the backend VMs (port 5000).
The storefront (App Service) calls it through the INTERNAL load balancer.
The response includes the VM's hostname so you can SEE load balancing work."""
import datetime
import socket
import uuid

from flask import Flask, jsonify, request

app = Flask(__name__)


@app.route("/health")
def health():
    return jsonify(status="ok", host=socket.gethostname())


@app.route("/api/process-order", methods=["POST"])
def process_order():
    data = request.get_json(silent=True) or {}
    if "customer" not in data or "total" not in data:
        return jsonify(status="error", message="customer and total are required"), 400
    return jsonify(
        status="confirmed",
        order_ref="CN-" + uuid.uuid4().hex[:8].upper(),
        processed_by=socket.gethostname(),
        processed_at=datetime.datetime.utcnow().isoformat() + "Z",
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
