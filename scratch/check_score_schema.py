import requests, json

r = requests.get('http://localhost:8000/openapi.json')
spec = r.json()
ep = spec['paths'].get('/v1/score_candidate', {}).get('post', {})
content = ep.get('requestBody', {}).get('content', {}).get('multipart/form-data', {})
schema = content.get('schema', {})
ref = schema.get('$ref', '')
model = ref.split('/')[-1]
print('Model:', model)
props = spec.get('components', {}).get('schemas', {}).get(model, {}).get('properties', {})
print('Champs score_candidate:', list(props.keys()))
print('\nTest scoring avec un PDF reel...')
