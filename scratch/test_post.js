const http = require('http');

const boundary = '----WebKitFormBoundary7MA4YWxkTrZu0gW';
const body = '--' + boundary + '\r\n' +
             'Content-Disposition: form-data; name="file"; filename="test.pdf"\r\n' +
             'Content-Type: application/pdf\r\n\r\n' +
             '%PDF-1.4 dummy pdf\r\n' +
             '--' + boundary + '--\r\n';

const req = http.request({
  host: 'api',
  port: 8000,
  path: '/v1/ingest-cv',
  method: 'POST',
  headers: {
    'Content-Type': 'multipart/form-data; boundary=' + boundary,
    'Content-Length': Buffer.byteLength(body)
  }
}, (res) => {
  console.log('HTTP Status:', res.statusCode);
  res.on('data', (d) => process.stdout.write(d));
});

req.on('error', (err) => {
  console.error('Connection error:', err);
});

req.write(body);
req.end();
