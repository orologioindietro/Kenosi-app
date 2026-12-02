// node tests/prova_avvisi_cifrati.mjs servizio/kenosis-worker.js
// Verifica RFC 8291: cifra con il codice del servizio, decifra come farebbe il telefono.
import fs from 'node:fs';
import crypto from 'node:crypto';
const src = fs.readFileSync(process.argv[2], 'utf8');
const pezzo = (inizio, fine) => src.slice(src.indexOf(inizio), src.indexOf(fine));
const codice = pezzo('const daB64url', 'function oraLocale');
const f = new Function(codice + '; return cifraPush;')();
const ecdh = crypto.createECDH('prime256v1'); ecdh.generateKeys();
const auth = crypto.randomBytes(16);
const b64u = b => Buffer.from(b).toString('base64url');
const testo = JSON.stringify({ k: 'promemoria', m: ['2026-12-02T20:00|t'] });
const body = Buffer.from(await f({ p256dh: b64u(ecdh.getPublicKey()), auth: b64u(auth) }, testo));
// decifra (lato telefono)
const sale = body.subarray(0, 16), rs = body.readUInt32BE(16), idlen = body[20], asPub = body.subarray(21, 21 + idlen), ct = body.subarray(21 + idlen);
const cond = ecdh.computeSecret(asPub);
const hk = (salt, ikm, info, n) => Buffer.from(crypto.hkdfSync('sha256', ikm, salt, info, n));
const ikm = hk(auth, cond, Buffer.concat([Buffer.from('WebPush: info\0'), ecdh.getPublicKey(), asPub]), 32);
const cek = hk(sale, ikm, Buffer.from('Content-Encoding: aes128gcm\0'), 16);
const nonce = hk(sale, ikm, Buffer.from('Content-Encoding: nonce\0'), 12);
const d = crypto.createDecipheriv('aes-128-gcm', cek, nonce); d.setAuthTag(ct.subarray(ct.length - 16));
const chiaro = Buffer.concat([d.update(ct.subarray(0, ct.length - 16)), d.final()]);
const fine = chiaro.lastIndexOf(2);
console.log('rs', rs, 'idlen', idlen, '| decifrato:', chiaro.subarray(0, fine).toString(), '| uguale:', chiaro.subarray(0, fine).toString() === testo);
