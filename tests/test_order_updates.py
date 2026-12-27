from concurrent.futures import ThreadPoolExecutor
from test_classroom_flow import classroom


def test_one_receipt_for_concurrent_retries_and_exact_state(classroom):
    c, teacher, learner = classroom
    order = dict(asset='HBEL', side='buy', qty=2, reason='매출 확인', expected_day=1,
                 expected_price=10000, client_order_id='client-000000001', include_updates=True)
    assert c.post('/api/day/complete', headers=learner).is_success

    def submit(_):
        response = c.post('/api/orders', headers=learner, json=order)
        assert response.is_success
        return response.json()

    with ThreadPoolExecutor(6) as workers:
        receipts = list(workers.map(submit, range(6)))
    assert len({receipt['order_id'] for receipt in receipts}) == 1
    assert len({receipt['note_id'] for receipt in receipts}) == 1
    assert all(receipt['selection_resumed'] for receipt in receipts)
    state = c.get('/api/state', headers=learner).json()
    assert state['player']['cash'] == 79997
    assert state['player']['fees_paid'] == 3
    assert not state['player']['day_ready']
    assert len(state['notes']) == len(state['orders']) == 1
    for k, v in receipts[0]['updates'].items():
        assert state[k] == v, k
    assert c.post('/api/orders', headers=learner, json={**order, 'qty':1}).status_code == 409
    assert len(c.get('/api/state', headers=teacher).json()['all_orders']) == 1
    assert c.post('/api/orders', headers=learner, json={**order, 'client_order_id':'second-request'}).is_success
    assert len(c.get('/api/state', headers=teacher).json()['all_orders']) == 2
    assert c.post('/api/admin/advance', headers=teacher, json=dict(expected_day=1, expected_phase='trading')).is_success
    assert c.post('/api/orders', headers=learner, json=order).status_code == 409
