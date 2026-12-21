from __future__ import annotations

import os

from flask_jwt_extended import JWTManager
from flask_socketio import SocketIO


jwt = JWTManager()
socketio = SocketIO()

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:8080").split(",")
    if origin.strip()
]
