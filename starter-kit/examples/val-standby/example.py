"""A synthetic local outage sequence for the v5.2 reference connector."""
from reference_offair import CATEGORIES, FALSE, ROT, REC, TRUE, load, new_ledger, step


def frame(seq, now, **extras):
    return {
        **dict.fromkeys(TRUE, True), **dict.fromkeys(FALSE, False),
        'seq': seq, 'now_ms': now, 'snapshot_ms': now,
        'priority_snapshot_ms': now, 'episode_id': 'sample-outage',
        'feed_state': 'confirmed_loss', 'scene': 'technical_difficulties',
        'technical_difficulties_visible': True, 'fallback_reason': 'ha_feed_loss',
        **extras,
    }


if __name__ == '__main__':
    _, rows = load()
    ledger = new_ledger()
    config = {'master': True, ROT: True, REC: True, 'approved_categories': list(CATEGORIES)}
    cases = (
        ('Visible outage', frame(1, 1000)),
        ('Same caption during dwell', frame(2, 2000)),
        ('Official warning preempts', frame(3, 3000, official_warning=True)),
        ('Stable recovery', frame(4, 34000, scene='normal',
             technical_difficulties_visible=False, feed_state='stable_recovered',
             stable_recovery_verified=True, same_episode_recovery=True,
             stable_recovery_ms=31000, recovery_event_id='sample-recovery',
             recovery_transition_seq=4, normal_scene_restored=True,
             recovery_transition=True)),
    )
    for name, facts in cases:
        line = step(facts, rows, ledger, config, synthetic=True)
        print(name + ': ' + (line['text'] if line else '(silent)'))
