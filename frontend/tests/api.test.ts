import assert from "node:assert/strict";
import { afterEach, test } from "node:test";
import { AskError, askQuestion, isSignedIn, listBooks, sendFeedback, signIn, SignInNeeded } from "../src/api.ts";
import { errorNotice } from "../src/messages.ts";

type Call = { url: string; method: string; body: unknown };
let calls: Call[] = [];
const realFetch = globalThis.fetch;

function reply(status: number, body: unknown = null): void {
  calls = [];
  globalThis.fetch = async (url, options) => {
    calls.push({
      url: String(url),
      method: options?.method ?? "GET",
      body: options?.body ? JSON.parse(String(options.body)) : null,
    });
    return new Response(status === 204 ? null : JSON.stringify(body), { status });
  };
}

afterEach(() => {
  globalThis.fetch = realFetch;
});

test("the page and the server share one address, so nothing has to be configured", async () => {
  reply(200, { answer_text: "መልስ" });
  await askQuestion("ሜሮን ምንድን ነው?");
  assert.deepEqual(calls, [{ url: "/api/answers", method: "POST", body: { question: "ሜሮን ምንድን ነው?" } }]);
});

test("a question from someone who is no longer signed in asks for the code again", async () => {
  reply(401, { detail: { code: "sign_in" } });
  await assert.rejects(askQuestion("ሜሮን?"), SignInNeeded);
});

test("each daily limit reaches the reader with its own message", async () => {
  for (const code of ["personal_limit", "daily_limit"]) {
    reply(429, { detail: { code } });
    await assert.rejects(askQuestion("ሜሮን?"), (error: unknown) => {
      assert.ok(error instanceof AskError);
      assert.deepEqual(error.notice, errorNotice(429, code));
      return true;
    });
  }
});

test("a wrong code is explained, and is not treated as an outage", async () => {
  reply(401, { detail: { code: "wrong_code" } });
  await assert.rejects(signIn("AAAAA-AAAAA"), (error: unknown) => {
    assert.ok(error instanceof AskError);
    assert.deepEqual(error.notice, errorNotice(401, "wrong_code"));
    return true;
  });
});

test("the session says whether a code is needed", async () => {
  reply(200, { signed_in: false });
  assert.equal(await isSignedIn(), false);
  reply(200, { signed_in: true });
  assert.equal(await isSignedIn(), true);
});

test("feedback carries the answer's number and never the question", async () => {
  reply(204);
  await sendFeedback("abc", "wrong");
  assert.deepEqual(calls[0], { url: "/api/feedback", method: "POST", body: { answer_id: "abc", verdict: "wrong" } });
});

test("books without a title are not shown under an internal name", async () => {
  reply(200, [{ document_id: "a", title: "ምስጢረ ሜሮን" }, { document_id: "b", title: null }]);
  assert.deepEqual(await listBooks(), ["ምስጢረ ሜሮን"]);
});
