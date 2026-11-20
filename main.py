# ========================================================
# THE TRUNK: main.py
# Connects all backend branches and serves the application
# ========================================================
import os
from app import create_app
from app.config import PORT

# Main Flask app instance (used directly by Gunicorn on Render via `main:app`)
app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT)
