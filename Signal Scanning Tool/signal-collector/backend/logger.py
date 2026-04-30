import asyncio
from datetime import datetime

class LogBuffer:
    def __init__(self):
        self.logs = []
        self.clients = []
        
    def add(self, level: str, message: str):
        timestamp = datetime.now().strftime("%H:%M:%S")
        log_entry = f"{timestamp} [{level.upper()}] {message}"
        self.logs.append(log_entry)
        if len(self.logs) > 200:
            self.logs.pop(0)
        self.notify_clients(log_entry)
        print(log_entry)

    def notify_clients(self, entry: str):
        for queue in self.clients:
            queue.put_nowait(entry)

    async def get_stream(self):
        queue = asyncio.Queue()
        self.clients.append(queue)
        try:
            for log in self.logs[-200:]:
                yield f"data: {log}\n\n"
            while True:
                entry = await queue.get()
                yield f"data: {entry}\n\n"
        except asyncio.CancelledError:
            pass
        finally:
            self.clients.remove(queue)

app_logger = LogBuffer()
