import test, { after, before } from 'node:test';
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createInterface } from 'node:readline';
import { fileURLToPath } from 'node:url';
import { Client } from '@modelcontextprotocol/client';
import { StdioClientTransport } from '@modelcontextprotocol/client/stdio';
import { components } from '../src/data/index.js';

const path = fileURLToPath(new URL('../server/mcp.js', import.meta.url)), client = new Client({ name: 'sanctuary-test', version: '1.0.0' });
const call = async (name, args) => { const r = await client.callTool({ name, arguments: args }); return { ...r, text: r.content[0].text, data: r.structuredContent }; };
before(() => client.connect(new StdioClientTransport({ command: process.execPath, args: [path], stderr: 'ignore' })));
after(() => client.close());

test('lists seven read-only tools with input schemas', async () => {
  const { tools } = await client.listTools();
  assert.deepEqual(tools.map((t) => t.name).sort(), ['compare_components', 'get_component', 'list_components', 'measure_component', 'read_passage', 'search_sanctuary', 'verify_component']);
  for (const t of tools) {
    assert.equal(t.annotations.readOnlyHint, true, t.name);
    assert.ok(t.description.length > 60 && t.inputSchema.type === 'object', t.name);
  }
});

test('read_passage reads verses in several notations', async () => {
  for (const ref of ['1KI 7:23', '1 Kings 7:23', '1 kings 7:23']) assert.match((await call('read_passage', { ref })).text, /thirty cubits/);
  assert.equal((await call('read_passage', { ref: 'EXO 25:10-22' })).data.verses.length, 13);
  assert.ok((await call('read_passage', { ref: 'Exodus 26' })).data.verses.length > 30);
});

test('component tools answer from the registry and the live geometry', async () => {
  assert.ok(byIdHas('tab.ark'), 'tab.ark missing from the registry');
  assert.equal((await call('search_sanctuary', { query: 'ark', structure: 'tabernacle' })).data.components[0].id, 'tab.ark');
  const got = (await call('get_component', { id: 'tab.ark' })).data;
  assert.ok(got.verses.some((v) => v.ref === 'EXO 25:10'));
  assert.deepEqual(got.dims.find((d) => d.cubits === 2.5).metres, { common: 1.113, royal: 1.313 });
  assert.equal((await call('list_components', { structure: 'tabernacle' })).data.total, components.filter((c) => c.structure === 'tabernacle').length);
  const m = (await call('measure_component', { id: 'tab.ark', part: 'chest', axis: 'x' })).data;
  assert.equal(m.cubits, 2.5);
  assert.equal((await call('verify_component', { id: 'tab.ark' })).data.passed, true);
  assert.deepEqual((await call('compare_components', { a: 'tab.ark', b: 'tab.ark' })).data.sizesInCubits[0].ratio, 1);
});
const byIdHas = (id) => components.some((c) => c.id === id);

test('mistakes come back as helpful tool errors, not crashes', async () => {
  const cases = [
    ['get_component', { id: 'tab.arc' }, /Close matches: .*tab\.ark/],
    ['get_component', { id: '__proto__' }, /No component/],
    ['measure_component', { id: 'tab.ark', part: 'lid', axis: 'x' }, /Parts: .*chest/],
    ['measure_component', { id: 'tab.ark', part: 'chest', axis: 'w' }, /axis/],
    ['read_passage', { ref: 'Genesis 1:1' }, /not in this collection/],
    ['read_passage', { ref: 'EXO 25:99' }, /verses 1 to 40/],
    ['read_passage', { ref: 'nonsense' }, /Cannot read/],
    ['search_sanctuary', { query: '' }, /query/],
  ];
  for (const [name, args, want] of cases) {
    const r = await call(name, args).catch((e) => ({ isError: true, text: e.message })); // the SDK may reject bad input either way
    assert.equal(r.isError, true, `${name} ${JSON.stringify(args)}`);
    assert.match(r.text, want);
  }
});

test('raw initialise handshake: only protocol messages on stdout, clean exit', async () => {
  const p = spawn(process.execPath, [path], { stdio: ['pipe', 'pipe', 'ignore'] }), lines = createInterface({ input: p.stdout })[Symbol.asyncIterator]();
  const send = (m) => p.stdin.write(`${JSON.stringify({ jsonrpc: '2.0', ...m })}\n`), next = async () => JSON.parse((await lines.next()).value);
  send({ id: 1, method: 'initialize', params: { protocolVersion: '2025-06-18', capabilities: {}, clientInfo: { name: 'raw', version: '1' } } });
  const init = await next();
  assert.equal(init.id, 1);
  assert.equal(init.result.serverInfo.name, 'sanctuary');
  send({ method: 'notifications/initialized' });
  send({ id: 2, method: 'tools/call', params: { name: 'read_passage', arguments: { ref: 'EXO 25:10' } } });
  assert.match((await next()).result.content[0].text, /two and a half cubits/);
  p.stdin.end();
  assert.equal(await new Promise((r) => p.on('exit', r)), 0);
});
