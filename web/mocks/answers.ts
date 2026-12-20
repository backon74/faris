import type { AnswerLanguage, ChatFinal, Followup, Referral, Source, UiLanguage } from "@shared/api";

// Answers of the mock backend. Every statement was checked on aubh.edu.bh on
// LAST_VERIFIED. The Arabic was written by the team.

type Text = Record<UiLanguage, string>;

interface MockAnswer {
  id: string;
  path: "fact" | "rag" | "followup" | "referral";
  matches: RegExp[];
  answer: Text;
  /** The short value of a fact, shown large on the fact card. */
  headline?: Text;
  sources?: (keyof typeof SOURCES)[];
  followup?: Record<UiLanguage, Followup>;
  referral?: Record<UiLanguage, Referral>;
}

const LAST_VERIFIED = "2026-12-19";
const SPRING: Text = { en: "Spring 2027", ar: "ربيع ٢٠٢٧" };

const program = (name: string, en: string, ar: string) => ({
  title: { en: `${en} program page`, ar: `صفحة برنامج ${ar}` },
  url: `https://aubh.edu.bh/rt-program/${name}/`,
});

const SOURCES = {
  calendar: {
    title: { en: "Undergraduate Academic Calendar", ar: "التقويم الأكاديمي لمرحلة البكالوريوس" },
    url: "https://aubh.edu.bh/undergraduate-academic-calendar/",
    term: SPRING,
  },
  handbook: {
    title: { en: "Student Handbook 2026-2027", ar: "دليل الطالب ٢٠٢٦-٢٠٢٧" },
    url: "https://aubh.edu.bh/wp-content/uploads/2024/07/Student-Handbook-2026-2027.pdf",
  },
  payment: {
    title: { en: "Methods of Payment", ar: "طرق الدفع" },
    url: "https://aubh.edu.bh/methods-of-payment/",
  },
  registrar: {
    title: { en: "Registrar’s Office", ar: "مكتب التسجيل" },
    url: "https://aubh.edu.bh/registrars-office/",
  },
  computerScience: program("bachelor-of-science-in-computer-science", "Computer Science", "علوم الحاسوب"),
  computerEngineering: program("bachelor-of-science-in-computer-engineering", "Computer Engineering", "هندسة الحاسوب"),
  finance: program("bachelor-of-business-administration-in-finance", "Finance", "المالية"),
  management: program("bachelor-of-business-administration-in-management", "Management", "الإدارة"),
} satisfies Record<string, { title: Text; url: string; term?: Text }>;

const office = (en: string, ar: string, form: string): Record<UiLanguage, Referral> => {
  const contact = {
    email: "admissions@aubh.edu.bh",
    phone: "+973 7799 9997",
    helpdesk_url: form,
  };
  return {
    en: { ...contact, office: en, location: "Building 1350, Road 4225, Block 942, Riffa" },
    ar: { ...contact, office: ar, location: "مبنى ١٣٥٠، طريق ٤٢٢٥، مجمع ٩٤٢، الرفاع" },
  };
};

const WHEN = /\bwhen\b|last day|deadline|\bdate\b|\bend\b|متى|آخر|اخر|موعد/i;
const CREDITS = /credits?|graduat|ساعة|ساعات|للتخرج|أتخرج|اتخرج/i;

const credits = (
  id: keyof typeof SOURCES,
  matches: RegExp,
  name: Text,
  count: Text,
): MockAnswer => ({
  id,
  path: "rag",
  matches: [matches],
  answer: {
    en: `${name.en} needs ${count.en} credits. [P1]\n\nYou also need a cumulative GPA of at least 2.00 out of 4.00 to graduate. [P1]`,
    ar: `يتطلب تخصص ${name.ar} ${count.ar} ساعة معتمدة. [P1]\n\nوتحتاج أيضًا إلى معدل تراكمي لا يقل عن ٢٫٠٠ من ٤٫٠٠ للتخرج. [P1]`,
  },
  sources: [id],
});

/** Replies to the follow-up question about the major. */
const creditAnswers: MockAnswer[] = [
  credits("computerScience", /computer science|\bcs\b|علوم الحاسوب|علوم الحاسب/i, { en: "Computer Science", ar: "علوم الحاسوب" }, { en: "127", ar: "١٢٧" }),
  credits("computerEngineering", /computer engineering|هندسة الحاسوب|هندسة الحاسب/i, { en: "Computer Engineering", ar: "هندسة الحاسوب" }, { en: "124", ar: "١٢٤" }),
  credits("finance", /finance|المالية|مالية/i, { en: "Finance", ar: "المالية" }, { en: "125", ar: "١٢٥" }),
  credits("management", /management|إدارة|ادارة|الإدارة/i, { en: "Management", ar: "الإدارة" }, { en: "125", ar: "١٢٥" }),
];

const anyMajor: MockAnswer = {
  id: "credits-general",
  path: "rag",
  matches: [],
  answer: {
    en: "It depends on your major. These are four examples:\n\n- Computer Science needs 127 credits. [P1]\n- Computer Engineering needs 124 credits. [P2]\n- Finance needs 125 credits. [P3]\n- Management needs 125 credits. [P4]\n\nIn all four you also need a cumulative GPA of at least 2.00 out of 4.00. [P1][P2][P3][P4]",
    ar: "يعتمد ذلك على تخصصك. هذه أربعة أمثلة:\n\n- علوم الحاسوب: ١٢٧ ساعة معتمدة. [P1]\n- هندسة الحاسوب: ١٢٤ ساعة معتمدة. [P2]\n- المالية: ١٢٥ ساعة معتمدة. [P3]\n- الإدارة: ١٢٥ ساعة معتمدة. [P4]\n\nوتحتاج في التخصصات الأربعة إلى معدل تراكمي لا يقل عن ٢٫٠٠ من ٤٫٠٠. [P1][P2][P3][P4]",
  },
  sources: ["computerScience", "computerEngineering", "finance", "management"],
};

const answers: MockAnswer[] = [
  {
    id: "withdraw",
    path: "fact",
    matches: [WHEN, /withdraw|[اأ]?نسح[اب]|سحب/i],
    headline: { en: "Sunday, 28 March 2027", ar: "الأحد ٢٨ مارس ٢٠٢٧" },
    answer: {
      en: "The last day to withdraw from a course in Spring 2027 is Sunday, 28 March 2027.",
      ar: "آخر يوم للانسحاب من مقرر في فصل ربيع ٢٠٢٧ هو الأحد ٢٨ مارس ٢٠٢٧.",
    },
    sources: ["calendar"],
  },
  {
    id: "add-drop",
    path: "fact",
    matches: [WHEN, /add\s*(\/|and|&|or)\s*drop|الحذف/i],
    headline: { en: "Thursday, 28 January 2027", ar: "الخميس ٢٨ يناير ٢٠٢٧" },
    answer: {
      en: "The last day to add or drop a course in Spring 2027 is Thursday, 28 January 2027.",
      ar: "آخر يوم لحذف المقررات أو إضافتها في فصل ربيع ٢٠٢٧ هو الخميس ٢٨ يناير ٢٠٢٧.",
    },
    sources: ["calendar"],
  },
  {
    id: "registrar",
    path: "fact",
    matches: [/registrar|(مكتب|قسم) التسجيل|المسجل/i],
    headline: { en: "Student Commons, first floor", ar: "مبنى Student Commons، الطابق الأول" },
    answer: {
      en: "The Registrar’s Office is on the first floor of the Student Commons. You can also write to registrar@aubh.edu.bh.",
      ar: "يقع مكتب التسجيل في الطابق الأول من مبنى Student Commons. ويمكنك أيضًا الكتابة إلى registrar@aubh.edu.bh.",
    },
    sources: ["registrar"],
  },
  {
    id: "w-grade",
    path: "rag",
    matches: [/gpa|معدل/i, /withdraw|\bw\b|نسح|سحب/i],
    answer: {
      en: "No. A W shows on your transcript, but it has no impact on your GPA. [P1]\n\nYou still pay the tuition and fees of the course. If you take it again later, you pay for it again. [P1]\n\nThe last day to withdraw in Spring 2027 is 28 March 2027. [P2]",
      ar: "لا. تظهر علامة W في كشف درجاتك، لكنها لا تؤثر على معدلك. [P1]\n\nتبقى ملزمًا بدفع رسوم المقرر. وإذا سجلت فيه مرة أخرى لاحقًا، تدفع رسومه من جديد. [P1]\n\nآخر يوم للانسحاب في فصل ربيع ٢٠٢٧ هو ٢٨ مارس ٢٠٢٧. [P2]",
    },
    sources: ["handbook", "calendar"],
  },
  {
    id: "payment",
    path: "rag",
    matches: [/\bpay|tuition|\bfees?\b|أدفع|ادفع|دفع|الرسوم/i],
    answer: {
      en: "Pay in the **Student Portal** with any major debit or credit card. [P1]\n\n- **Fawateer**: in your bank’s app or BenefitPay, choose Education, then American University of Bahrain. [P1]\n- **Payment link**: ask the Finance Department for one. [P1]\n- **Bank transfer**: send the proof of payment to the Finance Department. [P1]\n- **Card or cash**: by card on campus, or a cash deposit at any Khaleeji Bank branch. [P1]\n\nAlways include your **student ID** and **full name**, or the payment may reach your account late. [P1]",
      ar: "ادفع عبر **بوابة الطالب** بأي بطاقة خصم أو ائتمان رئيسية. [P1]\n\n- **فواتير**: في تطبيق مصرفك أو بنفت بي، اختر التعليم ثم الجامعة الأمريكية بالبحرين. [P1]\n- **رابط دفع**: اطلبه من قسم المالية. [P1]\n- **تحويل مصرفي**: أرسل إثبات الدفع إلى قسم المالية. [P1]\n- **بطاقة أو نقدًا**: بالبطاقة في الحرم الجامعي، أو بإيداع نقدي في أي فرع لمصرف Khaleeji Bank. [P1]\n\nاكتب دائمًا **رقمك الجامعي** و**اسمك الكامل**، وإلا فقد يتأخر وصول المبلغ إلى حسابك. [P1]",
    },
    sources: ["payment"],
  },
  {
    id: "credits",
    path: "followup",
    matches: [CREDITS],
    answer: {
      en: "Each major needs a different number of credits.",
      ar: "يختلف عدد الساعات المعتمدة من تخصص إلى آخر.",
    },
    followup: {
      en: { question: "What is your major?", field: "major" },
      ar: { question: "ما تخصصك؟", field: "major" },
    },
  },
  {
    id: "visa",
    path: "referral",
    matches: [/visa|immigration|تأشيرة|التأشيرة|فيزا/i],
    answer: {
      en: "I can’t answer visa questions, because a wrong answer could cause you problems. The Admissions Office can help.",
      ar: "لا أستطيع الإجابة عن أسئلة التأشيرات، لأن الإجابة الخاطئة قد تسبب لك مشكلة. يمكن لمكتب القبول مساعدتك.",
    },
    referral: office("Admissions Office", "مكتب القبول", "https://support.aubh.edu.bh/support/form/admissions"),
  },
];

// The same texts as backend/app/pipeline/replies.py.
const aboutFaris: MockAnswer = {
  id: "about-faris",
  path: "fact",
  matches: [/who (are you|is faris)|what can you (do|help)|من أنت|من انت|من هو فارس|منو (أنت|انت|فارس)/i],
  answer: {
    en: "I’m **Faris**, the AI assistant for AUBH students.\n\nAsk me in English or Arabic, and I’ll look it up in AUBH’s own documents. I can help with:\n\n- **Your major**: required courses, electives and what each course needs first\n- **Dates and rules**: add/drop, final exams, attendance and GPA\n- **Money**: tuition, installments and scholarships\n- **Getting in and settling in**: admissions, the library, advising and campus life\n\nI can make mistakes, so check the source under my answer before you decide anything important.",
    ar: "أنا **فارس**، مساعد الذكاء الاصطناعي لطلبة الجامعة الأمريكية بالبحرين.\n\nاسألني بالعربية أو الإنجليزية، وسأبحث عن الإجابة في وثائق الجامعة نفسها. أستطيع مساعدتك في:\n\n- **تخصصك**: المقررات المطلوبة والمقررات الاختيارية وما يلزم قبل كل مقرر\n- **المواعيد والقواعد**: الحذف والإضافة والاختبارات النهائية والحضور والمعدل\n- **الرسوم**: الرسوم الدراسية والأقساط والمنح\n- **القبول والحياة الجامعية**: شروط القبول والمكتبة والإرشاد والحرم الجامعي\n\nقد أخطئ أحيانًا، فراجع المصدر أسفل إجابتي قبل أي قرار مهم.",
  },
};
answers.push(aboutFaris);

const unknown: MockAnswer = {
  id: "unknown",
  path: "referral",
  matches: [],
  answer: {
    en: "I don’t have a verified answer to this yet, so I won’t guess. AUBH can point you to the right office.",
    ar: "لا أملك إجابة موثّقة عن هذا السؤال بعد، ولن أخمّن. يمكن للجامعة توجيهك إلى المكتب المناسب.",
  },
  referral: office("AUBH main contact", "التواصل العام مع الجامعة", "https://aubh.edu.bh/student-gateway/"),
};

/** lastAnswer is what Faris said before this question, if anything. */
export function findAnswer(question: string, lastAnswer = ""): MockAnswer {
  const matches = (item: MockAnswer) => item.matches.every((pattern) => pattern.test(question));
  if (/What is your major\?|ما تخصصك؟/.test(lastAnswer)) {
    return creditAnswers.find(matches) ?? answers.find(matches) ?? anyMajor;
  }
  // A question that already names the major needs no follow-up.
  if (CREDITS.test(question)) {
    const known = creditAnswers.find(matches);
    if (known) return known;
  }
  return answers.find(matches) ?? unknown;
}

export const answerById = (id: string) => answers.find((item) => item.id === id) ?? unknown;

export function detectLanguage(question: string): AnswerLanguage {
  const arabic = /[\u0600-\u06FF]/.test(question);
  // One Latin letter, as in "علامة W", does not make a question mixed.
  const latin = /[a-z]{2,}/i.test(question);
  if (arabic) return latin ? "mixed" : "ar";
  return "en";
}

/** A fixed id, so a saved chat shows the same sources as a live one. */
const mockId = (kind: Source["kind"], index: number) =>
  `00000000-0000-4000-${kind === "fact" ? "9" : "8"}000-${String(index + 1).padStart(12, "0")}`;

const sourceKeys = Object.keys(SOURCES);

export function sourcesOf(item: MockAnswer, language: UiLanguage): Source[] {
  return (item.sources ?? []).map((key, index) => {
    const source: { title: Text; url: string; term?: Text } = SOURCES[key];
    const fact = item.path === "fact";
    return {
      ref: fact ? null : `P${index + 1}`,
      kind: fact ? "fact" : "passage",
      id: fact ? mockId("fact", answers.indexOf(item)) : mockId("passage", sourceKeys.indexOf(key)),
      title: source.title[language],
      url: source.url,
      last_verified: LAST_VERIFIED,
      term: source.term?.[language] ?? null,
    };
  });
}

export function toFinal(
  item: MockAnswer,
  language: AnswerLanguage,
  logId: string,
  conversationId: string | null,
): ChatFinal {
  const answerIn: UiLanguage = language === "en" ? "en" : "ar";
  return {
    log_id: logId,
    conversation_id: conversationId,
    path: item.path,
    language,
    answer: item.answer[answerIn],
    headline: item.headline?.[answerIn] ?? null,
    sources: sourcesOf(item, answerIn),
    followup: item.followup?.[answerIn] ?? null,
    referral: item.referral?.[answerIn] ?? null,
    mascot_state: item.path === "fact" || item.path === "rag" ? "answering" : "unsure",
  };
}
