import json

path = 'data/events_seed.json'
with open(path, encoding='utf-8') as f:
    data = json.load(f)

new_dates = {
    'FOMC-2026-01-28': ('FOMC-2026-12-09', '2026-12-09T19:00:00Z'),
    'CPI-2026-01-13': ('CPI-2026-12-10', '2026-12-10T13:30:00Z'),
    'NFP-2026-01-09': ('NFP-2027-01-08', '2027-01-08T13:30:00Z'),
}

for e in data:
    if e['event_id'] in new_dates:
        new_id, new_date = new_dates[e['event_id']]
        e['event_id'] = new_id
        e['date_utc'] = new_date

with open(path, 'w', encoding='utf-8') as f:
    json.dump(data, f, indent=2, ensure_ascii=False)

print('Updated dates:')
for e in data:
    print(e['event_id'], e['date_utc'])