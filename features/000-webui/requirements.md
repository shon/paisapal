This is a fairly big and involved feature.
Build a web interface to the order placement.

Guiding principles
- Readable Code
- Minimal Javascript
- Mobile first

Choose a sleek minimal CSS framework

# Tech Stack
- FastAPI

# Interface
There is no home page at / yet

## 9:15 Order form
URL: /order/new
Fields
- Zerodha API Key
- Zerodha API Secret
- Scrip Symbol
- Quantity
T
# Order placement Tracker
URL: /track/<id>
After submitting 9:15 Order form, the API reponds with a unique order key to track order placement (not the order execution).
Submission redirect to the order placement tracker page. This page polls the order status api and appends to the log shown till the order placement completes.

Page shows the very minimal terminal inspired log rendering. Every poll gets the latest log messages from the order log and appends it to the current logs. Polling ends when the API returns STATE COMPLETE.

# API
- /orders/ POST: create new order -> id
- /orders/<id>: -> STATE [PENDING|COMPLETE], FLAG [None|FAILED|SUCCESSFUL], [log_messages]

# Documentation
Update AGENTS.md for the changes worth documenting.
Update README.md for any setup instruction
