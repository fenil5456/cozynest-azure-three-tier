#!/bin/bash
# CozyNest - Order API setup for an Ubuntu VM.
# Paste this whole script into: VM -> Operations -> Run command -> RunShellScript -> Run
set -e
export DEBIAN_FRONTEND=noninteractive

apt-get update -y
apt-get install -y python3-flask gunicorn

mkdir -p /opt/cozynest

cat > /opt/cozynest/order_api.py <<'PYEOF'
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
PYEOF

cat > /etc/systemd/system/cozynest-order-api.service <<'SVCEOF'
[Unit]
Description=CozyNest Order Processing API
After=network.target

[Service]
User=azureuser
WorkingDirectory=/opt/cozynest
ExecStart=/usr/bin/gunicorn --workers 2 --bind 0.0.0.0:5000 order_api:app
Restart=always

[Install]
WantedBy=multi-user.target
SVCEOF

systemctl daemon-reload
systemctl enable --now cozynest-order-api
sleep 4
echo "--- service status ---"
systemctl is-active cozynest-order-api
echo "--- health check ---"
curl -s http://localhost:5000/health
echo
