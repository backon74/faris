"""What Faris says about himself (design contract, Section 6, step 1).

A greeting, a thank you and "who are you?" are not questions about AUBH, so
there is nothing to search and no office to refer to. These replies are
written by the team, not by the language model. The Arabic is checked by a
team member, like the facts.
"""

from app.pipeline.types import AnswerLanguage

REPLIES: dict[str, dict[AnswerLanguage, str]] = {
    "about_faris": {
        "en": (
            "I’m **Faris**, the AI assistant for AUBH students.\n\n"
            "Ask me in English or Arabic, and I’ll look it up in AUBH’s own documents. I can help with:\n\n"
            "- **Your major**: required courses, electives and what each course needs first\n"
            "- **Dates and rules**: add/drop, final exams, attendance and GPA\n"
            "- **Money**: tuition, installments and scholarships\n"
            "- **Getting in and settling in**: admissions, the library, advising and campus life\n\n"
            "I can make mistakes, so check the source under my answer before you decide anything important."
        ),
        "ar": (
            "أنا **فارس**، مساعد الذكاء الاصطناعي لطلبة الجامعة الأمريكية بالبحرين.\n\n"
            "اسألني بالعربية أو الإنجليزية، وسأبحث عن الإجابة في وثائق الجامعة نفسها. أستطيع مساعدتك في:\n\n"
            "- **تخصصك**: المقررات المطلوبة والمقررات الاختيارية وما يلزم قبل كل مقرر\n"
            "- **المواعيد والقواعد**: الحذف والإضافة والاختبارات النهائية والحضور والمعدل\n"
            "- **الرسوم**: الرسوم الدراسية والأقساط والمنح\n"
            "- **القبول والحياة الجامعية**: شروط القبول والمكتبة والإرشاد والحرم الجامعي\n\n"
            "قد أخطئ أحيانًا، فراجع المصدر أسفل إجابتي قبل أي قرار مهم."
        ),
    },
    "greeting": {
        "en": (
            "Hi, I’m **Faris**. Good to see you here. What’s on your mind?\n\n"
            "You can ask me about your courses and electives, deadlines, tuition or anything else at AUBH."
        ),
        "ar": (
            "أهلًا بك، أنا **فارس**. كيف أساعدك اليوم؟\n\n"
            "يمكنك أن تسألني عن مقرراتك والمواعيد والرسوم وكل ما يخص الجامعة."
        ),
    },
    "thanks": {
        "en": "Anytime. Come back whenever something else comes up.",
        "ar": "على الرحب والسعة. أنا هنا متى كان لديك سؤال آخر.",
    },
}
