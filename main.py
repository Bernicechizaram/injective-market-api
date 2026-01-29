from fastapi import FastAPI, Query
import psycopg2
from psycopg2.extras import RealDictCursor

# Create FastAPI app
app = FastAPI(title="Injective Market API v1")

# Database connection function
def get_db_connection():
    conn = psycopg2.connect(
        host="db.fjnvlcpwekmldopdzvze.supabase.co",
        database="postgres",
        user="postgres",
        password="Bb31094774b$",
        port=5432
    )
    return conn

# ---------------------------
# Endpoint 1: Market Metrics
# ---------------------------
@app.get("/markets/{market_id}/metrics")
def get_market_metrics(
    market_id: str,
    window: str = Query("1h", description="Time window: 1h or 24h")
):
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)

    # Determine time range
    if window == "1h":
        interval = "1 hour"
    elif window == "24h":
        interval = "24 hours"
    else:
        interval = "1 hour"

    # Volume query
    cur.execute(f"""
        SELECT SUM(trade_size * trade_price) AS volume
        FROM trades
        WHERE market_id = %s AND timestamp > NOW() - INTERVAL '{interval}'
    """, (market_id,))
    volume_result = cur.fetchone()

    # Liquidity query (orderbook ±1% of mid price)
    cur.execute("""
        WITH mid AS (
            SELECT (MAX(bid_price) + MIN(ask_price))/2 AS mid_price
            FROM orderbook
            WHERE market_id = %s
        )
        SELECT
            SUM(CASE WHEN bid_price BETWEEN mid.mid_price * 0.99 AND mid.mid_price * 1.01
                     THEN bid_size * bid_price ELSE 0 END) AS bid_liquidity,
            SUM(CASE WHEN ask_price BETWEEN mid.mid_price * 0.99 AND mid.mid_price * 1.01
                     THEN ask_size * ask_price ELSE 0 END) AS ask_liquidity
        FROM orderbook o
        CROSS JOIN mid
        WHERE o.market_id = %s
    """, (market_id, market_id))
    liquidity_result = cur.fetchone()

    cur.close()
    conn.close()

    return {
        "market_id": market_id,
        "window": window,
        "volume": volume_result['volume'],
        "bid_liquidity": liquidity_result['bid_liquidity'],
        "ask_liquidity": liquidity_result['ask_liquidity']
    }

# ---------------------------
# Endpoint 2: Orderbook Depth
# ---------------------------
@app.get("/markets/{market_id}/orderbook-depth")
def get_orderbook_depth(
    market_id: str,
    range_percent: float = Query(1.0, description="Range around mid price in percent")
):
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)

    # Mid price
    cur.execute("""
        SELECT (MAX(bid_price) + MIN(ask_price))/2 AS mid_price
        FROM orderbook
        WHERE market_id = %s
    """, (market_id,))
    mid_price = cur.fetchone()['mid_price']

    # Liquidity inside range
    lower = mid_price * (1 - range_percent/100)
    upper = mid_price * (1 + range_percent/100)

    cur.execute("""
        SELECT
            SUM(CASE WHEN bid_price BETWEEN %s AND %s THEN bid_size * bid_price ELSE 0 END) AS bid_liquidity,
            SUM(CASE WHEN ask_price BETWEEN %s AND %s THEN ask_size * ask_price ELSE 0 END) AS ask_liquidity
        FROM orderbook
        WHERE market_id = %s
    """, (lower, upper, lower, upper, market_id))
    liquidity = cur.fetchone()

    cur.close()
    conn.close()

    return {
        "market_id": market_id,
        "range_percent": range_percent,
        "mid_price": mid_price,
        "bid_liquidity": liquidity['bid_liquidity'],
        "ask_liquidity": liquidity['ask_liquidity']
    }

# ---------------------------
# Optional summary endpoint
# ---------------------------
@app.get("/markets/summary")
def get_market_summary():
    return {"message": "Hello! This will return cross-market metrics."}

