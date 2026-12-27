import assert from "node:assert/strict";
import { test } from "node:test";
import { declinedNotice, errorNotice } from "../src/messages.ts";

const every = [
  errorNotice(null),
  errorNotice(429, "rate_limit"),
  errorNotice(429, "personal_limit"),
  errorNotice(429, "daily_limit"),
  errorNotice(401, "wrong_code"),
  errorNotice(502, "server_error"),
  errorNotice(503, "missing_api_key"),
  errorNotice(422),
  errorNotice(500),
  declinedNotice("missing_evidence"),
  declinedNotice("contradictory_evidence"),
  declinedNotice("rejected_citations"),
];

test("every message is Amharic only, without internal names", () => {
  for (const notice of every) {
    assert.ok(notice);
    assert.match(notice.title, /[ሀ-ፚ]/);
    assert.match(notice.text, /[ሀ-ፚ]/);
    assert.doesNotMatch(notice.title + notice.text, /[A-Za-z]/);
  }
});

test("a limit, an outage and no connection are told apart", () => {
  const titles = [errorNotice(429), errorNotice(502, "timeout"), errorNotice(null)].map(
    (notice) => notice.title,
  );
  assert.equal(new Set(titles).size, 3);
});

test("the reader learns whether to wait minutes or until tomorrow", () => {
  assert.match(errorNotice(429, "rate_limit").text, /ደቂቃ/);
  assert.match(errorNotice(429, "personal_limit").text, /ነገ/);
  assert.match(errorNotice(429, "daily_limit").text, /ነገ/);
  assert.notDeepEqual(errorNotice(429, "personal_limit"), errorNotice(429, "daily_limit"));
});

test("a limit is recognised by its code or by its status", () => {
  assert.deepEqual(errorNotice(502, "rate_limit"), errorNotice(429));
});

test("a missing or refused key looks like an outage, not like the reader's mistake", () => {
  const outage = errorNotice(502, "server_error");
  assert.deepEqual(errorNotice(503, "missing_api_key"), outage);
  assert.deepEqual(errorNotice(502, "authentication"), outage);
});

test("a question our books do not answer sends the reader to a person", () => {
  const notice = declinedNotice("missing_evidence");
  assert.match(notice.title, /በመጽሐፎቻችን/);
  assert.match(notice.text, /ካህን/);
});

test("books that disagree are left for the reader to read, without sending them to a priest", () => {
  const notice = declinedNotice("contradictory_evidence");
  assert.match(notice.text, /ያንብቡ/);
  assert.doesNotMatch(notice.text, /ካህን/);
});

test("a real answer has no declined message", () => {
  assert.equal(declinedNotice("none"), null);
});
