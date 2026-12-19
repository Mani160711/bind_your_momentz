"""Vercel entry point. Local development still uses app.main directly."""
import hashlib
import hmac
import os
import time
from urllib.parse import parse_qs

from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from app.main import app

key = os.environ["STAFF_ACCESS_KEY"].encode()
if len(key) < 32:
    raise RuntimeError("Missing deployment access key")

def sign(expires: str) -> str:
    return hmac.new(key, expires.encode(), hashlib.sha256).hexdigest()

def valid(cookie: str) -> bool:
    expiry, _, signature = cookie.partition(".")
    return (expiry.isascii() and expiry.isdecimal() and len(expiry) <= 11
            and int(expiry) > time.time()
            and hmac.compare_digest(signature.encode(), sign(expiry).encode()))

@app.middleware("http")
async def staff_access(request: Request, call_next):
    path = request.url.path
    if path == "/api/v1/health" or valid(request.cookies.get("__Host-staff", "")) or hmac.compare_digest(
        request.headers.get("X-Staff-Key", "").encode(), key
    ):
        if path == "/":
            return RedirectResponse("/docs")
        return await call_next(request)
    if path in {"/", "/docs", "/redoc", "/openapi.json"}:
        if request.method == "POST":
            supplied = parse_qs((await request.body()).decode(errors="ignore")).get("key", [""])[0]
            if hmac.compare_digest(supplied.encode(), key):
                expiry = str(int(time.time()) + 28800)
                response = RedirectResponse(path, 303)
                response.set_cookie("__Host-staff", expiry + "." + sign(expiry), max_age=28800,
                                    secure=True, httponly=True, samesite="strict")
                return response
        return HTMLResponse("""<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1">
        <title>Bind Your Momentz | Staff access</title>
        <style>body{background:#171329;color:white;font:17px system-ui;margin:12vh auto;max-width:430px;padding:24px}
        input,button{box-sizing:border-box;width:100%;padding:14px;margin:12px 0;border:0;border-radius:8px;font:inherit}
        button{background:#ffc775;cursor:pointer}</style>
        <h1>Bind Your Momentz</h1><p>Private API documentation</p>
        <form method="post"><label>Staff access key<input type="password" name="key" required></label>
        <button>Open documentation</button></form>""", headers={"Cache-Control":"no-store","X-Frame-Options":"DENY"})
    return JSONResponse(dict(success=False, error_code="STAFF_ACCESS_REQUIRED",
                             message="Provide X-Staff-Key", details=[]), 401)
