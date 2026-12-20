import { expect, test, type Page } from "@playwright/test";
import type { ChatEvent, ChatFinal, ChatRequest } from "../../shared/api";

const question = (page: Page) => page.getByLabel("Your question");

/** Opens the chat as a student who has already agreed to the notice. */
async function openChat(page: Page) {
  await page.addInitScript(() => localStorage.setItem("faris_notice_agreed", "1"));
  await page.goto("/");
  await page.getByRole("button", { name: "Ask your first question" }).click();
  await expect(question(page)).toBeVisible();
}

async function ask(page: Page, text: string) {
  await question(page).fill(text);
  await question(page).press("Enter");
}

async function signIn(page: Page) {
  await page.getByRole("banner").getByRole("button", { name: "Sign in" }).click();
  await page.getByLabel("Email").fill("student@example.com");
  await page.getByLabel("Password", { exact: true }).fill("not-a-real-password");
  await page.getByRole("main").getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("button", { name: "My profile" })).toBeVisible();
}

const passage = (ref: string, title: string) => ({
  ref,
  kind: "passage" as const,
  id: `00000000-0000-4000-8000-00000000000${ref.slice(1)}`,
  title,
  url: `https://aubh.edu.bh/${title.toLowerCase().replace(/ /g, "-")}/`,
  last_verified: "2026-12-19",
  term: null,
});

const final = (data: Partial<ChatFinal>): ChatEvent => ({
  event: "final",
  data: {
    log_id: "11111111-1111-4111-8111-111111111111",
    conversation_id: null,
    path: "rag",
    language: "en",
    answer: "",
    headline: null,
    sources: [],
    followup: null,
    referral: null,
    mascot_state: "answering",
    ...data,
  },
});

/** Answers POST /chat with these events and returns the requests it received. */
async function serve(page: Page, ...streams: ChatEvent[][]) {
  const requests: ChatRequest[] = [];
  await page.route("**/api/v1/chat", (route) => {
    const events = streams[Math.min(requests.length, streams.length - 1)];
    requests.push(route.request().postDataJSON());
    return route.fulfill({
      contentType: "text/event-stream",
      body: events.map(({ event, data }) => `event: ${event}\ndata: ${JSON.stringify(data)}\n\n`).join(""),
    });
  });
  return requests;
}

test.describe("first visit", () => {
  test("the student has to agree to the notice before the chat opens", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Meet Faris");
    await page.getByRole("button", { name: "Ask your first question" }).click();
    for (const provider of ["Anthropic", "DeepInfra", "ElevenLabs"]) {
      await expect(page.getByText(provider)).toBeVisible();
    }
    const agree = page.getByRole("button", { name: "Agree and continue" });
    await expect(agree).toBeDisabled();
    await page.getByRole("checkbox").check();
    await agree.click();
    await expect(question(page)).toBeFocused();

    await page.reload();
    await page.getByRole("button", { name: "Ask your first question" }).click();
    await expect(question(page)).toBeVisible();
  });
});

test.describe("answers", () => {
  test("a fact shows the short answer, its source and its term", async ({ page }) => {
    await openChat(page);
    await ask(page, "When is the last day to withdraw from a course?");
    await expect(page.getByText("Thinking…")).toBeVisible();
    await expect(page.getByRole("heading", { name: "Sunday, 28 March 2027" })).toBeVisible();
    await expect(page.getByText("Thinking…")).toBeHidden();
    await expect(page.getByRole("link", { name: "Undergraduate Academic Calendar" })).toHaveAttribute(
      "href",
      "https://aubh.edu.bh/undergraduate-academic-calendar/",
    );
    await expect(page.getByText("Spring 2027", { exact: true })).toBeVisible();
  });

  test("a document answer is streamed and every number leads to its source", async ({ page }) => {
    await openChat(page);
    await ask(page, "Does a W affect my GPA?");
    await expect(page.getByText("No. A W shows on your transcript")).toBeVisible();
    await page.getByRole("button", { name: "Source 2" }).click();
    await expect(page.getByRole("link", { name: "Undergraduate Academic Calendar" })).toBeFocused();
  });

  test("Faris says who he is, without a source or an office", async ({ page }) => {
    await openChat(page);
    await ask(page, "who is faris");
    await expect(page.getByText("I’m Faris, the AI assistant for AUBH students.")).toBeVisible();
    await expect(page.getByRole("listitem").filter({ hasText: "Your major: required courses, electives" })).toBeVisible();
    await expect(page.getByRole("log")).not.toContainText("*");
    await expect(page.getByRole("link", { name: "Open a helpdesk request" })).toHaveCount(0);
    await expect(page.getByRole("heading", { name: /^Source/ })).toHaveCount(0);
  });

  test("a follow-up question can be answered with one tap", async ({ page }) => {
    await openChat(page);
    await ask(page, "How many credits do I need to graduate?");
    await expect(page.getByRole("heading", { name: "What is your major?" })).toBeVisible();
    await page.getByRole("button", { name: "Computer Science", exact: true }).click();
    await expect(page.getByText("Computer Science needs 127 credits.")).toBeVisible();
    await expect(page.getByRole("button", { name: "Finance" })).toHaveCount(0);
  });

  test("a follow-up question can be skipped", async ({ page }) => {
    await openChat(page);
    await ask(page, "How many credits do I need to graduate?");
    await page.getByRole("button", { name: "Skip and show a general answer" }).click();
    await expect(page.getByText("It depends on your major.")).toBeVisible();
    await expect(page.getByRole("heading", { name: "What is your major?" })).toHaveCount(1);
  });

  test("a visa question is referred to an office", async ({ page }) => {
    await openChat(page);
    await ask(page, "Can I work part time on my student visa?");
    await expect(page.getByRole("heading", { name: "Admissions Office" })).toBeVisible();
    await expect(page.getByRole("link", { name: "+973 7799 9997" })).toHaveAttribute("href", "tel:+97377999997");
    await expect(page.getByRole("link", { name: "Open a helpdesk request" })).toBeVisible();
  });

  test("a failed question can be tried again or edited", async ({ page }) => {
    await openChat(page);
    await page.route("**/api/v1/chat", (route) => route.fulfill({ status: 500 }));
    await ask(page, "Where is the Registrar?");
    await expect(page.getByRole("heading", { name: "Faris can’t answer right now" })).toBeVisible();
    await page.getByRole("button", { name: "Edit question" }).click();
    await expect(question(page)).toHaveValue("Where is the Registrar?");

    await question(page).press("Enter");
    await expect(page.getByRole("button", { name: "Try again" })).toBeVisible();
    await page.unroute("**/api/v1/chat");
    await page.getByRole("button", { name: "Try again" }).click();
    await expect(page.getByRole("heading", { name: "Student Commons, first floor" })).toBeVisible();
  });
});

test.describe("design contract, Section 5", () => {
  test("the request holds the question, the chat, the last 4 turns and the language", async ({ page }) => {
    const requests = await serve(page, [
      { event: "state", data: { state: "thinking" } },
      { event: "meta", data: { path: "fact" } },
      final({ path: "fact", headline: "Short answer", answer: "Full sentence." }),
    ]);
    await openChat(page);
    for (let count = 1; count <= 6; count++) {
      await ask(page, `Question ${count}`);
      await expect(page.getByRole("button", { name: "Copy" })).toHaveCount(count);
    }
    expect(requests[0]).toEqual({
      question: "Question 1",
      conversation_id: null,
      history: [],
      ui_language: "en",
    });
    expect(requests[5].history).toHaveLength(8);
    expect(requests[5].history[0]).toEqual({ sender: "student", content: "Question 2" });
    expect(requests[5].history[1]).toEqual({ sender: "faris", content: "Full sentence." });
  });

  test("the conversation id from the final event is sent with the next question", async ({ page }) => {
    const id = "22222222-2222-4222-8222-222222222222";
    const requests = await serve(page, [final({ path: "fact", answer: "Done", conversation_id: id })]);
    await openChat(page);
    await ask(page, "First");
    await expect(page.getByRole("button", { name: "Copy" })).toHaveCount(1);
    await ask(page, "Second");
    await expect.poll(() => requests.length).toBe(2);
    expect(requests[0].conversation_id).toBeNull();
    expect(requests[1].conversation_id).toBe(id);
  });

  test("a fact without a headline shows only its sentence", async ({ page }) => {
    await serve(page, [final({ path: "fact", answer: "The library is open every day." })]);
    await openChat(page);
    await ask(page, "When is the library open?");
    await expect(page.getByText("The library is open every day.")).toBeVisible();
    await expect(page.getByRole("log").getByRole("heading", { level: 2 })).toHaveCount(0);
  });

  test("a list answer is laid out to be scanned, with bold words and no marks", async ({ page }) => {
    const answer =
      "Pay in the **Student Portal**. [P1]\n\n- **Cash**: at the bank. [P1]\n- **Card**: on campus. [P2]\n\nInclude your **student ID**. [P1]";
    await serve(page, [
      { event: "meta", data: { path: "rag" } },
      { event: "token", data: { text: "Pay in the **Student Portal**. [P1]" } },
      { event: "token", data: { text: "\n\n- **Cash**: at the bank. [P1]" } },
      { event: "token", data: { text: "\n- **Card**: on campus. [P2]" } },
      { event: "token", data: { text: "\n\nInclude your **student ID**. [P1]" } },
      final({
        answer,
        sources: [
          { ...passage("P1", "Student Handbook") },
          { ...passage("P2", "Student Handbook") },
        ],
      }),
    ]);
    await openChat(page);
    await ask(page, "How do I pay?");
    const log = page.getByRole("log");
    await expect(page.getByRole("button", { name: "Copy" })).toBeVisible();
    await expect(log.getByRole("listitem").filter({ hasText: "Cash: at the bank." })).toBeVisible();
    await expect(log.locator("strong")).toHaveText(["Student Portal", "Cash", "Card", "student ID"]);
    await expect(log).not.toContainText("*");
    await expect(log).not.toContainText("[P");
    // Both passages are from one document: it is listed once, and its number is not repeated.
    await expect(page.getByRole("link", { name: "Student Handbook" })).toHaveCount(1);
    await expect(page.getByRole("button", { name: /^Source/ })).toHaveCount(0);
    await expect(page.getByRole("heading", { name: "Source", exact: true })).toBeVisible();
  });

  test("passages of one document share a number", async ({ page }) => {
    const answer = "One. [P1][P3]\n\nTwo. [P2]\n\nThree. [P3]";
    await serve(page, [
      { event: "meta", data: { path: "rag" } },
      { event: "token", data: { text: answer } },
      final({
        answer,
        sources: [
          passage("P1", "Student Handbook"),
          { ...passage("P3", "Student Handbook") },
          passage("P2", "Methods of Payment"),
        ],
      }),
    ]);
    await openChat(page);
    await ask(page, "Three passages");
    await expect(page.getByRole("button", { name: "Source 1" })).toHaveCount(2);
    await expect(page.getByRole("button", { name: "Source 2" })).toHaveCount(1);
    await expect(page.getByRole("button", { name: "Source 3" })).toHaveCount(0);
  });

  test("markers keep the prompt numbers but are shown as 1, 2", async ({ page }) => {
    await serve(page, [
      { event: "meta", data: { path: "rag" } },
      { event: "token", data: { text: "First point. [P1] " } },
      { event: "token", data: { text: "Second point. [P3]" } },
      final({
        answer: "First point. [P1] Second point. [P3]",
        sources: [passage("P1", "Student Handbook"), passage("P3", "Methods of Payment")],
      }),
    ]);
    await openChat(page);
    await ask(page, "Two sources");
    await expect(page.getByRole("button", { name: "Source 3" })).toHaveCount(0);
    await page.getByRole("button", { name: "Source 2" }).click();
    await expect(page.getByRole("link", { name: "Methods of Payment" })).toBeFocused();
  });

  test("the history contains the follow-up question, so the server knows what was asked", async ({ page }) => {
    const requests = await serve(
      page,
      [
        final({
          path: "followup",
          answer: "It depends.",
          followup: { question: "Do you commute to campus?", field: "is_commuter" },
          mascot_state: "unsure",
        }),
      ],
      [final({ path: "fact", answer: "Done" })],
    );
    await openChat(page);
    await ask(page, "How do I get here?");
    await page.getByRole("button", { name: "Yes, I commute to campus" }).click();
    await expect.poll(() => requests.length).toBe(2);
    expect(requests[1].history[1].content).toBe("It depends.\nDo you commute to campus?");
  });

  test("an answer that the Citation Checker stops becomes a referral", async ({ page }) => {
    await serve(page, [
      { event: "state", data: { state: "thinking" } },
      { event: "meta", data: { path: "rag" } },
      { event: "token", data: { text: "The first sentence has a source. [P1]" } },
      final({
        path: "referral",
        answer: "The first sentence has a source. [P1]",
        sources: [passage("P1", "Student Handbook")],
        referral: {
          office: "Registrar’s Office",
          email: "registrar@aubh.edu.bh",
          phone: "+973 7799 9997",
          location: "Student Commons, first floor",
          helpdesk_url: "https://support.aubh.edu.bh/support/form/registrar",
        },
        mascot_state: "unsure",
      }),
    ]);
    await openChat(page);
    await ask(page, "A question with half an answer");
    await expect(page.getByText("The first sentence has a source.")).toBeVisible();
    await expect(page.getByText("For the rest of this answer, please contact:")).toBeVisible();
    await expect(page.getByRole("heading", { name: "Registrar’s Office" })).toBeVisible();
  });

  test("a referral to an office without a phone or helpdesk form still shows", async ({ page }) => {
    await serve(page, [
      final({
        path: "referral",
        answer: "For this question, please contact: Registrar’s Office.",
        referral: {
          office: "Registrar’s Office",
          email: "registrar@aubh.edu.bh",
          phone: null,
          location: "Student Commons, first floor",
          helpdesk_url: null,
        },
        mascot_state: "unsure",
      }),
    ]);
    await openChat(page);
    await ask(page, "When are finals?");
    await expect(page.getByRole("heading", { name: "Registrar’s Office" })).toBeVisible();
    await expect(page.getByRole("link", { name: "registrar@aubh.edu.bh" })).toBeVisible();
    await expect(page.getByText("Phone", { exact: true })).toHaveCount(0);
    await expect(page.getByRole("link", { name: "Open a helpdesk request" })).toHaveCount(0);
  });

  test("path error and a stream without a final event both show the error card", async ({ page }) => {
    await serve(
      page,
      [final({ path: "error", mascot_state: "unsure" })],
      [{ event: "state", data: { state: "thinking" } }],
    );
    await openChat(page);
    await ask(page, "First");
    await expect(page.getByRole("button", { name: "Try again" })).toHaveCount(1);
    await ask(page, "Second");
    await expect(page.getByRole("button", { name: "Try again" })).toHaveCount(2);
  });

  test("a rating sends the log id of the answer", async ({ page }) => {
    await serve(page, [final({ path: "fact", answer: "Done" })]);
    await openChat(page);
    await ask(page, "Anything");
    const sent = page.waitForRequest("**/api/v1/ratings");
    await page.getByRole("button", { name: "Helpful", exact: true }).click();
    expect((await sent).postDataJSON()).toEqual({
      log_id: "11111111-1111-4111-8111-111111111111",
      rating: 1,
    });
    await expect(page.getByRole("button", { name: "Helpful", exact: true })).toHaveAttribute("aria-pressed", "true");
  });

  test("guests send no token and signed-in students send theirs", async ({ page }) => {
    const tokens: (string | undefined)[] = [];
    await openChat(page);
    page.on("request", (request) => {
      if (request.url().endsWith("/chat")) tokens.push(request.headers().authorization);
    });
    await ask(page, "Where is the Registrar?");
    await expect(page.getByRole("heading", { name: "Student Commons, first floor" })).toBeVisible();
    await signIn(page);
    await ask(page, "Where is the Registrar?");
    await expect.poll(() => tokens).toEqual([undefined, "Bearer mock-student"]);
  });
});

test.describe("voice", () => {
  test("the recording is sent as audio and the text can be checked before sending", async ({ page }) => {
    await openChat(page);
    const sent = page.waitForRequest("**/api/v1/speech/transcribe");
    await page.getByRole("button", { name: "Talk to Faris" }).click();
    await expect(page.getByText("Tap the red button to finish")).toBeVisible();
    await page.waitForTimeout(1200);
    await page.getByRole("button", { name: "Finish" }).click();
    expect((await sent).headers()["content-type"]).toContain("multipart/form-data");
    await expect(question(page)).toHaveValue("Does a W affect my GPA?");
    await expect(page.getByText("Check your question, then send it.")).toBeVisible();
    await expect(page.getByRole("log")).toHaveCount(0);
  });

  test("holding Space records until it is released", async ({ page }) => {
    await openChat(page);
    await page.getByRole("button", { name: "Talk to Faris" }).focus();
    await page.keyboard.down("Space");
    await expect(page.getByText("Release to finish")).toBeVisible();
    await page.waitForTimeout(1200);
    await page.keyboard.up("Space");
    await expect(question(page)).toHaveValue("Does a W affect my GPA?");
  });

  test("Escape throws the recording away", async ({ page }) => {
    await openChat(page);
    await page.getByRole("button", { name: "Talk to Faris" }).click();
    await page.waitForTimeout(800);
    await page.keyboard.press("Escape");
    await expect(page.getByRole("button", { name: "Talk to Faris" })).toBeVisible();
    await expect(question(page)).toHaveValue("");
  });

  test("Listen asks for speech in the language of the answer, without source numbers", async ({ page }) => {
    await openChat(page);
    await ask(page, "هل تؤثر علامة W على معدلي؟");
    const sent = page.waitForRequest("**/api/v1/speech/synthesize");
    await page.getByRole("button", { name: "Listen" }).click();
    const body = (await sent).postDataJSON();
    expect(body.language).toBe("ar");
    expect(body.text).not.toContain("[");
  });

  test("without a speech provider the browser reads, and the server is asked only once", async ({ page }) => {
    let asked = 0;
    await page.route("**/api/v1/speech/**", (route) => {
      if (route.request().url().endsWith("/synthesize")) asked++;
      return route.fulfill({ status: 503, json: { detail: "No speech provider is set up" } });
    });
    await page.addInitScript(() => {
      window.speechSynthesis.getVoices = () => [];
    });
    await openChat(page);
    await ask(page, "who is faris");
    for (let count = 0; count < 2; count++) {
      await page.getByRole("button", { name: "Listen" }).click();
      await expect(page.getByRole("button", { name: "Loading…" })).toBeVisible();
      await expect(page.getByRole("button", { name: "Listen" })).toBeVisible();
      await expect(page.getByRole("status").filter({ hasText: "Voice is not available" })).toBeVisible();
    }
    expect(asked).toBe(1);

    await page.getByRole("button", { name: "Talk to Faris" }).click();
    await page.waitForTimeout(1200);
    await page.getByRole("button", { name: "Finish" }).click();
    await expect(page.getByRole("status").filter({ hasText: "The microphone is not set up yet" })).toBeVisible();
  });
});

test.describe("account", () => {
  test("the profile needs consent once, and can be deleted", async ({ page }) => {
    await openChat(page);
    await signIn(page);
    await page.getByRole("button", { name: "My profile" }).click();
    await page.getByRole("button", { name: "Add my details" }).click();
    await page.getByLabel("Major").selectOption("computer_science");
    await page.getByRole("button", { name: "Save profile" }).click();
    await expect(page.getByText("Select the box to agree before you save.")).toBeVisible();

    const sent = page.waitForRequest((request) => request.method() === "PUT");
    await page.getByRole("checkbox").check();
    await page.getByRole("button", { name: "Save profile" }).click();
    expect((await sent).postDataJSON()).toEqual({
      nationality: null,
      residency: null,
      major: "computer_science",
      year: null,
      is_commuter: null,
      preferred_language: null,
      consent: true,
    });
    await expect(page.getByText(/^You agreed to save this on/)).toBeVisible();

    await page.getByRole("button", { name: "Edit profile" }).click();
    await expect(page.getByRole("checkbox")).toHaveCount(0);
    await page.getByRole("button", { name: "Cancel" }).click();

    await page.getByRole("button", { name: "Delete profile" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Delete profile" }).click();
    await expect(page.getByText("You have not added any details yet.")).toBeVisible();
  });

  test("a saved chat opens without rating buttons", async ({ page }) => {
    await openChat(page);
    await signIn(page);
    await page.getByRole("button", { name: "Chats" }).click();
    const loaded = page.waitForResponse("**/api/v1/me/conversations/*");
    await page.getByRole("button", { name: "When is the last day to withdraw from a course?" }).click();
    expect((await loaded).ok()).toBe(true);
    await expect(page.getByRole("heading", { name: "Sunday, 28 March 2027" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Copy" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Helpful", exact: true })).toHaveCount(0);
  });
});

test.describe("languages", () => {
  test("Arabic is right to left, uses Arabic numerals and is remembered", async ({ page }) => {
    await openChat(page);
    await page.getByRole("button", { name: "العربية" }).click();
    await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
    await page.getByRole("button", { name: "متى تنتهي فترة الحذف والإضافة؟" }).click();
    await expect(page.getByRole("heading", { name: "الخميس ٢٨ يناير ٢٠٢٧" })).toBeVisible();
    await page.reload();
    await expect(page.locator("html")).toHaveAttribute("lang", "ar");
  });

  test("the answer follows the language of the question, not of the interface", async ({ page }) => {
    await openChat(page);
    await ask(page, "متى آخر يوم أسوي withdraw؟");
    const heading = page.getByRole("heading", { name: "الأحد ٢٨ مارس ٢٠٢٧" });
    await expect(page.locator("section[dir=rtl]", { has: heading })).toBeVisible();
    await expect(page.locator("html")).toHaveAttribute("dir", "ltr");
  });

  test("an Arabic answer labels its passages as English sources", async ({ page }) => {
    await openChat(page);
    await ask(page, "هل تؤثر علامة W على معدلي؟");
    await expect(page.getByRole("link", { name: "دليل الطالب ٢٠٢٦-٢٠٢٧" })).toHaveAttribute("hreflang", "en");
    await expect(page.getByText("مصدر باللغة الإنجليزية")).toHaveCount(2);

    await ask(page, "Does a W affect my GPA?");
    // A streamed answer shows its sources once the text is written.
    await expect(page.getByRole("button", { name: "Copy" })).toHaveCount(2, { timeout: 15_000 });
    await expect(page.getByRole("link", { name: "Student Handbook 2026-2027" })).toBeVisible();
    await expect(page.getByText("English source")).toHaveCount(0);
  });

  test("switching the language keeps the chat", async ({ page }) => {
    await openChat(page);
    await ask(page, "Where is the Registrar?");
    await expect(page.getByRole("heading", { name: "Student Commons, first floor" })).toBeVisible();
    await page.getByRole("button", { name: "العربية" }).click();
    await expect(page.getByRole("heading", { name: "Student Commons, first floor" })).toBeVisible();
  });
});
