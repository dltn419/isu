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
    etag = etag.removeprefix('W/').strip('"')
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


def apply(peers):
    room, _ = _roster()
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
        return [], False
    own = dict(orders)
    _, ids = _roster()
    if not (len(own) < len(ids) <= LIMIT):
        return [], False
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
        return [], False
    found = [p for p in peers if p and not isinstance(p, BaseException)]
    if not found:
        return [], False
    # The smallest participating account should write first. Every other
    # worker can still take over if it disappears. A hint cannot prove a fill.
    if not attempt and min(p[0] for p in found) < min(own):
        return found, True
    return found, False
