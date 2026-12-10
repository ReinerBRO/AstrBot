const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { createRequire } = require('node:module');
const test = require('node:test');
const root = path.resolve(__dirname, '../..');
const fromDashboard = createRequire(path.join(root, 'dashboard/package.json'));
const axios = fromDashboard('axios');
const MockAdapter = fromDashboard('axios-mock-adapter');
const ts = fromDashboard('typescript');
const source = fs.readFileSync(path.join(root, 'dashboard/src/utils/recommendationInstall.ts'), 'utf8');
const compiled = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020, esModuleInterop: true } }).outputText;
const loaded = { exports: {} };
new Function('require', 'module', 'exports', compiled)(fromDashboard, loaded, loaded.exports);
const { installRecommendedPlugin, refreshRecommendedPluginStates } = loaded.exports;
global.localStorage = { getItem: () => null };
const candidate = { name: 'Example', repo: 'https://github.com/example/plugin' };
const installed = { id: 'plugin:example', name: 'Example', source: 'installed', available: true, commands: [{ command: '/example', description: 'Example' }] };

test('existing runtime plugin skips installation', async () => {
  const mock = new MockAdapter(axios);
  try {
    mock.onGet('/api/recommendation/plugin-state').reply(200, { status: 'ok', data: installed });
    assert.deepEqual(await installRecommendedPlugin(candidate), installed);
    assert.equal(mock.history.post.length, 0);
  } finally { mock.restore(); }
});

test('successful installation refreshes real registered commands', async () => {
  const mock = new MockAdapter(axios);
  try {
    mock.onGet('/api/recommendation/plugin-state').replyOnce(200, { status: 'ok', data: {} });
    mock.onPost('/api/plugin/install').reply(200, { status: 'ok', data: { name: 'example' } });
    mock.onGet('/api/recommendation/plugin-state').reply(200, { status: 'ok', data: installed });
    assert.deepEqual(await installRecommendedPlugin(candidate), installed);
    assert.equal(mock.history.post.length, 1);
  } finally { mock.restore(); }
});

test('compatibility warning is not treated as installed', async () => {
  const mock = new MockAdapter(axios);
  try {
    mock.onGet('/api/recommendation/plugin-state').reply(200, { status: 'ok', data: {} });
    mock.onPost('/api/plugin/install').reply(200, { status: 'warning', message: 'Incompatible version' });
    await assert.rejects(installRecommendedPlugin(candidate), /Incompatible version/);
  } finally { mock.restore(); }
});

test('duplicate installation race resolves to the existing runtime plugin', async () => {
  const mock = new MockAdapter(axios);
  try {
    mock.onGet('/api/recommendation/plugin-state').replyOnce(200, { status: 'ok', data: {} });
    mock.onPost('/api/plugin/install').reply(200, { status: 'error', message: 'Already installed' });
    mock.onGet('/api/recommendation/plugin-state').reply(200, { status: 'ok', data: installed });
    assert.deepEqual(await installRecommendedPlugin(candidate), installed);
  } finally { mock.restore(); }
});

test('missing runtime registration does not invent commands', async () => {
  const mock = new MockAdapter(axios);
  try {
    mock.onGet('/api/recommendation/plugin-state').reply(200, { status: 'ok', data: {} });
    mock.onPost('/api/plugin/install').reply(200, { status: 'ok', data: { name: 'example' } });
    await assert.rejects(installRecommendedPlugin(candidate), /尚未注册/);
  } finally { mock.restore(); }
});

function savedRecommendation(plugin = candidate) {
  return {
    candidates: [{ ...plugin, id: `market:${plugin.repo}`, source: 'marketplace', available: false }],
    candidate_pool: { installed: 2, marketplace: 3 },
  };
}

test('history hydration shares lookups and restores installed commands on every card', async () => {
  const mock = new MockAdapter(axios);
  try {
    mock.onGet('/api/recommendation/plugin-state').reply(200, { status: 'ok', data: installed });
    const cards = [savedRecommendation(), savedRecommendation()];
    await refreshRecommendedPluginStates(cards, () => true);
    assert.equal(mock.history.get.length, 1);
    assert.equal(mock.history.post.length, 0);
    for (const card of cards) {
      assert.equal(card.candidates[0].source, 'installed');
      assert.deepEqual(card.candidates[0].commands, installed.commands);
      assert.deepEqual(card.candidate_pool, { installed: 3, marketplace: 2 });
    }
  } finally { mock.restore(); }
});

test('one failed history lookup does not prevent other installed cards from refreshing', async () => {
  const mock = new MockAdapter(axios);
  try {
    const failedPlugin = { name: 'Unavailable', repo: 'https://github.com/example/unavailable' };
    mock.onGet('/api/recommendation/plugin-state').reply(config =>
      config.params.repo === candidate.repo
        ? [200, { status: 'ok', data: installed }]
        : [503, { message: 'Unavailable' }]);
    const cards = [savedRecommendation(), savedRecommendation(failedPlugin)];
    await refreshRecommendedPluginStates(cards, () => true);
    assert.equal(cards[0].candidates[0].source, 'installed');
    assert.equal(cards[1].candidates[0].source, 'marketplace');
    assert.deepEqual(cards[1].candidate_pool, { installed: 2, marketplace: 3 });
  } finally { mock.restore(); }
});

test('late history hydration is ignored after changing session or replacing history', async () => {
  const mock = new MockAdapter(axios);
  try {
    let resolveLookup;
    const lookup = new Promise(resolve => { resolveLookup = resolve; });
    mock.onGet('/api/recommendation/plugin-state').reply(() => lookup);
    const cards = [savedRecommendation()];
    let current = true;
    const refreshing = refreshRecommendedPluginStates(cards, () => current);
    current = false;
    resolveLookup([200, { status: 'ok', data: installed }]);
    await refreshing;
    assert.equal(cards[0].candidates[0].source, 'marketplace');
    assert.deepEqual(cards[0].candidate_pool, { installed: 2, marketplace: 3 });
  } finally { mock.restore(); }
});

test('late hydration preserves a card updated by a completed installation', async () => {
  const mock = new MockAdapter(axios);
  try {
    let resolveLookup;
    const lookup = new Promise(resolve => { resolveLookup = resolve; });
    mock.onGet('/api/recommendation/plugin-state').reply(() => lookup);
    const cards = [savedRecommendation()];
    const refreshing = refreshRecommendedPluginStates(cards, () => true);
    const currentCommands = [{ command: '/updated', description: 'New command' }];
    Object.assign(cards[0].candidates[0], installed, { commands: currentCommands });
    cards[0].candidate_pool = { installed: 3, marketplace: 2 };
    resolveLookup([200, { status: 'ok', data: installed }]);
    await refreshing;
    assert.deepEqual(cards[0].candidates[0].commands, currentCommands);
    assert.deepEqual(cards[0].candidate_pool, { installed: 3, marketplace: 2 });
  } finally { mock.restore(); }
});
