#!/usr/bin/env python3.13
import asyncio
import datetime
import uuid
import os
import logging
import secrets
from typing import Dict, List, Optional

from fastapi import FastAPI, Request, Form, BackgroundTasks, HTTPException, Depends
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from kiteconnect import KiteConnect

# --- Logging Configuration ---
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler("app.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

app = FastAPI()

# Generate a random secret key for signing session cookies.
# In a persistent production environment, this should be fixed (e.g., env var).
# For this tool, a random key on startup is acceptable (invalidates sessions on restart).
SECRET_KEY = os.environ.get("SECRET_KEY", secrets.token_hex(32))
app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY)

templates = Jinja2Templates(directory="templates")

# --- Order Model ---
class Order:
    def __init__(self, symbol: str, quantity: int, api_key: str, access_token: str, target_time: Optional[datetime.time] = None, price: Optional[float] = None):
        self.id = str(uuid.uuid4())
        self.symbol = symbol
        self.quantity = quantity
        self.price = price
        self.api_key = api_key
        self.access_token = access_token
        self.target_time = target_time
        self.state = "PENDING"  # PENDING, COMPLETE
        self.flag = None        # SUCCESSFUL, FAILED
        self.logs: List[str] = []
        self.created_at = datetime.datetime.now()

    def add_log(self, message: str):
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        log_entry = f"[{timestamp}] {message}"
        self.logs.append(log_entry)
        # Also log to server logs
        logger.info(f"Order {self.id}: {message}")

orders: Dict[str, Order] = {}

# --- Background Process ---
async def run_order_process(order_id: str):
    order = orders.get(order_id)
    if not order:
        logger.warning(f"Order {order_id} not found in background task.")
        return

    logger.info(f"Starting background process for order {order_id} ({order.symbol})")
    order.add_log(f"Process started for {order.symbol}")
    
    if not order.access_token:
        msg = "Error: No access token found in order context."
        order.add_log(msg)
        order.state = "COMPLETE"
        order.flag = "FAILED"
        logger.error(f"Order {order_id} failed: {msg}")
        return

    kite = KiteConnect(api_key=order.api_key)
    kite.set_access_token(order.access_token)

    # Wait for target time
    target_time = order.target_time or datetime.time(9, 15, 0)
    now = datetime.datetime.now()
    target_dt = datetime.datetime.combine(now.date(), target_time)

    if now > target_dt:
        order.add_log(f"Target time {target_time.strftime('%H:%M:%S')} has already passed for today. Placing immediately.")
    else:
        order.add_log(f"Waiting for {target_time.strftime('%H:%M:%S')}...")
        logger.info(f"Order {order_id} waiting until {target_dt}")
        while True:
            now = datetime.datetime.now()
            remaining = (target_dt - now).total_seconds()
            if remaining <= 0:
                break
            
            if remaining > 60:
                order.add_log(f"Time remaining: {int(remaining // 60)}m {int(remaining % 60)}s")
                await asyncio.sleep(60)
            elif remaining > 10:
                await asyncio.sleep(5)
            else:
                await asyncio.sleep(0.1)

    # Place order
    if order.price:
        order.add_log(f"Placing limit order: BUY {order.quantity} {order.symbol} at {order.price}")
        order_type = kite.ORDER_TYPE_LIMIT
    else:
        order.add_log(f"Placing market order: BUY {order.quantity} {order.symbol}")
        order_type = kite.ORDER_TYPE_MARKET

    try:
        order_id_kite = kite.place_order(
            tradingsymbol=order.symbol,
            exchange=kite.EXCHANGE_NSE,
            transaction_type=kite.TRANSACTION_TYPE_BUY,
            quantity=order.quantity,
            variety=kite.VARIETY_REGULAR,
            order_type=order_type,
            price=order.price,
            product=kite.PRODUCT_CNC,
            validity=kite.VALIDITY_DAY
        )
        msg = f"Order placed successfully! Kite Order ID: {order_id_kite}"
        order.add_log(msg)
        order.flag = "SUCCESSFUL"
        logger.info(f"Order {order_id} successful. Kite ID: {order_id_kite}")
    except Exception as e:
        msg = f"Order placement failed: {str(e)}"
        order.add_log(msg)
        order.flag = "FAILED"
        logger.error(f"Order {order_id} failed: {msg}")
    
    order.state = "COMPLETE"
    order.add_log("Process finished.")

# --- Routes ---

@app.get("/", response_class=RedirectResponse)
async def root(request: Request, request_token: Optional[str] = None):
    logger.info(f"Accessing root route. Token present: {bool(request_token)}")
    
    # Check if this is actually a callback redirection from Zerodha
    if request_token:
        logger.info("Detected request_token in root route, redirecting to /callback")
        return RedirectResponse(url=f"/callback?request_token={request_token}")

    api_key = request.session.get("api_key")
    api_secret = request.session.get("api_secret")
    access_token = request.session.get("access_token")
    token_date = request.session.get("token_date")

    if access_token and token_date != datetime.date.today().isoformat():
        logger.info("Access token is stale (different date). Invalidating.")
        access_token = None
        request.session.pop("access_token", None)
        request.session.pop("token_date", None)

    if not (api_key and api_secret):
        logger.info("Session config missing, redirecting to /setup")
        return "/setup"
        
    if not access_token:
        logger.info("Not authenticated, redirecting to Zerodha login")
        kite = KiteConnect(api_key=api_key)
        return kite.login_url()
        
    return "/order/new"

@app.get("/setup", response_class=HTMLResponse)
async def setup_form(request: Request):
    logger.info("Accessing setup form")
    return templates.TemplateResponse("setup.html", {
        "request": request,
        "api_key": request.session.get("api_key", ""),
        "api_secret": request.session.get("api_secret", "")
    })

@app.post("/setup")
async def save_setup(
    request: Request,
    api_key: str = Form(...),
    api_secret: str = Form(...)
):
    logger.info("Saving new configuration to session")
    api_key = api_key.strip()
    api_secret = api_secret.strip()
    
    request.session["api_key"] = api_key
    request.session["api_secret"] = api_secret
    
    kite = KiteConnect(api_key=api_key)
    login_url = kite.login_url()
    logger.info(f"Redirecting to Zerodha login: {login_url}")
    return RedirectResponse(url=login_url, status_code=303)

@app.get("/callback", response_class=HTMLResponse)
async def callback(request: Request, request_token: str):
    logger.info("Received callback from Zerodha")
    
    api_key = request.session.get("api_key")
    api_secret = request.session.get("api_secret")

    if not (api_key and api_secret):
        logger.warning("Callback received but session config is missing")
        return RedirectResponse(url="/setup")
    
    api_key = api_key.strip()
    api_secret = api_secret.strip()

    try:
        kite = KiteConnect(api_key=api_key)
        data = kite.generate_session(request_token, api_secret=api_secret)
        request.session["access_token"] = data["access_token"]
        request.session["token_date"] = datetime.date.today().isoformat()
        logger.info("Authentication successful, access token saved to session")
        return RedirectResponse(url="/order/new", status_code=303)
    except Exception as e:
        logger.error(f"Authentication failed during callback: {e}")
        return f"Authentication failed: {str(e)}. <a href='/setup'>Retry Setup</a>"

@app.get("/order/new", response_class=HTMLResponse)
async def new_order_form(request: Request):
    access_token = request.session.get("access_token")
    token_date = request.session.get("token_date")
    
    if not access_token or token_date != datetime.date.today().isoformat():
        logger.info("Order form requested but not authenticated or token stale, redirecting to root")
        return RedirectResponse(url="/") 
    
    return templates.TemplateResponse("order_new.html", {
        "request": request,
        "api_key": request.session.get("api_key")
    })

@app.post("/orders/")
async def create_order(
    request: Request,
    background_tasks: BackgroundTasks,
    symbol: str = Form(...),
    quantity: int = Form(...),
    price: Optional[float] = Form(None),
    target_time: Optional[str] = Form(None)
):
    logger.info(f"Received new order request: {quantity} {symbol} (Price: {price}, Target Time: {target_time})")
    
    api_key = request.session.get("api_key")
    access_token = request.session.get("access_token")
    token_date = request.session.get("token_date")

    if not (api_key and access_token) or token_date != datetime.date.today().isoformat():
         logger.warning("Order creation attempted without valid session or stale token")
         return RedirectResponse(url="/", status_code=303)

    parsed_target_time = None
    if target_time:
        try:
            # target_time is expected in HH:MM format from HTML5 time input
            hour, minute = map(int, target_time.split(":"))
            parsed_target_time = datetime.time(hour, minute)
            
            # Validation: check if it's in the future
            now = datetime.datetime.now()
            target_dt = datetime.datetime.combine(now.date(), parsed_target_time)
            if now > target_dt:
                 # We could return an error, but the existing logic handles "placing immediately" if passed.
                 # The user specifically asked for a "check to ensure it's more than current time".
                 # I will return a 400 if it's in the past to satisfy the explicit requirement.
                 raise HTTPException(status_code=400, detail="Target time must be in the future.")
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid time format. Use HH:MM.")

    # Pass credentials to the Order object so background task can use them independently
    order = Order(symbol, quantity, api_key, access_token, parsed_target_time, price)
    orders[order.id] = order
    
    background_tasks.add_task(run_order_process, order.id)
    
    logger.info(f"Order created with ID {order.id}, redirecting to tracker")
    return RedirectResponse(url=f"/track/{order.id}", status_code=303)

@app.get("/track/{order_id}", response_class=HTMLResponse)
async def track_order(request: Request, order_id: str):
    if order_id not in orders:
        logger.warning(f"Track request for unknown order ID: {order_id}")
        raise HTTPException(status_code=404, detail="Order not found")
    
    return templates.TemplateResponse("track.html", {
        "request": request, 
        "order_id": order_id,
        "needs_auth": False 
    })

@app.get("/orders/{order_id}")
async def get_order_status(order_id: str):
    if order_id not in orders:
        raise HTTPException(status_code=404, detail="Order not found")
    
    order = orders[order_id]
    return {
        "symbol": order.symbol,
        "quantity": order.quantity,
        "price": order.price,
        "state": order.state,
        "flag": order.flag,
        "log_messages": order.logs
    }

if __name__ == "__main__":
    import uvicorn
    logger.info("Starting uvicorn server...")
    uvicorn.run(app, host="0.0.0.0", port=8000)