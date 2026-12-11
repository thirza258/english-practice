"""Original IELTS-style Listening content.

All scripts, questions and answer keys here are independently authored for
English Practice. They are IELTS-*style* practice material, not official IELTS
papers. The transcript is stored server-side and is only released to the
learner after the section has been submitted.
"""

from __future__ import annotations


def choice(number: int, prompt: str, options: list[str], correct: str, explanation: str, *, skill_tag: str, difficulty: str = "intermediate", metadata: dict | None = None) -> dict:
    labels = "ABCDEFGH"
    return {
        "number": number,
        "type": "multiple_choice",
        "prompt": prompt,
        "options": [
            {"label": labels[index], "text": option} for index, option in enumerate(options)
        ],
        "answer": {"kind": "choice", "value": correct},
        "explanation": explanation,
        "skill_tag": skill_tag,
        "difficulty": difficulty,
        "metadata": metadata or {},
    }


def select(number: int, prompt: str, options: list[dict], correct: str, explanation: str, *, skill_tag: str, question_type: str = "matching", difficulty: str = "intermediate") -> dict:
    return {
        "number": number,
        "type": question_type,
        "prompt": prompt,
        "options": options,
        "answer": {"kind": "choice", "value": correct},
        "explanation": explanation,
        "skill_tag": skill_tag,
        "difficulty": difficulty,
        "metadata": {},
    }


def text_q(number: int, prompt: str, accept: list[str], explanation: str, *, skill_tag: str, question_type: str = "form_completion", word_limit: int = 2, difficulty: str = "intermediate", metadata: dict | None = None) -> dict:
    return {
        "number": number,
        "type": question_type,
        "prompt": prompt,
        "options": [],
        "answer": {
            "kind": "text",
            "accept": accept,
            "word_limit": word_limit,
        },
        "explanation": explanation,
        "skill_tag": skill_tag,
        "difficulty": difficulty,
        "word_limit": word_limit,
        "metadata": metadata or {},
    }


PART_1_SCRIPT = [
    ("Agent", "Good morning, Riverside Cycle Hire. How can I help you?"),
    ("Daniel", "Hello. I'd like to hire a bicycle for a few days, please."),
    ("Agent", "Certainly. Could I take your name first?"),
    ("Daniel", "Yes, it's Daniel Whitfield. That's W-H-I-T-F-I-E-L-D."),
    ("Agent", "Thank you. And what is your address?"),
    ("Daniel", "It's 24 Ashford Road, Bristol."),
    ("Agent", "And the postcode?"),
    ("Daniel", "B-S-7, 2-Q-T."),
    ("Agent", "Could I have a telephone number as well?"),
    ("Daniel", "Of course. It's oh-seven-seven-six-three, four-eight-two-nine-one-five."),
    ("Agent", "Thank you. Now, what kind of bicycle would you like? We have city bikes, mountain bikes and touring bikes."),
    ("Daniel", "I'll be travelling along the canal path and some country lanes, so I think a touring bike would suit me best."),
    ("Agent", "Good choice. How long will you need it for?"),
    ("Daniel", "Five days, starting on Friday."),
    ("Agent", "That's the fourteenth of July, then?"),
    ("Daniel", "Yes, that's right."),
    ("Agent", "The hire is eighteen pounds a day, so that comes to ninety pounds. We also ask for a deposit of thirty pounds."),
    ("Daniel", "That's fine. Is a helmet included?"),
    ("Agent", "Yes, a helmet and a lock are included free of charge."),
    ("Daniel", "Great. Can I pay in cash?"),
    ("Agent", "We prefer card payment, actually. We accept debit or credit cards."),
    ("Daniel", "All right, I'll pay by credit card."),
    ("Agent", "Perfect. Please collect the bicycle from our riverside desk at nine o'clock on Friday."),
]

PART_2_SCRIPT = [
    ("Priya", "Hello, and welcome to Hilltop Leisure Centre. I'm Priya, the centre manager, and I'm delighted to tell you about our open day."),
    ("Priya", "The most exciting news is that we have opened a rooftop climbing wall this year. It is the first of its kind in the area, and it has routes for complete beginners as well as experienced climbers."),
    ("Priya", "Today is mainly for families with children, so there are activities for every age. You do not need to be a member to take part."),
    ("Priya", "If you would like to try one of our classes, please book a place at reception rather than online. The online booking system is being updated this week."),
    ("Priya", "Parking has changed since your last visit. The main car park is now for permit holders, but we have opened an overflow car park behind the library, and it is free today."),
    ("Priya", "The café is closed until next month while it is being refurbished, but a pop-up kiosk in the main hall is selling drinks and snacks."),
    ("Priya", "The studio is hosting a taster dance class at eleven o'clock, and the crèche is available for children aged three to ten while their parents use the classes."),
    ("Priya", "If you cycle here, bicycle storage is available, but you will need to bring your own lock."),
    ("Priya", "Finally, anyone who joins as a member today will receive a twenty per cent discount on their first year. We hope you enjoy your visit."),
]

PART_3_SCRIPT = [
    ("Dr Lewis", "Good afternoon, Anya and Tom. Let's review your project on reducing food waste in the campus cafés."),
    ("Anya", "We've decided to focus on the three cafés in the main building. We began by reading the university's waste reports."),
    ("Tom", "But the reports didn't explain why food was being thrown away, so we carried out interviews with the café staff."),
    ("Dr Lewis", "Good. Interviews should give you richer detail. Have you set a target?"),
    ("Anya", "Yes. We want to reduce waste by twenty per cent by the end of the project."),
    ("Tom", "Our survey of two hundred students showed that most waste comes from bread. Students often buy a sandwich and then leave the bread they don't eat."),
    ("Dr Lewis", "Interesting. What will you change in the cafés?"),
    ("Anya", "We're going to ask the cafés to offer smaller plates and smaller portions at lunchtime, so students can choose how much they take."),
    ("Tom", "We'll run the trial for three weeks, starting after the Easter break."),
    ("Dr Lewis", "And how will you measure whether it works?"),
    ("Anya", "The café staff already weigh their waste every day. We'll also take photographs of the bins at the end of each week so we can compare the amount."),
    ("Dr Lewis", "That sounds practical. What do you think will be the hardest part?"),
    ("Anya", "Changing student behaviour. The café managers are supportive, and collecting the data is straightforward, but students may simply ignore the new portions."),
    ("Tom", "We'll present our findings to the café managers first, and then to the university council if they want us to."),
    ("Dr Lewis", "Good. My advice is to narrow your research question before you begin. You are trying to do too much at once, and a focused question will make your conclusions stronger."),
    ("Anya", "That's helpful. We'll rewrite the question this week."),
    ("Dr Lewis", "And remember that the project is due at the end of April, not the end of March. You have an extra month."),
    ("Tom", "We'll use the time to read a few more studies before we start the trial."),
]

PART_4_SCRIPT = [
    ("Lecturer", "In today's lecture I want to look at how cities can support wild pollinators. Bees and other insects are essential for many food crops, yet their numbers have fallen in many parts of the world."),
    ("Lecturer", "The good news is that even small urban gardens can make a difference. The first step is to choose a sunny site. Most pollinators need warmth, and a shaded garden will attract far fewer insects."),
    ("Lecturer", "Second, plant flowers in clusters rather than as single plants. A large patch of one flower is much easier for a bee to find than several isolated flowers of different kinds."),
    ("Lecturer", "Third, leave some areas of bare ground. Many wild bees nest in the soil, and they cannot do so if every surface is covered with paving or grass."),
    ("Lecturer", "Finally, avoid using pesticides. Even products described as harmless can affect insects, and a garden without pesticides will support a much wider range of species."),
    ("Lecturer", "Now I'd like to mention three researchers whose work has changed how planners think about cities. Dr Salma Haddad compared bee diversity in urban meadows and in ordinary parks. She found that meadows supported significantly more bee species, even when the parks were larger."),
    ("Lecturer", "Professor Ken Liu studied green roofs. His research showed that green roofs can act as stepping stones, allowing bees to move between isolated habitats across a city."),
    ("Lecturer", "And Dr Marta Silva looked at public attitudes. She discovered that residents who lived beside wildflower lawns were more positive about them than residents beside closely mown grass, and that their attitudes often changed after they learned about pollinators."),
    ("Lecturer", "One worrying finding from a recent European survey is that thirty per cent of wild bee species have declined in the last twenty years. The loss is not limited to farmland; cities have lost species too."),
    ("Lecturer", "It is not only bees that pollinate. Hoverflies are also important, and they are often overlooked because they do not sting. Gardeners can encourage them by planting open, shallow flowers."),
    ("Lecturer", "Before you leave, let me repeat one simple message. When you tidy your garden in autumn, leave some dead stems in place. Insects shelter inside them through the winter, and removing every stem destroys that shelter."),
    ("Lecturer", "Next week we will look at how schools can create pollinator gardens, and I will give you a short reading list."),
]


def listening_section() -> dict:
    form_fields = [
        {"label": "Surname", "question": 1},
        {"label": "Address", "question": 2},
        {"label": "Postcode", "question": 3},
        {"label": "Telephone", "question": 4},
        {"label": "Bicycle type", "question": 5},
        {"label": "Number of days", "question": 6},
        {"label": "Collection date", "question": 7},
        {"label": "Deposit", "question": 8},
        {"label": "Helmet", "question": 9},
        {"label": "Payment method", "question": 10},
    ]
    facility_options = [
        {"label": "A", "text": "Climbing wall"},
        {"label": "B", "text": "Café"},
        {"label": "C", "text": "Studio"},
        {"label": "D", "text": "Crèche"},
        {"label": "E", "text": "Sports hall"},
        {"label": "F", "text": "Bicycle storage"},
    ]
    researcher_options = [
        {"label": "A", "text": "Dr Salma Haddad"},
        {"label": "B", "text": "Professor Ken Liu"},
        {"label": "C", "text": "Dr Marta Silva"},
    ]

    groups = [
        {
            "title": "Part 1",
            "instructions": "Complete the form below. Write ONE WORD AND/OR A NUMBER for each answer.",
            "question_type": "form_completion",
            "skill_tag": "listening_section_1",
            "difficulty": "beginner",
            "content": {
                "part": 1,
                "transcript": " ".join(text for _, text in PART_1_SCRIPT),
                "audio": {
                    "voice": "en-GB",
                    "rate": 0.95,
                    "segments": [{"speaker": speaker, "text": text} for speaker, text in PART_1_SCRIPT],
                },
                "layout": {"kind": "form", "title": "Riverside Cycle Hire - Booking form", "fields": form_fields},
            },
            "questions": [
                text_q(1, "Surname: ______", ["whitfield"], "The caller spells his surname: W-H-I-T-F-I-E-L-D.", skill_tag="listening_form_completion", difficulty="beginner", metadata={"field": "Surname"}),
                text_q(2, "Address: ______", ["24 ashford road", "twenty four ashford road"], "He gives his address as 24 Ashford Road, Bristol.", skill_tag="listening_form_completion", word_limit=3, difficulty="beginner", metadata={"field": "Address"}),
                text_q(3, "Postcode: ______", ["bs7 2qt", "bs72qt"], "The postcode is spelled B-S-7, 2-Q-T.", skill_tag="listening_form_completion", difficulty="beginner", metadata={"field": "Postcode"}),
                text_q(4, "Telephone: ______", ["07763 482915", "07763482915"], "The number is oh-seven-seven-six-three, four-eight-two-nine-one-five.", skill_tag="listening_form_completion", difficulty="beginner", metadata={"field": "Telephone"}),
                text_q(5, "Bicycle type: ______", ["touring", "touring bike"], "He chooses a touring bike for the canal path and country lanes.", skill_tag="listening_form_completion", difficulty="beginner", metadata={"field": "Bicycle type"}),
                text_q(6, "Number of days: ______", ["five", "5"], "He needs the bicycle for five days.", skill_tag="listening_form_completion", difficulty="beginner", metadata={"field": "Number of days"}),
                text_q(7, "Collection date: ______", ["14 july", "14th july", "july 14", "july 14th", "fourteenth of july"], "He collects it on Friday the fourteenth of July.", skill_tag="listening_form_completion", word_limit=3, difficulty="beginner", metadata={"field": "Collection date"}),
                text_q(8, "Deposit: ______", ["30", "30 pounds", "thirty pounds", "£30"], "The deposit is thirty pounds.", skill_tag="listening_form_completion", difficulty="beginner", metadata={"field": "Deposit"}),
                text_q(9, "Helmet: ______", ["free", "included", "free of charge", "no charge"], "The helmet and lock are included free of charge.", skill_tag="listening_form_completion", word_limit=3, difficulty="beginner", metadata={"field": "Helmet"}),
                text_q(10, "Payment method: ______", ["credit card", "card", "credit"], "He decides to pay by credit card.", skill_tag="listening_form_completion", difficulty="beginner", metadata={"field": "Payment method"}),
            ],
        },
        {
            "title": "Part 2",
            "instructions": "Questions 11-15: Choose the correct letter, A, B or C. Questions 16-20: Which facility does each statement describe? Choose the correct letter, A-F.",
            "question_type": "multiple_choice",
            "skill_tag": "listening_section_2",
            "difficulty": "intermediate",
            "content": {
                "part": 2,
                "transcript": " ".join(text for _, text in PART_2_SCRIPT),
                "audio": {
                    "voice": "en-GB",
                    "rate": 0.96,
                    "segments": [{"speaker": speaker, "text": text} for speaker, text in PART_2_SCRIPT],
                },
                "options": facility_options,
                "layout": {"kind": "note", "title": "Hilltop Leisure Centre open day"},
            },
            "questions": [
                choice(11, "What is new at the leisure centre this year?", ["A rooftop climbing wall", "An outdoor swimming pool", "A larger exercise studio"], "A", "Priya says the rooftop climbing wall has opened this year.", skill_tag="listening_multiple_choice", difficulty="beginner"),
                choice(12, "Who is the open day mainly for?", ["Families with children", "Professional athletes", "Local school groups"], "A", "She says today is mainly for families with children.", skill_tag="listening_multiple_choice", difficulty="beginner"),
                choice(13, "How can visitors book a class today?", ["At reception", "On the website", "By telephone later"], "A", "Visitors should book at reception because the online system is being updated.", skill_tag="listening_multiple_choice", difficulty="intermediate"),
                choice(14, "What has changed about parking?", ["Drivers must now pay", "An overflow car park has opened", "The main car park has closed"], "B", "An overflow car park behind the library is now open and free today.", skill_tag="listening_multiple_choice", difficulty="intermediate"),
                choice(15, "What do people receive if they join today?", ["A free towel", "A 20 per cent discount", "An extra month of membership"], "B", "New members receive a twenty per cent discount on their first year.", skill_tag="listening_multiple_choice", difficulty="intermediate"),
                select(16, "You need to bring your own lock to use this.", facility_options, "F", "Bicycle storage is available, but visitors must bring their own lock.", skill_tag="listening_matching"),
                select(17, "This is closed until next month.", facility_options, "B", "The café is closed until next month for refurbishment.", skill_tag="listening_matching"),
                select(18, "This looks after children while their parents exercise.", facility_options, "D", "The crèche cares for children aged three to ten during classes.", skill_tag="listening_matching"),
                select(19, "This hosts the taster dance class.", facility_options, "C", "The studio is hosting a taster dance class at eleven o'clock.", skill_tag="listening_matching"),
                select(20, "This has routes designed for complete beginners.", facility_options, "A", "The climbing wall has routes for complete beginners.", skill_tag="listening_matching"),
            ],
        },
        {
            "title": "Part 3",
            "instructions": "Questions 21-26: Complete the notes below. Write ONE WORD AND/OR A NUMBER for each answer. Questions 27-30: Choose the correct letter, A, B or C.",
            "question_type": "note_completion",
            "skill_tag": "listening_section_3",
            "difficulty": "advanced",
            "content": {
                "part": 3,
                "transcript": " ".join(text for _, text in PART_3_SCRIPT),
                "audio": {
                    "voice": "en-GB",
                    "rate": 0.98,
                    "segments": [{"speaker": speaker, "text": text} for speaker, text in PART_3_SCRIPT],
                },
                "layout": {
                    "kind": "notes",
                    "title": "Student project: Reducing food waste in campus cafés",
                    "sections": [
                        {"heading": "Project focus", "lines": ["Three cafés in the main building", "Research method: (21) ______ with café staff"]},
                        {"heading": "Target", "lines": ["Reduce waste by (22) ______ per cent"]},
                        {"heading": "Survey finding", "lines": ["Most waste comes from (23) ______"]},
                        {"heading": "Changes", "lines": ["Offer (24) ______ plates at lunchtime", "Trial length: (25) ______ weeks"]},
                        {"heading": "Measuring results", "lines": ["Weigh waste daily", "Take (26) ______ of the bins each week"]},
                    ],
                },
            },
            "questions": [
                text_q(21, "Research method: ______ with café staff", ["interviews"], "Tom says they carried out interviews with the café staff.", skill_tag="listening_note_completion", question_type="note_completion", difficulty="intermediate"),
                text_q(22, "Reduce waste by ______ per cent", ["20", "twenty"], "The target is a twenty per cent reduction.", skill_tag="listening_note_completion", question_type="note_completion", difficulty="intermediate"),
                text_q(23, "Most waste comes from ______", ["bread"], "The survey showed that most waste comes from bread.", skill_tag="listening_note_completion", question_type="note_completion", difficulty="intermediate"),
                text_q(24, "Offer ______ plates at lunchtime", ["smaller", "small"], "They plan to offer smaller plates and smaller portions.", skill_tag="listening_note_completion", question_type="note_completion", difficulty="intermediate"),
                text_q(25, "Trial length: ______ weeks", ["three", "3"], "The trial will run for three weeks.", skill_tag="listening_note_completion", question_type="note_completion", difficulty="intermediate"),
                text_q(26, "Take ______ of the bins each week", ["photographs", "photos"], "They will take photographs of the bins each week.", skill_tag="listening_note_completion", question_type="note_completion", difficulty="intermediate"),
                choice(27, "What does Anya think will be the hardest part of the project?", ["Changing student behaviour", "Getting management support", "Collecting enough data"], "A", "Anya says changing student behaviour will be hardest; managers are supportive and data collection is straightforward.", skill_tag="listening_multiple_choice", difficulty="advanced"),
                choice(28, "Who will the students present their findings to first?", ["The university council", "The café managers", "Other students"], "B", "Tom says they will present to the café managers first.", skill_tag="listening_multiple_choice", difficulty="advanced"),
                choice(29, "What does Dr Lewis advise the students to do first?", ["Narrow their research question", "Read more studies", "Interview more customers"], "A", "Dr Lewis advises them to narrow their research question before they begin.", skill_tag="listening_multiple_choice", difficulty="advanced"),
                choice(30, "When is the project now due?", ["The end of March", "The end of April", "The end of May"], "B", "Dr Lewis says the project is due at the end of April, not March.", skill_tag="listening_multiple_choice", difficulty="advanced"),
            ],
        },
        {
            "title": "Part 4",
            "instructions": "Questions 31-34: Complete the flow-chart below. Write ONE WORD ONLY for each answer. Questions 35-37: Match each statement with the correct researcher, A, B or C. Questions 38-40: Answer the questions below. Write NO MORE THAN TWO WORDS AND/OR A NUMBER for each answer.",
            "question_type": "flow_chart_completion",
            "skill_tag": "listening_section_4",
            "difficulty": "advanced",
            "content": {
                "part": 4,
                "transcript": " ".join(text for _, text in PART_4_SCRIPT),
                "audio": {
                    "voice": "en-GB",
                    "rate": 1.0,
                    "segments": [{"speaker": speaker, "text": text} for speaker, text in PART_4_SCRIPT],
                },
                "options": researcher_options,
                "layout": {
                    "kind": "flow_chart",
                    "title": "Creating a pollinator-friendly city garden",
                    "steps": [
                        "Choose a (31) ______ site",
                        "Plant flowers in (32) ______, not as single plants",
                        "Leave areas of (33) ______ ground for nesting",
                        "Avoid using (34) ______",
                    ],
                },
            },
            "questions": [
                text_q(31, "Choose a ______ site", ["sunny", "warm"], "The lecturer says the first step is to choose a sunny site.", skill_tag="listening_flow_chart", question_type="flow_chart_completion", word_limit=1),
                text_q(32, "Plant flowers in ______, not as single plants", ["clusters", "clusters.", "groups"], "Flowers should be planted in clusters rather than as single plants.", skill_tag="listening_flow_chart", question_type="flow_chart_completion", word_limit=1),
                text_q(33, "Leave areas of ______ ground for nesting", ["bare", "open"], "Wild bees nest in bare ground, so some areas should be left uncovered.", skill_tag="listening_flow_chart", question_type="flow_chart_completion", word_limit=1),
                text_q(34, "Avoid using ______", ["pesticides"], "The lecturer advises avoiding pesticides entirely.", skill_tag="listening_flow_chart", question_type="flow_chart_completion", word_limit=1),
                select(35, "found that green roofs help bees move between habitats", researcher_options, "B", "Professor Ken Liu's research showed green roofs act as stepping stones between habitats.", skill_tag="listening_matching_features"),
                select(36, "showed that wildflower lawns can change residents' attitudes", researcher_options, "C", "Dr Marta Silva studied public attitudes to wildflower lawns.", skill_tag="listening_matching_features"),
                select(37, "compared bee diversity in meadows and parks", researcher_options, "A", "Dr Salma Haddad compared bee diversity in urban meadows and ordinary parks.", skill_tag="listening_matching_features"),
                text_q(38, "What percentage of wild bee species have declined in the last twenty years?", ["30", "thirty", "30 per cent", "30%"], "The lecture states that thirty per cent of wild bee species have declined.", skill_tag="listening_short_answer", question_type="short_answer", word_limit=3),
                text_q(39, "Which insect group is mentioned as a pollinator besides bees?", ["hoverflies", "hover flies"], "Hoverflies are also important pollinators and are often overlooked.", skill_tag="listening_short_answer", question_type="short_answer", word_limit=2),
                text_q(40, "What should gardeners leave in place over winter?", ["dead stems", "stems"], "Gardeners should leave dead stems in place because insects shelter inside them.", skill_tag="listening_short_answer", question_type="short_answer", word_limit=2),
            ],
        },
    ]

    return {
        "key": "listening",
        "skill": "listening",
        "title": "Listening",
        "duration_minutes": 30,
        "instructions": (
            "You will hear four recordings. Answer all 40 questions. Each recording "
            "is played according to the examination audio policy. You may move "
            "between questions while the recording plays. The transcript is "
            "available only after the section is submitted."
        ),
        "content": {
            "audio_policy": "limited_replay",
            "parts": [1, 2, 3, 4],
            "feedback_release": "after_submission",
        },
        "groups": groups,
    }