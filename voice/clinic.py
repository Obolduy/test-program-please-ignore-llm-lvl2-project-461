import httpx

from voice import config


class Clinic:
    def __init__(self) -> None:
        self.http = httpx.AsyncClient(base_url=config.STAND_URL, timeout=30)

    async def info(self) -> dict:
        response = await self.http.get("/clinic")
        response.raise_for_status()
        return response.json()
