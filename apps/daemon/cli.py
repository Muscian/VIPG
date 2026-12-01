import argparse
import asyncio
import json
from typing import Any

from aiohttp import ClientSession, ClientTimeout, UnixConnector

from .paths import socket_path


class Client:
    async def request(
        self, method: str, path: str, data: dict | None = None
    ) -> dict[str, Any]:
        async with ClientSession(
            connector=UnixConnector(path=str(socket_path())),
            timeout=ClientTimeout(total=90),
        ) as client:
            async with client.request(
                method, "http://localhost" + path, json=data
            ) as response:
                result = await response.json()
                if response.status >= 400:
                    raise RuntimeError(result.get("error", response.reason))
                return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Local controls for VisionDeck")
    parser.add_argument(
        "action",
        choices=[
            "state",
            "health",
            "context",
            "read",
            "cancel",
            "speak",
            "patch",
            "preset",
            "save-profile",
            "load-profile",
            "include-profile",
            "exclude-profile",
        ],
    )
    parser.add_argument("value", nargs="?")
    parser.add_argument("--key", help="Profile that must still be active")
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()

    async def run() -> dict:
        client = Client()
        if args.action in {"health", "state"}:
            return await client.request("GET", "/v1/" + args.action)
        if args.action in {
            "context", "speak", "patch", "preset", "load-profile", "include-profile", "exclude-profile",
        } and not args.value:
            parser.error("This action requires a value")
        if args.action == "context":
            return await client.request("PUT", "/v1/context", {"key": args.value})
        if args.action in {"patch", "preset", "save-profile", "load-profile", "include-profile", "exclude-profile"}:
            key = args.key or (await client.request("GET", "/v1/state"))["key"]
            if args.action == "patch":
                return await client.request(
                    "PATCH",
                    "/v1/profile",
                    {"key": key, "patch": json.loads(args.value)},
                )
            if args.action in {"preset", "save-profile", "load-profile"}:
                field = "id" if args.action == "load-profile" else "name"
                return await client.request("POST", "/v1/" + args.action, {"key": key, field: args.value})
            return await client.request("POST", "/v1/carousel", {
                "key": key, "id": args.value, "included": args.action == "include-profile",
            })
        body = (
            {"text": args.value}
            if args.action == "speak"
            else {"full": args.full}
            if args.action == "read"
            else {}
        )
        return await client.request("POST", "/v1/" + args.action, body)

    try:
        print(json.dumps(asyncio.run(run()), indent=2, ensure_ascii=False))
    except (OSError, RuntimeError, ValueError) as exc:
        parser.exit(1, f"VisionDeck: {exc}\n")
