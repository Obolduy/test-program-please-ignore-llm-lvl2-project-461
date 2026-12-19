import httpx

from voice import config


class Clinic:
    def __init__(self) -> None:
        self.http = httpx.AsyncClient(base_url=config.STAND_URL, timeout=30)

    async def request(self, method: str, path: str, **kwargs) -> dict | list:
        response = await self.http.request(method, path, **kwargs)
        response.raise_for_status()
        return response.json()

    async def info(self) -> dict:
        return await self.request("GET", "/clinic")

    async def doctors(self) -> list[dict]:
        return await self.request("GET", "/doctors")

    async def free_slots(self, doctor_id: str, day: str) -> list[str]:
        params = {"doctor_id": doctor_id, "date": day}
        return (await self.request("GET", "/slots", params=params))["free"]

    async def appointments(self, patient: str) -> list[dict]:
        return await self.request("GET", "/appointments", params={"patient": patient})

    async def book(self, patient: str, doctor_id: str, start: str, key: str) -> dict:
        body = {
            "patient": patient,
            "doctor_id": doctor_id,
            "start": start,
            "idempotency_key": key,
        }
        return await self.request("POST", "/appointments", json=body)

    async def reschedule(self, appointment_id: str, start: str) -> dict:
        return await self.request("PATCH", f"/appointments/{appointment_id}", json={"start": start})

    async def cancel(self, appointment_id: str) -> None:
        response = await self.http.delete(f"/appointments/{appointment_id}")
        if response.status_code != httpx.codes.NOT_FOUND:
            response.raise_for_status()
