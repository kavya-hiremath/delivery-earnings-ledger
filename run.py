"""Application entry point for Delivery Earnings and Payment Ledger System."""

import os
from dotenv import load_dotenv

# Load environment variables from .env before importing the app
load_dotenv()

from app import create_app  # noqa: E402

app = create_app()


if __name__ == "__main__":
    debug_mode = os.getenv("FLASK_ENV", "production").lower() == "development"
    port = int(os.getenv("PORT", "5000"))
    host = os.getenv("HOST", "127.0.0.1")
    app.run(host=host, port=port, debug=debug_mode)
