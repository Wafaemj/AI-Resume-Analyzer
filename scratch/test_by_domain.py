import time, requests, json
time.sleep(4)
r = requests.get('http://localhost:8000/v1/candidates-by-domain')
d = r.json()
print('Total candidats scores:', d['total_candidats'])
print('Domaines:', d['total_domaines'])
for g in d['groupes']:
    print(f"  {g['domaine']}: Junior={len(g['junior'])}, Mid={len(g['mid_level'])}, Senior={len(g['senior'])}")
    for c in g['junior'] + g['mid_level'] + g['senior']:
        print(f"    -> {c['nom']} | score={c['ai_score']} | niveau={c['niveau']}")
