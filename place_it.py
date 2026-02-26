#!/usr/bin/env python3.13
import argparse
import webbrowser
import time
import datetime
import logging
import os
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs
from kiteconnect import KiteConnect

# --- Configuration ---
# You can either set these here or use environment variables
API_KEY = os.getenv("KITE_API_KEY", "YOUR_API_KEY_HERE")
API_SECRET = os.getenv("KITE_API_SECRET", "YOUR_API_SECRET_HERE")
REDIRECT_PORT = 8080
REDIRECT_URL = f"http://127.0.0.1:{REDIRECT_PORT}/"

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S"
)
logger = logging.getLogger(__name__)

# Global variable to store the captured request token
captured_token = None

class TokenHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        global captured_token
        logger.info(f"Received request: {self.path}")
        parsed_path = urlparse(self.path)
        query_params = parse_qs(parsed_path.query)

        if "request_token" in query_params:
            captured_token = query_params["request_token"][0]
            self.send_response(200)
            self.send_header("Content-type", "text/html")
            self.end_headers()
            self.wfile.write(b"<h1>Token captured successfully!</h1><p>You can close this window and return to the terminal.</p>")
            logger.info("Request token found in URL parameters.")
        else:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b"<h1>Missing request_token</h1>")
            logger.warning("Request token NOT found in URL parameters.")

    def log_message(self, format, *args):
        # Allow default server logging for debugging if needed, or keep suppressed but use logger
        return

def get_access_token(kite, host, port):
    """
    Launches a local web server, opens the login page, and captures the request_token.
    Then generates and returns the access_token.
    """
    global captured_token
    
    login_url = kite.login_url()
    logger.info(f"Initiating login flow...")
    
    server_url = f"http://{host}:{port}/"
    logger.info(f"Starting local server at {server_url}")
    try:
        server = HTTPServer((host, port), TokenHandler)
    except OSError as e:
        logger.error(f"Could not start server on {host}:{port}. Error: {e}")
        logger.error("Try specifying a different port using --port <port_number>")
        sys.exit(1)

    time.sleep(1)

    logger.info(f"Opening browser: {login_url}")
    webbrowser.open_new(login_url)

    logger.info("Waiting for callback with request_token...")
    
    # Wait for the token
    while captured_token is None:
        server.handle_request()
    
    server.server_close()
    logger.info("Request token captured.")

    try:
        data = kite.generate_session(captured_token, api_secret=API_SECRET)
        return data["access_token"]
    except Exception as e:
        logger.error(f"Failed to generate session: {e}")
        sys.exit(1)

def wait_for_market_open(target_time_str="21:41:00"):
    """
    Waits until the target time (default 9:15 AM) matches the current time.
    """
    target_time = datetime.datetime.strptime(target_time_str, "%H:%M:%S").time()
    now = datetime.datetime.now()
    
    # If target time is today but has passed, or if we want to run for tomorrow, logic could be added.
    # For now, assuming script is run before 9:15 AM on the same day.
    target_datetime = datetime.datetime.combine(datetime.date.today(), target_time)
    
    if now > target_datetime:
        logger.warning(f"Target time {target_time_str} has already passed for today.")
        choice = input("Do you want to place the order IMMEDIATELY? (y/n): ").lower()
        if choice != 'y':
            logger.info("Exiting...")
            sys.exit(0)
        return

    logger.info(f"Waiting for {target_time_str}...")
    
    while True:
        now = datetime.datetime.now()
        remaining = (target_datetime - now).total_seconds()
        
        if remaining <= 0:
            break
        
        # Sleep logic to reduce CPU usage but remain precise
        if remaining > 60:
            t = 30
            time.sleep(t)
            logger.info(f"Waiting for {t}...")
        elif remaining > 10:
            t = 1
            time.sleep(t)
            logger.info(f"Waiting for {t}...")
        elif remaining > 1:
            t = 0.1
            time.sleep(t)
            logger.info(f"Waiting for {t}...")
        else:
            # Busy wait for the last second for maximum precision
            pass

def place_order(kite, symbol, quantity, price=None, is_dry_run=False):
    """
    Places a buy order.
    """
    if price:
        logger.info(f"Placing order: BUY {quantity} {symbol} at {price} (CNC)")
        order_type = kite.ORDER_TYPE_LIMIT
    else:
        logger.info(f"Placing order: BUY {quantity} {symbol} (CNC)")
        order_type = kite.ORDER_TYPE_MARKET
    
    if is_dry_run:
        logger.info("[DRY RUN] Order would be placed here.")
        return

    try:
        order_id = kite.place_order(
            tradingsymbol=symbol,
            exchange=kite.EXCHANGE_NSE,
            transaction_type=kite.TRANSACTION_TYPE_BUY,
            quantity=quantity,
            variety=kite.VARIETY_REGULAR,
            order_type=order_type,
            price=price,
            product=kite.PRODUCT_CNC,
            validity=kite.VALIDITY_DAY
        )
        logger.info(f"Order placed successfully! Order ID: {order_id}")
    except Exception as e:
        logger.error(f"Error placing order: {e}")

def main():
    parser = argparse.ArgumentParser(description="Place a Zerodha order at a specific time (default 9:15 AM).")
    parser.add_argument("--symbol", type=str, required=True, help="Trading symbol (e.g., RELIANCE, INFY)")
    parser.add_argument("--quantity", type=int, required=True, help="Quantity to buy")
    parser.add_argument("--price", type=float, help="Price for limit order (optional)")
    parser.add_argument("--api-key", type=str, help="Kite Connect API Key (overrides env var)")
    parser.add_argument("--api-secret", type=str, help="Kite Connect API Secret (overrides env var)")
    parser.add_argument("--time", type=str, default="19:49:00", help="Time to place order (HH:MM:SS), default 09:15:00")
    parser.add_argument("--port", type=int, default=8080, help="Local server port for token capture (default: 8080)")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Local server host (default: 127.0.0.1)")
    parser.add_argument("--dry-run", action="store_true", help="Simulate the wait but do not place actual order")

    args = parser.parse_args()

    # Credential Resolution
    global API_KEY, API_SECRET, REDIRECT_PORT, REDIRECT_URL
    if args.api_key: API_KEY = args.api_key
    if args.api_secret: API_SECRET = args.api_secret
    
    # Update global redirect config based on args
    REDIRECT_PORT = args.port
    REDIRECT_URL = f"http://{args.host}:{REDIRECT_PORT}/"

    if not API_KEY or API_KEY == "YOUR_API_KEY_HERE":
        logger.error("API_KEY is missing. Set KITE_API_KEY env var or update script.")
        sys.exit(1)
    if not API_SECRET or API_SECRET == "YOUR_API_SECRET_HERE":
        logger.error("API_SECRET is missing. Set KITE_API_SECRET env var or update script.")
        sys.exit(1)

    # Initialize Kite
    kite = KiteConnect(api_key=API_KEY)

    # Authentication
    try:
        access_token = get_access_token(kite, args.host, args.port)
        kite.set_access_token(access_token)
        logger.info("Authenticated successfully.")
    except Exception as e:
        logger.error(f"Authentication failed: {e}")
        sys.exit(1)

    # Wait for time
    wait_for_market_open(args.time)

    # Execute
    place_order(kite, args.symbol, args.quantity, args.price, args.dry_run)

if __name__ == "__main__":
    main()
