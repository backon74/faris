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
            "Ask me in English or Arabic, and I’ll look for the answer in AUBH’s own documents. I can help with:\n\n"
            "- **Dates**: add/drop, withdrawal and final exams\n"
            "- **Money**: tuition and ways to pay\n"
            "- **Studies**: GPA rules, credits and programs\n"
            "- **The right office**: who to contact when you need a person\n\n"
            "I can make mistakes, so check the source under my answer before you decide anything important."
        ),
        "ar": (
            "أنا **فارس**، مساعد الذكاء الاصطناعي لطلبة الجامعة الأمريكية بالبحرين.\n\n"
            "اسألني بالعربية أو الإنجليزية، وسأبحث عن الإجابة في وثائق الجامعة نفسها. أستطيع مساعدتك في:\n\n"
            "- **المواعيد**: الحذف والإضافة والانسحاب والاختبارات النهائية\n"
            "- **الرسوم**: الرسوم الدراسية وطرق الدفع\n"
            "- **الدراسة**: المعدل والساعات المعتمدة والبرامج\n"
            "- **المكتب المناسب**: من تتواصل معه عندما تحتاج إلى موظف\n\n"
            "قد أخطئ أحيانًا، فراجع المصدر أسفل إجابتي قبل أي قرار مهم."
        ),
    },
    "greeting": {
        "en": (
            "Hi, I’m **Faris**. What would you like to know about AUBH?\n\n"
            "You can ask me about deadlines, tuition, GPA rules or who to contact."
        ),
        "ar": (
            "أهلًا، أنا **فارس**. ماذا تريد أن تعرف عن الجامعة؟\n\n"
            "يمكنك أن تسألني عن المواعيد أو الرسوم أو المعدل أو المكتب الذي تتواصل معه."
        ),
    },
    "thanks": {
        "en": "You’re welcome. I’m here whenever you have another question.",
        "ar": "على الرحب والسعة. أنا هنا متى كان لديك سؤال آخر.",
    },
}
