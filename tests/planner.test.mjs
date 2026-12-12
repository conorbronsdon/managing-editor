import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";

const page = readFileSync(new URL("../planner.html", import.meta.url), "utf8");
const source = page.match(/<script id="model">([\s\S]+?)<\/script>/)[1];
const model = runInNewContext(source + "\n({validatePlan,example,shift,weekOf,workload,issue,nextSlot,blank,brief,isReady,calendar})");
const example = () => model.example("2026-12-28");

test("calendar groups Monday through Sunday across leap days and new year", () => {
  assert.equal(model.shift("2024-02-28",1),"2024-02-29");
  assert.equal(model.weekOf("2027-01-03"),"2026-12-28");
  assert.equal(model.weekOf("2027-01-04"),"2027-01-04");
  const plan=example();
  assert.equal(model.nextSlot(plan,"2026-12-28"),"2027-01-22");
  assert.equal(model.nextSlot(plan,"2027-01-30"),"2027-01-30");
  assert.equal(model.nextSlot(model.blank(),"2026-12-28"),"2026-12-28");
});

test("overload is the sum of dated work only", () => {
  const plan=example();
  plan.issues.push(model.issue("2027-01-03"));
  assert.equal(model.workload(plan).get("2026-12-28"),5);
  assert.equal(model.workload(plan).size,3);
  assert.match(model.brief(plan),/week of 2026-12-28 by 1 h/);
  assert.equal(model.calendar(plan).length,4);
  assert.ok(model.isReady(plan.issues[0]));
  assert.equal(model.isReady(plan.issues[1]),false);
});

test("plans round trip with only supported fields and preserve private details as inert text", () => {
  const plan=example();
  plan.issues[0].extra="omit";
  plan.issues[0].promise="Read [the report](https://example.com)\n# title <tag>";
  const clean=model.validatePlan(JSON.parse(JSON.stringify(plan)));
  assert.equal(clean.issues[0].extra,undefined);
  assert.equal(clean.issues[0].promise,plan.issues[0].promise);
  const text=model.brief(clean);
  assert.ok(!text.includes("[the report]("));
  assert.ok(!text.includes("<tag>"));
  assert.ok(!text.includes("\n# title"));
  assert.ok(text.includes("## Backlog"));
  assert.ok(text.indexOf("2027-01-01") < text.indexOf("2027-01-08"));
});

test("reject malformed, impossible and over-limit data before replacing a plan", () => {
  for (const delta of [{version:2},{capacity:0},{capacity:1.1},{issues:Array(101).fill(model.issue())},{register:99}]) {
    assert.throws(()=>model.validatePlan({...example(),...delta}));
  }
  for (const delta of [{date:"2026-02-29"},{hours:-1},{hours:NaN},{format:"custom"},{headline:"a".repeat(161)}]) {
    assert.throws(()=>model.validatePlan({...example(),issues:[{...model.issue(),...delta}]}));
  }
});

test("file has no remote scripts, embedded analytics, automatic storage or external fetches", () => {
  assert.match(page,/default-src 'none'/);
  assert.doesNotMatch(page,/\b(?:localStorage|sessionStorage|indexedDB|XMLHttpRequest|fetch\(|sendBeacon|innerHTML|document\.write)\b|<script[^>]* src=/);
});
