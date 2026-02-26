# Project: Order915

A robust Python CLI tool designed to automate Zerodha order placements at precisely 9:15 AM (or any specified time). It features an automated local web server to streamline the login and token capture process.

## Key Features

- **Automated Authentication**: Spins up a local web server to capture the Kite Connect request token automatically after login.
- **Precision Timing**: Waits until the exact second (default 09:15:00) to trigger the order, utilizing a hybrid sleep/busy-wait strategy for accuracy.
- **CLI Interface**: Accepts order parameters (Symbol, Quantity) and configuration via command-line arguments.
- **Web UI**: A FastAPI-based web interface for managing and tracking orders.
- **Safety**: Includes a `--dry-run` mode to test the timing logic without placing real orders.

## Architecture

The project consists of:
1.  **CLI**: `place_it.py` for command-line order placement.
2.  **Web UI**: `main.py` using FastAPI for a browser-based experience.

### Web UI Components

1.  **FastAPI Backend**:
    - **Multi-User Support**: Uses `SessionMiddleware` to store API credentials and access tokens in encrypted client-side cookies, making the server stateless and supporting multiple simultaneous users.
    - **Order Management**: Manages order state and background placement tasks.
    - **Authentication**: Handles Zerodha OAuth callback and stores tokens in the user's session.
    - **Endpoints**: Provides endpoints for order creation, status polling, and log retrieval.

2.  **Minimalist Frontend**:
    - Uses Pico.css for a sleek, responsive design.
    - Features a terminal-inspired log viewer that polls the API for real-time updates.

1.  **TokenHandler (HTTP Server)**: 
    - Listens on `http://127.0.0.1:8080/`.
    - Intercepts the redirect from Zerodha containing the `request_token`.
    - Eliminates the need for manual copy-pasting of tokens.

2.  **Scheduler**:
    - Calculates the time difference between `now` and the target time.
    - Uses `time.sleep()` for long waits and a busy loop for the final second to minimize latency.

3.  **Order Execution**:
    - Uses `kiteconnect` to place a CNC (Delivery) Market Buy order.
    - Configurable for other order types if needed by modifying the code.

## Requirements

- Python 3.x
- Dependencies listed in `pip-requirements.txt` (mainly `kiteconnect`)
- A Valid Zerodha Kite Connect Developer App (API Key & Secret)