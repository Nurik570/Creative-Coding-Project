from mogg.director import STYLES, create_plan


def test_plan_has_valid_non_overlapping_shots():
    analysis = {'duration':12.0,'samples':[
        {'timestamp': round(i*.35,2),'score': i%7/7} for i in range(34)]}
    plan = create_plan(analysis, shot_lengths=[1.5, 1.75, 1.8, 1.6])
    assert len(plan['shots']) == 4
    assert all(0 <= s['start'] < s['end'] <= 12 for s in plan['shots'])
    assert all(a['end'] <= b['start'] for a,b in zip(plan['shots'], plan['shots'][1:]))


def test_all_styles():
    analysis = {'duration':6.2,'samples':[{'timestamp': 1.0,'score':0.7}]}
    for style in STYLES:
        assert create_plan(analysis,style)['style'] == style
