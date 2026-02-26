# Paisa Pal 🤑

A few Zerodha portfolio things automated 🤖

## Features
- A Python script and a web app to place orders on Zerodha Kite at sharp 9:15 AM (default) or whatever time specified.
- [TODO] Trailing Stoploss

## Setup

### Prerequisites

1.  **Kite Connect Account**: Sign up at [Kite Connect Developer Portal](https://developers.kite.trade/).
2.  **Create App**: Create a new app and note down the **API Key** and **API Secret**.
3.  **Redirect URL**: Set the Redirect URL of your app in the Kite Developer console to:
    `http://127.0.0.1:8080/`

### Installation

#### Linux / macOS
1.  Ensure Python 3 is installed.
2.  Install dependencies (use python3.13 if available):
    ```bash
    python3.13 -m pip install -r pip-requirements.txt
    ```
    or
    ```bash
    pip install -r pip-requirements.txt
    ```

#### Windows
1.  **Install Python**: Download and install the latest Python 3 version from [python.org](https://www.python.org/downloads/windows/).
    *   **Important**: Check the box **"Add Python to PATH"** during installation.
2.  **Open Terminal**: Press `Win + R`, type `powershell` or `cmd`, and press Enter.
3.  **Install Dependencies**: Run the following command:
    ```powershell
    pip install -r pip-requirements.txt
    ```

## Usage

### 1. Configuration (Optional)
You can set your API keys as environment variables to avoid passing them every time:

**Linux/macOS:**
```bash
export KITE_API_KEY="your_api_key"
export KITE_API_SECRET="your_api_secret"
```

**Windows (PowerShell):**
```powershell
$env:KITE_API_KEY="your_api_key"
$env:KITE_API_SECRET="your_api_secret"
```

### 2. Running the Script

Run the script providing the stock symbol and quantity.

**Basic Example (Market Order at 09:15 AM):**
```bash
python place_it.py --symbol INFY --quantity 1
```

**Limit Order at Specific Price:**
```bash
python place_it.py --symbol RELIANCE --quantity 10 --price 2500.50
```

**Custom Time:**
To place an order at a different time (e.g., 9:20:00):
```bash
python place_it.py --symbol TATASTEEL --quantity 50 --time 09:20:00
```

### 3. Running the Web UI

You can also use the web interface to manage orders.

1.  **Start the server**:
    ```bash
    ./main.py
    # OR if that doesn't work:
    python3.13 main.py
    ```
2.  **Open in browser**: Navigate to `http://127.0.0.1:8000/`.
3.  **Setup**: On your first visit, enter your **API Key** and **API Secret**. This is stored in your secure session.
4.  **Create Order**: Enter the Symbol and Quantity. Optionally, provide a **Price** (for a Limit Order) and a **Target Time** (default is 09:15).
5.  **Track**: After authenticating with Zerodha, you will be redirected to a tracker page to monitor the order status and logs in real-time.

**Note**: Ensure your Zerodha App's Redirect URL is set to `http://127.0.0.1:8000/callback` when using the Web UI.

**With API Keys (if not set in env):**
```bash
python place_it.py --symbol RELIANCE --quantity 10 --api-key your_key --api-secret your_secret
```

**Custom Port and Host:**
If port 8080 is in use or you need to bind to a different host:
```bash
python place_it.py --symbol INFY --quantity 1 --port 3000 --host localhost
```

**Test Run (Dry Run):**
Use `--dry-run` to test the login and timing without placing an actual order.
```bash
python place_it.py --symbol INFY --quantity 1 --dry-run
```

## Troubleshooting

### Server Not Responding / Token Not Captured
If you see "No response" or the browser fails to load `localhost:8080`:
1.  **Check Redirect URL**: Ensure your Zerodha App's Redirect URL is set exactly to `http://127.0.0.1:8080/` (or whatever host/port you use).
2.  **Port Conflict**: Port 8080 might be in use. Try a different port:
    ```bash
    python place_it.py ... --port 8081
    ```
    (Remember to update your Zerodha App's Redirect URL to match: `http://127.0.0.1:8081/`)
3.  **Host Binding**: On some systems (especially Windows), `localhost` might be preferred over `127.0.0.1`. Try:
    ```bash
    python place_it.py ... --host localhost
    ```
4.  **Firewall**: Ensure your firewall allows local connections on the specified port.

## How it works

1.  The script will open your default web browser to the Zerodha Login page.
2.  Login with your credentials.
3.  Upon success, you will be redirected to `http://127.0.0.1:8080/`.
4.  The script captures the token automatically, authenticates, and then waits for the target time.
5.  At the target time, the order is triggered:
    - If a **Price** was provided, it places a **LIMIT** order.
    - If no price was provided, it places a **MARKET** order.
