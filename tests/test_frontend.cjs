'use strict';
// Optional Node check of proposal matching; the application has no Node runtime dependency.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, '../web/app.js'), 'utf8');
const start = source.indexOf('function proposalTargets(');
const end = source.indexOf('function proposalView(', start);
assert.ok(start >= 0 && end > start);
const match = vm.runInNewContext(source.slice(start, end) + '; proposalTargets;');
const signup = {id: 'signup', title: '报名校园创新挑战赛'};
const submit = {id: 'submit', title: '提交作品材料：代码仓库和文档'};
const cases = [
  {name: 'same title', proposals: [{title: signup.title}], tasks: [signup, submit], ids: ['signup']},
  {name: 'changed AI wording', proposals: [{title: '完成报名'}, {title: '递交作品材料'}], tasks: [signup, submit], ids: ['signup', 'submit']},
  {name: 'punctuation and case', proposals: [{title: 'SEND REPORT'}], tasks: [{id: 'report', title: 'Send: Report!'}], ids: ['report']},
  {name: 'two registration tasks are ambiguous', proposals: [{title: '完成报名'}], tasks: [signup, {id: 'second', title: '报名下一轮选拔'}], ids: [null]},
  {name: 'two proposals cannot overwrite one task', proposals: [{title: signup.title}, {title: '完成报名'}], tasks: [signup], ids: [null, null]},
  {name: 'registration is not submission', proposals: [{title: '提交作品'}], tasks: [signup], ids: [null]},
  {name: 'unknown action stays manual', proposals: [{title: '准备答辩'}], tasks: [signup, submit], ids: [null]},
  {name: 'completed task retains identity', proposals: [{title: '完成报名'}], tasks: [{...signup, done: true}], ids: ['signup']},
];
for (const example of cases) {
  const before = JSON.stringify(example);
  assert.deepEqual(Array.from(match(example.proposals, example.tasks), task => task?.id ?? null), example.ids, example.name);
  assert.equal(JSON.stringify(example), before, 'matching must not alter tasks or proposals');
}
console.log(`${cases.length} proposal matching cases passed`);
