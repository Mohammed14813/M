# keep_alive.py
from aiohttp import web
import asyncio
import logging

async def handle(request):
    # رسالة بسيطة تظهر عند زيارة رابط البوت للتأكد من أنه يعمل
    return web.Response(text="🇾🇪 Bot is Alive and Running 24/7!")

async def start_webhook_server():
    app = web.Application()
    app.router.add_get('/', handle)
    runner = web.AppRunner(app)
    await runner.setup()
    
    # المنصات السحابية تمنحك منفذ (Port) تلقائي عبر متغيرات البيئة، وإلا سيعمل على 8080
    import os
    port = int(os.environ.get("PORT", 8080))
    
    site = web.TCPSite(runner, '0.0.0.0', port)
    logging.info(f"🌐 خادم الحفاظ على الحياة يعمل على المنفذ: {port}")
    await site.start()
