import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";

const page = readFileSync(new URL("../planner.html", import.meta.url), "utf8");
const source = page.match(/<script id="model">([\s\S]+?)<\/script>/)[1];
const model = runInNewContext(source + "\n({validatePlan,example,shift,weekOf,workload,issue,nextSlot,blank,brief,isReady,calendar,calendarFile})",{crypto:globalThis.crypto,TextEncoder});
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

// Static text scan only: it checks the CSP and a fixed list of storage and request APIs.
// It does not cover every element that can load a URL (img, link, iframe, srcset).
// The "no outbound requests" claim is verified manually in checks.md.
test("static scan: CSP default-src 'none', no remote script tags, storage or fetch-style APIs", () => {
  assert.match(page,/default-src 'none'/);
  const forbidden=/\b(?:localStorage|sessionStorage|indexedDB|XMLHttpRequest|sendBeacon|innerHTML|document\.write)\b|\bfetch\s*\(|<script[^>]* src=/;
  assert.match('fetch("https://example.com/collect")',forbidden);
  assert.match("fetch(url)",forbidden);
  assert.doesNotMatch(page,forbidden);
});

test("saving keeps the close warning and printed fields keep line breaks", () => {
  const save=page.match(/byId\("save"\)\.onclick=\(\)=>\{([\s\S]+?)\n\};/)[1];
  assert.doesNotMatch(save,/dirty\s*=\s*false/);
  assert.match(page,/#paper p\{[^}]*white-space:pre-wrap/);
});

test("calendar exports dated headlines only, escapes text and folds UTF-8 lines", () => {
  const plan=example();
  plan.issues[1].date=plan.issues[0].date;
  plan.issues[0].headline="Book, club; Q\\A "+"🦀".repeat(60);
  const data=model.calendarFile(plan,new Date("2026-12-01T05:12:13Z"));
  assert.ok(data.endsWith("END:VCALENDAR\r\n"));
  for(const line of data.split("\r\n")) assert.ok(Buffer.byteLength(line)<=75);
  const unfolded=data.replaceAll("\r\n ","");
  assert.ok(unfolded.includes("SUMMARY:Book\\, club\\; Q\\\\A "+"🦀".repeat(60)+"\r\n"));
  assert.equal(data.match(/DTSTART;VALUE=DATE:20270101/g).length,2);
  assert.equal(data.match(/DTSTAMP:20261201T051213Z/g).length,3);
  assert.equal(data.match(/CLASS:PRIVATE\r\nTRANSP:TRANSPARENT/g).length,3);
  assert.doesNotMatch(data,/facilitator|Newsletter|Reading Circle|short books|ATTENDEE|ORGANIZER|VALARM/);
});

test("calendar IDs survive rescheduling and import, including legacy plans", () => {
  const old=example();
  delete old.issues[0].id;
  const plan=model.validatePlan(old);
  const copy=model.validatePlan(JSON.parse(JSON.stringify(plan)));
  copy.issues[0].date="2027-03-01";
  copy.issues[0].headline="Changed";
  const ids=p=>model.calendarFile(p).match(/^UID:.+$/gm).sort();
  assert.deepEqual(ids(copy),ids(plan));
  assert.equal(new Set(ids(copy)).size,3);
  for(const id of [copy.issues[1].id,"malformed\r\nATTENDEE:bad",null]) {
    copy.issues[0].id=id;
    assert.throws(()=>model.validatePlan(copy));
  }
});

// Runs the page's own UI script against stand-in elements, without a browser.
function openPage() {
  const ui=page.match(/<script>([\s\S]+?)<\/script>/)[1];
  const element=()=>({value:"",type:"text",style:{},validity:{valid:true},listeners:{},
    addEventListener(type,run) { (this.listeners[type]??=[]).push(run); },
    fire(type) { for(const run of this.listeners[type]??[]) run({}); },
    setAttribute() {}, append() {}, replaceChildren() {}, focus() {}});
  const elements={};
  const byId=id=>elements[id]??=element();
  for(const id of ["capacity","hours"]) byId(id).type="number";
  runInNewContext(source+ui,{crypto:globalThis.crypto,TextEncoder,
    document:{...element(),getElementById:byId,createElement:element},window:element()});
  return byId;
}

test("typing a date is left alone until focus leaves the field", () => {
  const byId=openPage(), date=byId("date"), saved=date.value;
  // Chromium reports a half-typed date as an empty, invalid value and
  // fires both input and change after each keystroke.
  Object.assign(date,{value:"half-typed",validity:{valid:false}});
  date.fire("input");
  date.fire("change");
  assert.equal(date.value,"half-typed");
  assert.notEqual(byId("alert").hidden,false);
  date.fire("blur");
  assert.equal(date.value,saved);
  assert.equal(byId("alert").hidden,false);
  assert.match(byId("alert").textContent,/date/);
});

test("invalid hours are restored with a message that stays on screen", () => {
  const byId=openPage(), hours=byId("hours");
  Object.assign(hours,{value:"2.3",validity:{valid:false}});
  hours.fire("change");
  assert.equal(hours.value,3);
  assert.match(byId("alert").textContent,/half-hour/);
  assert.match(page,/#alert\{position:fixed;[^}]*pointer-events:none/);
});
