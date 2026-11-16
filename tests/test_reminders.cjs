'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, '../web/app.js'), 'utf8');
const start = source.indexOf('function notificationStatus(){');
const end = source.indexOf('function renderAuth(', start);
assert.ok(start >= 0 && end > start);

function harness() {
  const storage = new Map([['campus-notify', 'on']]);
  const nodes = [], box = {textContent: '', className: ''};
  const h = {tasks: [], calls: 0, nodes, storage, box};
  const context = {
    state: {user: {id: 'owner-a'}},
    localStorage: {getItem: key => storage.get(key) ?? null, setItem: (key, value) => storage.set(key, value)},
    api: async () => { h.calls++; return h.fetch ? h.fetch() : {tasks: structuredClone(h.tasks)}; },
    $: () => box,
    $$: () => nodes.filter(node => !node.removed),
    toast: (message, type, undo, duration) => {
      const node = {message, duration, dataset: {}, children: [], removed: false,
        append(child) { this.children.push(child); }, remove() { this.removed = true; }};
      nodes.push(node); return node;
    },
    document: {createElement: () => ({textContent: ''})},
    dateShort: value => value,
    moveReminderToasts() {},
    modal: {open: false}, openReader() {},
    console: {warn() {}},
  };
  // Any attempt to invoke a desktop notification fails this test immediately.
  Object.defineProperty(context, 'Notification', {get() { throw new Error('Desktop notifications must not be used'); }});
  context.window = new Proxy({}, {get() { throw new Error('No browser permission or system-notification calls'); }});
  vm.createContext(context);
  vm.runInContext(source.slice(start, end), context);
  h.context = context;
  h.run = () => context.reminders();
  h.visible = () => nodes.filter(node => !node.removed);
  return h;
}
const task = (extra = {}) => ({id: 'task-a', item_id: 'notice-a', title: '页内提醒验收', due_at: new Date(Date.now() - 60000).toISOString(), remind_minutes: 0, done: false, ...extra});
async function main() {
  let passed = 0;
  async function check(name, fn) { await fn(); passed++; }
  await check('future and undated tasks stay quiet', async () => {
    const h = harness(); h.tasks = [task({due_at: new Date(Date.now() + 3600000).toISOString()}), task({id: 'undated', due_at: null})];
    await h.run(); assert.equal(h.visible().length, 0);
  });
  await check('due task persists and polling does not duplicate', async () => {
    const h = harness(); h.tasks = [task()]; await h.run(); await h.run();
    assert.equal(h.visible().length, 1); assert.equal(h.visible()[0].duration, 0);
    assert.ok(h.visible()[0].message.includes('页内提醒验收'));
    assert.deepEqual(h.visible()[0].children.map(child => child.textContent), ['查看通知', '知道了']);
  });
  await check('acknowledgement prevents repeat across reload', async () => {
    const h = harness(); h.tasks = [task()]; await h.run();
    h.visible()[0].children.find(child => child.textContent === '知道了').onclick();
    await h.run(); assert.equal(h.visible().length, 0);
    const next = harness(); next.tasks = h.tasks;
    for (const [key, value] of h.storage) next.storage.set(key, value);
    await next.run(); assert.equal(next.visible().length, 0);
  });
  await check('changed deadline gets a new reminder', async () => {
    const h = harness(); h.tasks = [task()]; await h.run(); h.visible()[0].children[1].onclick();
    h.tasks[0].due_at = new Date(Date.now() - 30000).toISOString(); await h.run(); assert.equal(h.visible().length, 1);
  });
  await check('completed or removed tasks clear the reminder', async () => {
    const h = harness(); h.tasks = [task()]; await h.run(); h.tasks[0].done = true;
    await h.run(); assert.equal(h.visible().length, 0);
  });
  await check('advance reminder respects configured minutes', async () => {
    const h = harness(); h.tasks = [task({due_at: new Date(Date.now() + 1800000).toISOString(), remind_minutes: 60})];
    await h.run(); assert.equal(h.visible().length, 1);
  });
  await check('disabled reminders do not fetch or display', async () => {
    const h = harness(); h.tasks = [task()]; h.storage.set('campus-notify', 'off'); await h.run();
    assert.equal(h.calls, 0); assert.equal(h.visible().length, 0);
  });
  await check('backend error is visible in settings', async () => {
    const h = harness(); h.fetch = async () => { throw new Error('server offline'); }; await h.run();
    assert.ok(h.box.textContent.includes('后端服务')); assert.equal(h.visible().length, 0);
  });
  await check('late prior-account data is ignored', async () => {
    const h = harness(); let finish; h.fetch = () => new Promise(resolve => { finish = resolve; });
    const pending = h.run(); h.context.state.user = {id: 'owner-b'}; finish({tasks: [task()]}); await pending;
    assert.equal(h.visible().length, 0);
  });
  await check('old desktop sent markers do not suppress page reminders', async () => {
    const h = harness(); const t = task(); h.tasks = [t]; h.storage.set('campus-reminded-' + t.id + '-' + t.due_at, '1');
    await h.run(); assert.equal(h.visible().length, 1);
  });
  console.log(`${passed} page-reminder cases passed; no desktop notification APIs used`);
}
main().catch(error => { console.error(error); process.exitCode = 1; });
