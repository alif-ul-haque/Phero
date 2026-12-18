"""How fast is Phero? Photo to decision, and the pages of the brand (E5, QA-02, NFR-PERF-01..03).

    backend/.venv/Scripts/python infra/load/latency.py           # against http://localhost:8000
    ... infra/load/latency.py --url https://api.example.com --where "VPS, 2 vCPU"

It needs fresh sample data (`demo_local.sh reset`). It sends 20 drop-offs one after the other and
then 5 at the same moment. Every photo is one of our demo piles with a small shift, so the models
have real work. Most of them are copies of an earlier pile: the agent then blocks them, after the
same model steps. Never run it against a server with real data: it writes drop-offs.
"""

import argparse
import asyncio
import io
import json
import platform
import statistics
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

import httpx
from PIL import Image, ImageEnhance

REPO = Path(__file__).parents[2]
PHOTOS = REPO / "mockup/public/demo"
DONE = {"paid", "held", "blocked", "rejected", "payout_failed", "retake_requested"}
SHOP_PHONE = "01711000014"
BRAND = {"email": "brand@shonali.example", "password": "shonali2026"}
ADMIN = {"email": "admin@phero.example", "password": "phero-admin"}
PAGES = ["/brand/progress", "/brand/trend", "/brand/shops", "/brand/skus"]
SEQUENTIAL, TOGETHER, PAGE_LOADS = 20, 5, 50


def photo(number: int) -> bytes:
    """A new file every time: another pile, or the same one a little darker."""
    with Image.open(PHOTOS / f"mat-{number % 8 + 1}.jpg") as picture:
        changed = ImageEnhance.Brightness(picture).enhance(1 - number * 0.004)
    out = io.BytesIO()
    changed.save(out, "JPEG", quality=92)
    return out.getvalue()


def spread(seconds: list[float]) -> dict[str, float]:
    ordered = sorted(seconds)
    return {
        "n": len(ordered),
        "median_s": round(statistics.median(ordered), 3),
        # The value that 95% of the runs do not pass (nearest rank)
        "p95_s": round(ordered[max(0, -(-95 * len(ordered) // 100) - 1)], 3),
        "max_s": round(ordered[-1], 3),
    }


async def login_shop(api: httpx.AsyncClient) -> dict[str, str]:
    sent = (await api.post("/auth/otp/request", json={"phone": SHOP_PHONE})).raise_for_status()
    code = sent.json()["simulated_code"]
    if code is None:
        raise SystemExit("This server sends real SMS, so the script cannot log in.")
    token = await api.post("/auth/otp/verify", json={"phone": SHOP_PHONE, "code": code})
    return {"Authorization": f"Bearer {token.raise_for_status().json()['access_token']}"}


async def login_staff(api: httpx.AsyncClient, who: dict[str, str]) -> dict[str, str]:
    token = (await api.post("/auth/login", json=who)).raise_for_status().json()
    return {"Authorization": f"Bearer {token['access_token']}"}


async def drop_off(
    api: httpx.AsyncClient, headers: dict[str, str], number: int, collector: str, shop: dict
) -> dict[str, object]:
    files = {
        "mat_photo": ("mat.jpg", photo(number), "image/jpeg"),
        "scale_photo": ("scale.jpg", (PHOTOS / "scale-1.jpg").read_bytes(), "image/jpeg"),
    }
    form = {
        "collector_phone": collector,
        "typed_kg": "2.80",
        "reward": "bkash",
        "idempotency_key": str(uuid.uuid4()),
        "gps_lat": str(shop["lat"]),
        "gps_lng": str(shop["lng"]),
        "captured_at": datetime.now(UTC).isoformat(),
    }
    start = time.perf_counter()
    answer = await api.post("/dropoffs", headers=headers, files=files, data=form)
    dropoff_id = answer.raise_for_status().json()["id"]
    accepted = time.perf_counter() - start
    while True:
        status = (await api.get(f"/dropoffs/{dropoff_id}", headers=headers)).json()["status"]
        if status in DONE:
            break
        if time.perf_counter() - start > 120:
            status = "timeout"
            break
        await asyncio.sleep(0.1)
    return {"accepted_s": accepted, "total_s": time.perf_counter() - start, "status": status}


def group(runs: list[dict[str, object]]) -> dict[str, object]:
    statuses = [str(r["status"]) for r in runs]
    return {
        "upload_to_result": spread([float(r["total_s"]) for r in runs]),
        "upload_accepted": spread([float(r["accepted_s"]) for r in runs]),
        "results": {s: statuses.count(s) for s in sorted(set(statuses))},
    }


async def measure(url: str) -> dict[str, object]:
    async with httpx.AsyncClient(base_url=url.rstrip("/") + "/api/v1", timeout=60) as api:
        shop_login = await login_shop(api)
        shop = (await api.get("/shops/me", headers=shop_login)).raise_for_status().json()
        listed = await api.get("/collectors", headers=shop_login)
        people = [c["phone"] for c in listed.raise_for_status().json()["items"]]
        print(f"{len(people)} collectors, sending {SEQUENTIAL} drop-offs one by one")

        async def send(number: int) -> dict[str, object]:
            return await drop_off(api, shop_login, number, people[number % len(people)], shop)

        await send(0)  # Not counted: the first one after a start is slower.
        one_by_one = [await send(n) for n in range(1, SEQUENTIAL + 1)]
        print(f"Sending {TOGETHER} at the same moment")
        first = SEQUENTIAL + 1
        together = await asyncio.gather(*(send(n) for n in range(first, first + TOGETHER)))

        admin = await login_staff(api, ADMIN)
        steps = (await api.get("/meta/latency?days=1", headers=admin)).raise_for_status().json()
        brand = await login_staff(api, BRAND)
        pages: dict[str, object] = {}
        for page in PAGES:
            times = []
            for _ in range(PAGE_LOADS):
                start = time.perf_counter()
                (await api.get(page, headers=brand)).raise_for_status()
                times.append(time.perf_counter() - start)
            pages[page] = spread(times)
    return {
        "sequential": group(one_by_one),
        "concurrent": group(together),
        "agent_steps_all_runs": steps["nodes"],
        "brand_api": pages,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--where", default=f"{platform.processor()}, {platform.system()}")
    args = parser.parse_args()
    result = {
        "measured_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "where": args.where,
        **asyncio.run(measure(args.url)),
    }
    out = REPO / "ml/reports/E5" / f"{datetime.now(UTC):%Y-%m-%d}" / "metrics.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    print(f"Saved in {out.relative_to(REPO)}")


if __name__ == "__main__":
    main()
