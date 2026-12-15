"""Run a FastAPI app on an explicit SelectorEventLoop.

Windows + Python 3.14: uvicorn's default proactor loop dies on the first
socket accept (WinError 10014). Forcing a selector loop with uvicorn
loop='none' (so uvicorn cannot reinstall the proactor policy) avoids it.
Usage: python run_server.py <port>   (run from the service directory)
"""

import asyncio
import os
import sys

sys.path.insert(0, os.getcwd())

port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
loop = asyncio.SelectorEventLoop()
asyncio.set_event_loop(loop)

from uvicorn import Config, Server  # noqa: E402

config = Config("app.main:app", host="127.0.0.1", port=port, loop="none")
loop.run_until_complete(Server(config).serve())
