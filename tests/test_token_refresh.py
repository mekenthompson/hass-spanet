"""Offline tests for SpaNET access-token refresh timing."""
from __future__ import annotations

import asyncio
import importlib.util
from pathlib import Path
import time
import unittest

import jwt

COMPONENT = Path(__file__).resolve().parents[1] / "custom_components" / "spanet"
spec = importlib.util.spec_from_file_location("spanet_token_test", COMPONENT / "spanet.py")
assert spec is not None and spec.loader is not None
api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api)


def make_token(expires_in: int, label: str = "a") -> dict:
    access = jwt.encode({"exp": int(time.time()) + expires_in, "l": label}, "k", algorithm="HS256")
    return {"access_token": access, "refresh_token": f"refresh-{label}"}


class FakeClient:
    def __init__(self, response=None, delay=0.0):
        self.calls = 0
        self.response = response
        self.delay = delay

    async def post(self, path, payload):
        self.calls += 1
        if self.delay:
            await asyncio.sleep(self.delay)
        return self.response if self.response is not None else make_token(3600, f"r{self.calls}")


class TokenRefreshTests(unittest.IsolatedAsyncioTestCase):
    async def test_fresh_token_is_reused(self):
        client = FakeClient()
        source = api.TokenSource(client, make_token(3600), "device")
        await source.token()
        self.assertEqual(client.calls, 0)

    async def test_token_inside_margin_is_refreshed_before_expiry(self):
        # 30 s left: the old code kept using it until 60 s *after* expiry.
        client = FakeClient()
        source = api.TokenSource(client, make_token(30), "device")
        await source.token()
        self.assertEqual(client.calls, 1)

    async def test_expired_token_is_refreshed(self):
        client = FakeClient()
        source = api.TokenSource(client, make_token(-30), "device")
        await source.token()
        self.assertEqual(client.calls, 1)

    async def test_concurrent_callers_refresh_once(self):
        client = FakeClient(delay=0.05)
        source = api.TokenSource(client, make_token(-30), "device")
        tokens = await asyncio.gather(*(source.token() for _ in range(5)))
        self.assertEqual(client.calls, 1)
        self.assertEqual(len(set(tokens)), 1)

    async def test_refresh_without_access_token_is_auth_failure(self):
        client = FakeClient(response={"error": "invalid_grant"})
        source = api.TokenSource(client, make_token(-30), "device")
        with self.assertRaises(api.SpaNetAuthFailed):
            await source.token()


if __name__ == "__main__":
    unittest.main()
