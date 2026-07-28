import sqlalchemy

engine = sqlalchemy.create_engine('postgresql+psycopg2://mercure:mercure123@localhost:5434/mercure_cv')
conn = engine.connect()

total = conn.execute(sqlalchemy.text('SELECT COUNT(*) FROM candidate_records')).scalar()
print(f'Total enregistrements: {total}')

scored = conn.execute(sqlalchemy.text('SELECT COUNT(*) FROM candidate_records WHERE ai_score IS NOT NULL')).scalar()
print(f'Avec score AI:        {scored}')

print('\nPar statut:')
res = conn.execute(sqlalchemy.text('SELECT status, COUNT(*) FROM candidate_records GROUP BY status ORDER BY status'))
for r in res:
    print(f'  {r[0]}: {r[1]}')

print('\n--- Candidats scorés (triés par score) ---')
q = 'SELECT sender_name, ai_score, job_id, status, created_at FROM candidate_records WHERE ai_score IS NOT NULL ORDER BY ai_score DESC'
res2 = conn.execute(sqlalchemy.text(q))
for r in res2:
    print(f'  Nom={r[0]} | Score={r[1]} | Job={r[2]} | Status={r[3]}')

conn.close()
