import sys, json, re
from datetime import datetime
sys.path.insert(0, '/workspace')
import rq_mcp as r

HTML_IN = '/workspace/.rq-mcp/live.html'
OUT = '/workspace/rq-dashboard/index.html'

h = open(HTML_IN, encoding='utf-8').read()
i = h.index('const DATA = ') + len('const DATA = ')
j = h.index(';\n', i)
d = json.loads(h[i:j])
y = d['data']['2026']

cur = r.api('User/Analytics/module_current_runlevel', student_user_id=0, group_id=0)
pred = r.api('User/Analytics/module_prediction', student_user_id=0, group_id=0)
cond = r.api('User/Analytics/module_condition', date='2026-11-30 15:00:00', student_user_id=0, group_id=0)
trend = r.api('User/Analytics/module_training_trend', student_user_id=0, group_id=0,
              range1='2026-01-01 ~ 2026-11-30')
nov = r.api('User/Mydata/record_data_period_total', date='2026-11-30', ttype=2, sport_id=1,
            ver=1, student_user_id=0, group_id=0)
wk = r.api('User/Mydata/record_data_period_total', date='2026-11-23', ttype=3, sport_id=1,
           ver=1, student_user_id=0, group_id=0)
yr = r.api('User/Mydata/record_data_period_total', date='2026-11-30', ttype=1, sport_id=1,
           ver=1, student_user_id=0, group_id=0)
iz_m = r.api('User/Analytics/module_intensity_point', student_user_id=0, group_id=0,
             range1='2026-11-01 ~ 2026-11-30')
iz_w = r.api('User/Analytics/module_intensity_point', student_user_id=0, group_id=0,
             range1='2026-11-23 ~ 2026-11-29')

rl_val = round(float(cur.get('runlevel') or 0), 1)

preds = {}
for it in (pred.get('items') or []):
    score, pace = it.get('score'), it.get('pace')
    name = it.get('name') or ''
    if not score:
        continue
    hh, mm, ss = [int(x) for x in score.split(':')]
    key = {'5公里': '5k', '10公里': '10k', '半程马拉松': 'hm', '全程马拉松': 'fm'}.get(name)
    if key:
        preds[key] = {'t': score, 'p': pace, 's': hh * 3600 + mm * 60 + ss}

def iz6(data):
    vals = [0] * 6
    for it in (data.get('items') or []):
        m = re.search(r'(\d+)区', it.get('name') or '')
        if m and int(m.group(1)) < 6:
            vals[int(m.group(1))] = int(it.get('point_ratio') or 0)
    return vals

def st_at(date):
    row = [t for t in trend if t.get('date') == date]
    t = (row or trend)[-1]
    return {'fit': round(float(t.get('fitness') or 0), 2),
            'fat': round(float(t.get('fatigue') or 0), 2),
            'con': round(float(t.get('condition') or 0), 2),
            'date': t.get('date')}

nov_row = y['monthly'][10]
nov_row.update({
    'rl': rl_val,
    'km': round(float(nov.get('total_distance') or 0), 1),
    'count': int(nov.get('total_count') or 0),
    'load': round(float(nov.get('total_point') or 0), 1),
    'sec': round(float(nov.get('total_time') or 0) * 3600),
    'cad': float(nov.get('avg_cadence') or 0),
    'str': round(float(nov.get('avg_stride_len') or 0), 2),
    'hr': float(nov.get('avg_hr') or 0),
    'iz': iz6(iz_m),
    'st': st_at('2026-11-30'),
})
nov_row.update(preds)

wrow = y['weekly'][-1]
wrow.update({
    'range': '11/23~11/29',
    'rl': rl_val,
    'km': round(float(wk.get('total_distance') or 0), 1),
    'count': int(wk.get('total_count') or 0),
    'load': round(float(wk.get('total_point') or 0), 1),
    'sec': round(float(wk.get('total_time') or 0) * 3600),
    'cad': float(wk.get('avg_cadence') or 0),
    'str': round(float(wk.get('avg_stride_len') or 0), 2),
    'hr': float(wk.get('avg_hr') or 0),
    'iz': iz6(iz_w),
    'st': st_at('2026-11-29'),
})
wrow.update(preds)

y['status']['daily'] = [{'日期': t.get('date'),
                         '体能': round(float(t.get('fitness') or 0), 2),
                         '疲劳': round(float(t.get('fatigue') or 0), 2),
                         '状态': round(float(t.get('condition') or 0), 2),
                         '负荷': round(float(t.get('point') or 0), 1)}
                        for t in trend]

d['meta']['2026'] = {'rl': rl_val,
                     'km': round(float(yr.get('total_distance') or 0), 1),
                     'load': round(float(yr.get('total_point') or 0), 1),
                     'fm': preds.get('fm')}

d['current'] = {
    'today': {'体能': round(float(cond.get('fitness') or 0), 2),
              '疲劳': round(float(cond.get('fatigue') or 0), 2),
              '状态': round(float(cond.get('condition') or 0), 2),
              '评估': cond.get('condition_title'),
              '说明': cond.get('condition_description')},
    'week': {'负荷': round(float(cond.get('week_total_point') or 0), 1),
             '距离_km': round(float(cond.get('week_total_distance') or 0) / 1000, 2)},
    'recovery': {'完全休息_小时': round(float(cond.get('recovery_time_full') or 0) / 3600, 1),
                 '减量50%_小时': round(float(cond.get('recovery_time_50') or 0) / 3600, 1),
                 '减量20%_小时': round(float(cond.get('recovery_time_80') or 0) / 3600, 1)},
    'date': '2026-11-30',
}
d['generated'] = datetime.now().strftime('%Y-%m-%d %H:%M')

out = h[:i] + json.dumps(d, ensure_ascii=False, separators=(',', ':')) + h[j:]
open(OUT, 'w', encoding='utf-8').write(out)

print('nov', nov_row['km'], nov_row['count'], nov_row['load'], nov_row['cad'], nov_row['str'], nov_row['iz'])
print('week', wrow['range'], wrow['km'], wrow['count'], wrow['load'], wrow['cad'], wrow['iz'], wrow['st'])
print('meta', d['meta']['2026'])
print('today', d['current']['today'], d['current']['week'], d['current']['recovery'])
print('status', len(y['status']['daily']), y['status']['daily'][-1])
print('size', len(out))
