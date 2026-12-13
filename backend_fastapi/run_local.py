"""Launch the local NyayaAI API with the Windows-compatible event loop."""

import asyncio
import sys

import uvicorn


if __name__ == "__main__":
    if sys.platform == "win32":
        # The Windows proactor can stop accepting sockets after WinError 10014.
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000)
