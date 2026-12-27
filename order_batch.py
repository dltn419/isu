"""Coalesce authenticated orders across serverless workers, with no new source of truth.

The short-lived mailbox is only an optimization. Its entries are signed for
one exact room version, deployment, and account. Cache failure, eviction,
late delivery or a missed peer just means a separate conditional write.
Nobody can acknowledge a trade based on the cache. Only the winner of the
Blob compare-and-swap or a reader of its durable receipt can do that.
"""
import asyncio
import hashlib
import hmac
import json
import os
import time

import server

CACHE = None
if os.environ.get('VERCEL') == '1':
    from vercel.cache import AsyncRuntimeCache
    CACHE = AsyncRuntimeCache(namespace='haru-batch-v1')

# Cap fan-out. A larger room still works, using the normal CAS path.
LIMIT = 40
TTL = 5


def _signature(key, payload):
    secret = os.environ.get('BLOB_READ_WRITE_TOKEN', '').encode()
    if not secret:
        raise ValueError('missing signing material')
    data = json.dumps([key, payload], sort_keys=True, separators=(',', ':')).encode()
    return hmac.new(secret, b'haru-order-v1\x00' + data, hashlib.sha256).hexdigest()


def _prefix(code, etag):
    deployment = os.environ.get('VERCEL_DEPLOYMENT_ID', 'local')
    return server.digest(f'{deployment}:{code}:{etag}') + '-'


def _roster():
    with server.conn() as c:
        room = c.execute('SELECT id,generation,day FROM rooms').fetchone()
        ids = [p[0] for p in c.execute('SELECT id FROM players LIMIT ?', (LIMIT + 1,))]
    return dict(room), ids


async def _post(key, order):
    packet = {'at':time.time(), 'order':order}
    await CACHE.set(key, [packet, _signature(key, packet)], {'ttl':TTL, 'name':'trade-batch'})


async def _get(prefix, pid):
    key = prefix + str(pid)
    packet = await CACHE.get(key)
    if not packet:
        return None
    data, tag = packet
    if not hmac.compare_digest(_signature(key, data), tag) or abs(time.time() - data['at']) > TTL:
        return None
    return pid, data['order']


def _apply(room, peers):
    added = 0
    for peer in peers:
        if not peer or isinstance(peer, BaseException):
            continue
        pid, fields = peer
        # Only successful, authenticated /orders handlers can publish. Re-run
        # all quote, holdings, balance, evidence, clock and generation checks.
        try:
            order = server.OrderIn(**fields, include_updates=False)
            account = {'role':'player', 'room_id':room['id'], 'player_id':pid}
            server.execute_order(order, account, room['generation'], room['day'])
            added += 1
        except (server.HTTPException, ValueError):
            continue
    return added


async def gather(code, etag, orders, attempt):
    if not CACHE or not etag or not orders:
        return 0, False
    own = dict(orders)
    room, ids = _roster()
    if not (len(own) < len(ids) <= LIMIT):
        return 0, False
    prefix = _prefix(code, etag)
    try:
        # No cross-account dependencies for instant fills. Never import
        # another request from our own player, even across two browser tabs.
        await asyncio.wait_for(asyncio.gather(*(
            _post(prefix + str(pid), order) for pid, order in own.items())), .22)
        await asyncio.sleep(.090 if not attempt else .040)
        peers = await asyncio.wait_for(asyncio.gather(*(
            _get(prefix, pid) for pid in ids if pid not in own
        ), return_exceptions=True), .24)
    except Exception:
        # A slow/unavailable cache must not prevent settlement.
        return 0, False
    found = [p for p in peers if p and not isinstance(p, BaseException)]
    if not found:
        return 0, False
    # Prefer a single writer for each set. This is not a lock. A lost hint
    # just lets another worker try the same guarded write.
    if not attempt and min(p[0] for p in found) < min(own):
        if await await_commit(prefix):
            return 0, True
    return await asyncio.to_thread(_apply, room, found), False


async def await_commit(prefix):
    """A hint to re-read the authoritative snapshot, never proof of settlement."""
    deadline = time.monotonic() + 1.92
    await asyncio.sleep(.85)
    try:
        while time.monotonic() < deadline:
            if await asyncio.wait_for(CACHE.get(prefix+'saved'), .15):
                return True
            await asyncio.sleep(.065)
    except Exception:
        pass
    return False


async def committed(code, etag):
    if not CACHE:
        return
    try:
        await asyncio.wait_for(CACHE.set(_prefix(code, etag)+'saved', True, {'ttl':TTL, 'name':'batch-saved'}), .14)
    except Exception:
        pass
