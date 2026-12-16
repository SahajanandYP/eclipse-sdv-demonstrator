"""Serves the web build of the owner app and passes /api and /ws on to the hub.

The hub sends no cross-origin headers, so a browser page has to reach it through the same address
that served the page. Listens on this computer only: the page is plain http.

    flutter build web --release --no-web-resources-cdn
    python tool/web_serve.py                          # http://localhost:8200
    python tool/web_serve.py --hub http://127.0.0.1:8099   # against the mock hub
"""
import argparse
import asyncio
from pathlib import Path

import aiohttp
from aiohttp import web

SITE = Path(__file__).resolve().parent.parent / "build" / "web"
PASS_ON = ("Authorization", "Content-Type")


async def api(request):
    headers = {k: request.headers[k] for k in PASS_ON if k in request.headers}
    try:
        async with request.app["client"].request(
            request.method, request.app["hub"] + request.path_qs, headers=headers,
            data=await request.read(), timeout=aiohttp.ClientTimeout(total=160), allow_redirects=False,
        ) as r:
            return web.Response(status=r.status, body=await r.read(), content_type=r.content_type)
    except (aiohttp.ClientError, asyncio.TimeoutError):
        return web.json_response({"detail": "The vehicle service could not be reached."}, status=502)


async def live(request):
    url = request.app["hub"].replace("http", "ws", 1) + request.path_qs
    try:
        upstream = await request.app["client"].ws_connect(url, max_msg_size=0)
    except aiohttp.WSServerHandshakeError as e:
        return web.Response(status=e.status)  # a refused session stays refused
    except (aiohttp.ClientError, asyncio.TimeoutError):
        return web.Response(status=502)
    browser = web.WebSocketResponse()
    await browser.prepare(request)

    async def copy(source, target):
        async for m in source:
            if m.type == aiohttp.WSMsgType.TEXT:
                await target.send_str(m.data)

    tasks = [asyncio.create_task(copy(upstream, browser)), asyncio.create_task(copy(browser, upstream))]
    await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    for t in tasks:
        t.cancel()
    # keep the hub's close code (4401 = session ended)
    await browser.close(code=upstream.close_code or 1000)
    await upstream.close()
    return browser


async def page(request):
    target = (SITE / request.match_info["path"]).resolve()
    if not target.is_relative_to(SITE) or not target.is_file():
        target = SITE / "index.html"
    return web.FileResponse(target, headers={"Cache-Control": "no-cache"})


async def client(app):
    app["client"] = aiohttp.ClientSession()
    yield
    await app["client"].close()


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--hub", default="https://hub.example.com")
    args.add_argument("--port", type=int, default=8200)
    a = args.parse_args()
    if not (SITE / "index.html").is_file():
        raise SystemExit("No web build yet: run  flutter build web --release --no-web-resources-cdn")
    app = web.Application()
    app["hub"] = a.hub.rstrip("/")
    app.cleanup_ctx.append(client)
    app.router.add_route("*", "/api/{path:.*}", api)
    app.router.add_get("/ws", live)
    app.router.add_get("/{path:.*}", page)
    print(f"My Vehicle: http://localhost:{a.port}  ->  {app['hub']}", flush=True)
    # no access log: the live link carries the session token in its address
    web.run_app(app, host="127.0.0.1", port=a.port, access_log=None, print=None)


if __name__ == "__main__":
    main()
