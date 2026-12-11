"""Original IELTS-style Reading content.

Three Academic passages and three General Training sections, each with 40
questions and a complete answer key. All texts are independently written for
this project.
"""

from __future__ import annotations

LETTERS = "ABCDEFGH"


def mc(number: int, prompt: str, options: list[str], correct: str, explanation: str, *, skill_tag: str, difficulty: str = "intermediate") -> dict:
    return {
        "number": number,
        "type": "multiple_choice",
        "prompt": prompt,
        "options": [{"label": LETTERS[i], "text": option} for i, option in enumerate(options)],
        "answer": {"kind": "choice", "value": correct},
        "explanation": explanation,
        "skill_tag": skill_tag,
        "difficulty": difficulty,
    }


def fixed_choice(number: int, prompt: str, options: list[str], correct: str, explanation: str, *, skill_tag: str, question_type: str, difficulty: str = "intermediate") -> dict:
    return {
        "number": number,
        "type": question_type,
        "prompt": prompt,
        "options": [{"label": option, "text": option} for option in options],
        "answer": {"kind": "choice", "value": correct},
        "explanation": explanation,
        "skill_tag": skill_tag,
        "difficulty": difficulty,
    }


def select(number: int, prompt: str, correct: str, explanation: str, *, skill_tag: str, question_type: str, difficulty: str = "intermediate") -> dict:
    return {
        "number": number,
        "type": question_type,
        "prompt": prompt,
        "options": [],
        "answer": {"kind": "choice", "value": correct},
        "explanation": explanation,
        "skill_tag": skill_tag,
        "difficulty": difficulty,
    }


def blank(number: int, prompt: str, accept: list[str], explanation: str, *, skill_tag: str, question_type: str = "sentence_completion", word_limit: int = 2, difficulty: str = "intermediate") -> dict:
    return {
        "number": number,
        "type": question_type,
        "prompt": prompt,
        "options": [],
        "answer": {"kind": "text", "accept": accept, "word_limit": word_limit},
        "explanation": explanation,
        "skill_tag": skill_tag,
        "difficulty": difficulty,
        "word_limit": word_limit,
    }


# -----------------------------------------------------------------------------
# ACADEMIC PASSAGE 1 — THE OCTOPUS
# -----------------------------------------------------------------------------

OCTOPUS_PASSAGE = {
    "title": "The Octopus: Intelligence Without a Skeleton",
    "body": """A. The octopus has long puzzled biologists. It belongs to the same broad group of animals as snails and clams, yet it behaves in ways that seem closer to a mammal. An octopus can unscrew a jar, recognise individual people, and change the colour and texture of its skin within a second. Its nervous system is equally unusual. A typical octopus has around 500 million neurons, a number comparable to that of a dog, but only about one third of these are located in its central brain. The remaining two thirds are distributed through its eight arms.

B. This distributed arrangement has made the octopus difficult to study. In one well-known series of experiments, researchers disconnected an arm from the rest of the animal's nervous system and found that it would still reach towards food and withdraw from a noxious stimulus. The arm was not simply following orders from a central controller. Other studies have shown that an octopus can coordinate eight flexible arms, each with virtually unlimited degrees of freedom, without becoming tangled. How the animal achieves this remains an open question, and it is one reason why comparisons with mammal intelligence are so difficult.

C. The skin is part of the answer. It contains millions of pigment-filled cells called chromatophores, each controlled directly by neurons. By expanding or contracting these cells, an octopus can produce patterns that match rocks, sand, or seaweed. The skin also contains receptors that respond to light, which means that an octopus may be able to sense illumination without using its eyes. Colour change is therefore not only camouflage; it may also be a form of communication and a way of sensing the environment.

D. Octopuses are also capable of tool use. Researchers have filmed animals carrying coconut shells across the sea floor and later using them as shelters when threatened. In laboratory settings, octopuses have learned to open jars and puzzle boxes, and different individuals approach the same problem in different ways. Some are bold and exploratory; others are cautious and retreat when a new object appears. These consistent differences have led some scientists to describe octopus behaviour in terms of personalities.

E. Yet the octopus has a remarkably short life. Most species live for only one to two years, and many die shortly after reproducing. This creates a puzzle for theories that link intelligence to long life and slow development. One suggestion is that the octopus's complex environment, rather than its lifespan, has driven the evolution of its flexible behaviour. Another is that its intelligence is simply organised differently from that of vertebrates, so comparisons based on lifespan may be misleading.

F. The treatment of octopuses in research has also become a matter of public concern. In 2021, the UK government announced that cephalopods, the group that includes octopuses, squid and cuttlefish, would be included in animal welfare legislation. The decision followed a review of scientific evidence on sentience. For researchers, it raised practical questions about how to house and handle animals that appear to experience pain and stress, and it underlined how much remains unknown about their inner lives.""",
    "groups": [
        {
            "title": "Questions 1-5",
            "instructions": "Do the following statements agree with the information given in the passage? Write TRUE if the statement agrees with the information, FALSE if the statement contradicts the information, or NOT GIVEN if there is no information on this.",
            "question_type": "true_false_not_given",
            "skill_tag": "reading_true_false_not_given",
            "difficulty": "beginner",
            "content": {},
            "questions": [
                fixed_choice(1, "Most of an octopus's neurons are located in its arms.", ["TRUE", "FALSE", "NOT GIVEN"], "TRUE", "Paragraph A states that two thirds of the neurons are distributed through the arms, while only about one third are in the central brain.", skill_tag="reading_true_false_not_given", question_type="true_false_not_given", difficulty="beginner"),
                fixed_choice(2, "A single central brain controls every movement of an octopus arm.", ["TRUE", "FALSE", "NOT GIVEN"], "FALSE", "Paragraph B describes a disconnected arm that still reached for food, showing that arms are not controlled only by a central brain.", skill_tag="reading_true_false_not_given", question_type="true_false_not_given", difficulty="beginner"),
                fixed_choice(3, "Researchers agree that octopus intelligence is identical to mammal intelligence.", ["TRUE", "FALSE", "NOT GIVEN"], "FALSE", "Paragraph B says that comparisons with mammal intelligence are difficult, not that researchers agree the two are identical.", skill_tag="reading_true_false_not_given", question_type="true_false_not_given", difficulty="intermediate"),
                fixed_choice(4, "Octopuses have been observed using objects as tools.", ["TRUE", "FALSE", "NOT GIVEN"], "TRUE", "Paragraph D describes octopuses carrying coconut shells and using them as shelters.", skill_tag="reading_true_false_not_given", question_type="true_false_not_given", difficulty="beginner"),
                fixed_choice(5, "The UK government announced in 2021 that cephalopods would be protected under animal welfare legislation.", ["TRUE", "FALSE", "NOT GIVEN"], "TRUE", "Paragraph F states exactly that the UK government announced in 2021 that cephalopods would be included in animal welfare legislation.", skill_tag="reading_true_false_not_given", question_type="true_false_not_given", difficulty="intermediate"),
            ],
        },
        {
            "title": "Questions 6-9",
            "instructions": "Complete the sentences below. Write NO MORE THAN TWO WORDS AND/OR A NUMBER for each answer.",
            "question_type": "sentence_completion",
            "skill_tag": "reading_sentence_completion",
            "difficulty": "intermediate",
            "content": {},
            "questions": [
                blank(6, "An octopus has approximately ______ neurons in total.", ["500 million", "five hundred million"], "Paragraph A gives the total as around 500 million neurons.", skill_tag="reading_sentence_completion"),
                blank(7, "Chromatophores allow an octopus to change the colour and ______ of its skin.", ["texture"], "Paragraph A says an octopus can change the colour and texture of its skin within a second.", skill_tag="reading_sentence_completion", word_limit=2),
                blank(8, "When an arm was disconnected, it still reached towards food and withdrew from a ______ stimulus.", ["noxious"], "Paragraph B describes withdrawal from a noxious stimulus.", skill_tag="reading_sentence_completion", word_limit=2),
                blank(9, "Compared with mammals, most octopus species have a very ______ life.", ["short"], "Paragraph E states that most species live for only one to two years, a remarkably short life.", skill_tag="reading_sentence_completion", word_limit=2),
            ],
        },
        {
            "title": "Questions 10-13",
            "instructions": "Answer the questions below. Write NO MORE THAN THREE WORDS AND/OR A NUMBER for each answer.",
            "question_type": "short_answer",
            "skill_tag": "reading_short_answer",
            "difficulty": "intermediate",
            "content": {},
            "questions": [
                blank(10, "How long do most octopus species live?", ["one to two years", "1 to 2 years", "one or two years"], "Paragraph E says most species live for only one to two years.", skill_tag="reading_short_answer", question_type="short_answer", word_limit=4),
                blank(11, "What proportion of an octopus's neurons are in its arms?", ["two thirds", "two-thirds", "2/3"], "Paragraph A states that the remaining two thirds are distributed through the arms.", skill_tag="reading_short_answer", question_type="short_answer", word_limit=2),
                blank(12, "Which objects did octopuses use as shelters in the tool-use example?", ["coconut shells", "coconuts"], "Paragraph D describes octopuses carrying coconut shells and using them as shelters.", skill_tag="reading_short_answer", question_type="short_answer", word_limit=2),
                blank(13, "What differences between individual octopuses have led scientists to describe personalities?", ["consistent differences", "behaviour differences", "behavior differences"], "Paragraph D says consistent differences in behaviour have led scientists to describe octopus personalities.", skill_tag="reading_short_answer", question_type="short_answer", word_limit=3),
            ],
        },
    ],
}


# -----------------------------------------------------------------------------
# ACADEMIC PASSAGE 2 — SLEEP
# -----------------------------------------------------------------------------

SLEEP_PASSAGE = {
    "title": "The Science of Sleep Across the Lifespan",
    "body": """A. Sleep is not a single uniform state. Over a night, the brain passes through several stages, including light sleep, deep slow-wave sleep and rapid eye movement sleep. Researchers usually measure these stages in a laboratory using electroencephalography, which records electrical activity in the brain, together with sensors that track eye movements and muscle tone. Wearable devices now allow sleep to be estimated at home, but their measurements are less precise, particularly when they try to distinguish between light sleep and wakefulness. For this reason, laboratory studies remain the standard against which new technology is judged.

B. Sleep also changes dramatically with age. Dr Elena Marsh followed more than two thousand adolescents for five years and found that their natural sleep timing shifted later during puberty. This shift was biological rather than a matter of choice: the body clock itself appeared to move. Marsh argues that schools should take the finding seriously. In districts where secondary schools started an hour later, attendance improved and students reported feeling more alert. Critics point out that later starts can create difficulties for families and for after-school activities, and that not every study has produced the same results.

C. The function of sleep is still debated, but one leading idea concerns memory. Professor Kenji Ito has shown that slow-wave sleep helps the brain consolidate newly learned facts. In his experiments, participants who learned a list of word pairs and then slept performed better on a later test than participants who stayed awake for the same period. Brain imaging suggested that the sleeping brain was replaying patterns of activity associated with the new material. Professor Ito emphasises that the effect depends on the type of memory: procedural skills and emotional memories may follow different rules.

D. In later life, sleep becomes more fragmented. Dr Adaeze Okafor tracked adults over the age of sixty and found that many woke several times during the night, even when they spent the recommended number of hours in bed. The total duration of sleep was often adequate; what changed was its continuity. Okafor links this fragmentation to changes in the circadian system and to age-related health conditions, and she warns against treating every disruption with medication. Her work suggests that improvements to the sleep environment can be as important as drugs.

E. Public health advice has struggled to keep up with this research. Official recommendations usually give a single range of hours for each age group, but they cannot capture differences in sleep quality, timing or individual need. Some researchers now argue that advice should focus on regular patterns and daylight exposure rather than on hours alone. The debate has also reached education policy. Several cities have experimented with later school start times, and early evidence suggests that the benefits can extend beyond sleep itself, although the changes remain controversial.""",
    "groups": [
        {
            "title": "Questions 14-18",
            "instructions": "Reading Passage 2 has five paragraphs, A-E. Choose the correct heading for each paragraph from the list of headings below.",
            "question_type": "matching_headings",
            "skill_tag": "reading_matching_headings",
            "difficulty": "advanced",
            "content": {
                "options": [
                    {"label": "i", "text": "A biological clock that shifts in adolescence"},
                    {"label": "ii", "text": "How sleep strengthens new memories"},
                    {"label": "iii", "text": "Why sleep changes in later life"},
                    {"label": "iv", "text": "The economic cost of poor sleep"},
                    {"label": "v", "text": "Advice that ignores individual differences"},
                    {"label": "vi", "text": "Measuring sleep in the laboratory"},
                    {"label": "vii", "text": "A public health response"},
                ],
                "layout": {"kind": "list", "title": "List of Headings"},
            },
            "questions": [
                select(14, "Paragraph A", "vi", "Paragraph A explains how researchers measure sleep stages in a laboratory and compares laboratory studies with wearable devices.", skill_tag="reading_matching_headings", question_type="matching_headings", difficulty="intermediate"),
                select(15, "Paragraph B", "i", "Paragraph B describes Dr Marsh's finding that adolescents' natural sleep timing shifts later during puberty.", skill_tag="reading_matching_headings", question_type="matching_headings", difficulty="intermediate"),
                select(16, "Paragraph C", "ii", "Paragraph C discusses Professor Ito's research on slow-wave sleep and memory consolidation.", skill_tag="reading_matching_headings", question_type="matching_headings", difficulty="intermediate"),
                select(17, "Paragraph D", "iii", "Paragraph D explains how sleep becomes more fragmented in later life.", skill_tag="reading_matching_headings", question_type="matching_headings", difficulty="intermediate"),
                select(18, "Paragraph E", "v", "Paragraph E argues that official recommendations based on hours alone cannot capture individual differences.", skill_tag="reading_matching_headings", question_type="matching_headings", difficulty="advanced"),
            ],
        },
        {
            "title": "Questions 19-21",
            "instructions": "Which paragraph contains the following information? Write the correct letter, A-E.",
            "question_type": "matching_information",
            "skill_tag": "reading_matching_information",
            "difficulty": "advanced",
            "content": {
                "options": [
                    {"label": "A", "text": "Paragraph A"},
                    {"label": "B", "text": "Paragraph B"},
                    {"label": "C", "text": "Paragraph C"},
                    {"label": "D", "text": "Paragraph D"},
                    {"label": "E", "text": "Paragraph E"},
                ],
            },
            "questions": [
                select(19, "a reference to changes in school timetables", "E", "Paragraph E mentions several cities experimenting with later school start times.", skill_tag="reading_matching_information", question_type="matching_information"),
                select(20, "an explanation of how sleep is recorded in research", "A", "Paragraph A describes electroencephalography and sensors used to record sleep.", skill_tag="reading_matching_information", question_type="matching_information"),
                select(21, "a comparison of sleep duration and sleep continuity in older people", "D", "Paragraph D contrasts adequate total duration with fragmented continuity in later life.", skill_tag="reading_matching_information", question_type="matching_information"),
            ],
        },
        {
            "title": "Questions 22-24",
            "instructions": "Look at the following findings and the list of researchers below. Match each finding with the correct researcher, A, B or C.",
            "question_type": "matching_features",
            "skill_tag": "reading_matching_features",
            "difficulty": "advanced",
            "content": {
                "options": [
                    {"label": "A", "text": "Dr Elena Marsh"},
                    {"label": "B", "text": "Professor Kenji Ito"},
                    {"label": "C", "text": "Dr Adaeze Okafor"},
                ],
            },
            "questions": [
                select(22, "Adolescents' body clocks naturally run later.", "A", "Dr Marsh found that the natural sleep timing of adolescents shifted later during puberty.", skill_tag="reading_matching_features", question_type="matching_features"),
                select(23, "Slow-wave sleep helps consolidate newly learned facts.", "B", "Professor Ito showed that slow-wave sleep helps the brain consolidate new facts.", skill_tag="reading_matching_features", question_type="matching_features"),
                select(24, "Older adults may wake repeatedly even with enough time in bed.", "C", "Dr Okafor found that older adults often woke several times despite adequate hours in bed.", skill_tag="reading_matching_features", question_type="matching_features"),
            ],
        },
        {
            "title": "Questions 25-26",
            "instructions": "Choose the correct letter, A, B or C.",
            "question_type": "multiple_choice",
            "skill_tag": "reading_multiple_choice",
            "difficulty": "advanced",
            "content": {},
            "questions": [
                mc(25, "What does the passage say about official sleep recommendations?", ["They are identical for every age group.", "They are based on age but cannot capture individual needs.", "They are only intended for children."], "B", "Paragraph E says recommendations usually give a range for each age group but cannot capture differences in quality, timing or individual need.", skill_tag="reading_multiple_choice", difficulty="advanced"),
                mc(26, "According to the passage, later school start times have been associated with", ["improved attendance", "shorter total sleep", "lower academic results"], "A", "Paragraph B says attendance improved in districts where secondary schools started an hour later.", skill_tag="reading_multiple_choice", difficulty="advanced"),
            ],
        },
    ],
}


# -----------------------------------------------------------------------------
# ACADEMIC PASSAGE 3 — LICHENS
# -----------------------------------------------------------------------------

LICHEN_PASSAGE = {
    "title": "The Unreasonable Utility of Lichens",
    "body": """A. A lichen is not a single organism. It is a partnership between a fungus and a photosynthetic partner, usually an alga or a cyanobacterium. The fungus provides shelter and absorbs water and minerals, while the alga supplies sugars produced by photosynthesis. This arrangement is a classic example of mutualism, a relationship in which both partners benefit. The partnership is so stable that lichens have been classified as if they were single species, although the same fungus can sometimes associate with different algae.

B. Lichens are extraordinarily sensitive to air pollution. Sulphur dioxide and nitrogen compounds damage their tissues, and different species tolerate different levels of contamination. This sensitivity has made them useful as bioindicators: by surveying which lichens grow on trees and walls, scientists can estimate local air quality without expensive equipment. In parts of London, surveys of lichen communities were used to track the recovery of air quality after industrial pollution declined.

C. Lichens can also survive conditions that would kill most plants. They tolerate extreme cold, intense sunlight and long periods without water. When dry, a lichen becomes brittle and metabolically inactive; when rain returns, it absorbs water quickly and resumes photosynthesis within minutes. This ability to switch metabolism on and off is one reason lichens can colonise bare rock, where there is almost no soil. It also means that growth is extremely slow.

D. That slow growth has an unexpected benefit. Because lichens expand at a predictable rate, scientists can use their size to estimate how long a rock surface has been exposed. On glacial moraines, where retreating ice leaves fresh rock, lichen measurements have helped date the landscape. Some Arctic lichens are estimated to be hundreds of years old, and a few may be far older. The method is not exact, because growth rates vary with climate, but it provides useful evidence where other dating methods are unavailable.

E. Humans have found many uses for lichens. In the past, they were harvested to make dyes for wool and cloth, producing colours that ranged from yellow to purple. Some species are eaten, although many contain acids that make them unpalatable or mildly toxic. In the Arctic, lichens are a vital winter food for reindeer, and herders depend on knowledge of where lichen pastures will remain accessible under snow. More recently, lichen substances have attracted interest from pharmacologists, who have identified compounds with antibacterial and anti-inflammatory properties.

F. Lichens are not, however, universally resilient. Species that depend on clean air have disappeared from many industrial regions, and some are now restricted to remote areas. Conservationists argue that lichen surveys should be included in environmental monitoring, because a decline in sensitive species can signal a problem before it is visible in other organisms. The same features that make lichens useful indicators also make them vulnerable: they absorb substances directly from the atmosphere, and they cannot escape when conditions change.""",
    "groups": [
        {
            "title": "Questions 27-31",
            "instructions": "Do the following statements agree with the claims of the writer? Write YES if the statement agrees with the claims, NO if the statement contradicts the claims, or NOT GIVEN if it is impossible to say what the writer thinks about this.",
            "question_type": "yes_no_not_given",
            "skill_tag": "reading_yes_no_not_given",
            "difficulty": "intermediate",
            "content": {},
            "questions": [
                fixed_choice(27, "A lichen is a single organism rather than a partnership.", ["YES", "NO", "NOT GIVEN"], "NO", "Paragraph A states that a lichen is not a single organism but a partnership between a fungus and a photosynthetic partner.", skill_tag="reading_yes_no_not_given", question_type="yes_no_not_given", difficulty="beginner"),
                fixed_choice(28, "Lichens can survive long periods without water.", ["YES", "NO", "NOT GIVEN"], "YES", "Paragraph C says they tolerate long periods without water and become metabolically inactive when dry.", skill_tag="reading_yes_no_not_given", question_type="yes_no_not_given", difficulty="beginner"),
                fixed_choice(29, "Lichen growth rates are usually fast.", ["YES", "NO", "NOT GIVEN"], "NO", "Paragraph C says growth is extremely slow, and paragraph D describes slow growth as an unexpected benefit.", skill_tag="reading_yes_no_not_given", question_type="yes_no_not_given", difficulty="intermediate"),
                fixed_choice(30, "Lichen substances have been studied for possible medical uses.", ["YES", "NO", "NOT GIVEN"], "YES", "Paragraph E says pharmacologists have identified compounds with antibacterial and anti-inflammatory properties.", skill_tag="reading_yes_no_not_given", question_type="yes_no_not_given", difficulty="intermediate"),
                fixed_choice(31, "All lichen species are now endangered.", ["YES", "NO", "NOT GIVEN"], "NOT GIVEN", "The passage says some sensitive species have disappeared from industrial regions, but it does not claim that all species are endangered.", skill_tag="reading_yes_no_not_given", question_type="yes_no_not_given", difficulty="advanced"),
            ],
        },
        {
            "title": "Questions 32-34",
            "instructions": "Complete each sentence with the correct ending, A-F, below.",
            "question_type": "matching_sentence_endings",
            "skill_tag": "reading_matching_sentence_endings",
            "difficulty": "advanced",
            "content": {
                "options": [
                    {"label": "A", "text": "estimate the age of exposed rock surfaces."},
                    {"label": "B", "text": "track changes in air quality over time."},
                    {"label": "C", "text": "provide winter food for reindeer."},
                    {"label": "D", "text": "produce dyes for clothing."},
                    {"label": "E", "text": "protect the alga from drying out."},
                    {"label": "F", "text": "grow quickly in polluted conditions."},
                ],
            },
            "questions": [
                select(32, "Their sensitivity to pollution allows scientists to", "B", "Paragraph B says lichen surveys can be used to estimate local air quality and track recovery.", skill_tag="reading_matching_sentence_endings", question_type="matching_sentence_endings"),
                select(33, "In Arctic regions, lichens are important because they", "C", "Paragraph E states that lichens are a vital winter food for reindeer in the Arctic.", skill_tag="reading_matching_sentence_endings", question_type="matching_sentence_endings"),
                select(34, "Because lichens grow slowly and predictably, researchers can", "A", "Paragraph D explains that predictable growth allows scientists to estimate how long a rock surface has been exposed.", skill_tag="reading_matching_sentence_endings", question_type="matching_sentence_endings"),
            ],
        },
        {
            "title": "Questions 35-37",
            "instructions": "Complete the summary below. Write NO MORE THAN TWO WORDS for each answer.",
            "question_type": "summary_completion",
            "skill_tag": "reading_summary_completion",
            "difficulty": "advanced",
            "content": {
                "layout": {
                    "kind": "summary",
                    "title": "The lichen partnership",
                    "text": "The fungus gives the alga shelter and (35) ______, while the alga supplies sugars. This relationship, in which both partners benefit, is called (36) ______. Lichens reproduce and spread slowly, and their growth can be used to date (37) ______ surfaces.",
                },
            },
            "questions": [
                blank(35, "(35) ______", ["water and minerals", "minerals and water", "water", "minerals"], "Paragraph A says the fungus absorbs water and minerals for the partnership.", skill_tag="reading_summary_completion", question_type="summary_completion", word_limit=3),
                blank(36, "(36) ______", ["mutualism", "symbiosis"], "Paragraph A describes the relationship as mutualism, a relationship in which both partners benefit.", skill_tag="reading_summary_completion", question_type="summary_completion", word_limit=2),
                blank(37, "(37) ______", ["rock", "rock surfaces", "exposed rock"], "Paragraph D says lichen measurements are used to date exposed rock surfaces.", skill_tag="reading_summary_completion", question_type="summary_completion", word_limit=3),
            ],
        },
        {
            "title": "Questions 38-40",
            "instructions": "Label the diagram below. Choose the correct answer from the list of options.",
            "question_type": "diagram_labelling",
            "skill_tag": "reading_diagram_labelling",
            "difficulty": "advanced",
            "content": {
                "options": [
                    {"label": "A", "text": "upper cortex"},
                    {"label": "B", "text": "algal layer"},
                    {"label": "C", "text": "fungal medulla"},
                    {"label": "D", "text": "root system"},
                ],
                "layout": {
                    "kind": "diagram",
                    "title": "Cross-section of a foliose lichen",
                    "rows": [
                        {"marker": "(38)", "description": "protective outer layer"},
                        {"marker": "(39)", "description": "layer containing the photosynthetic partner"},
                        {"marker": "(40)", "description": "central layer of fungal threads"},
                    ],
                },
            },
            "questions": [
                select(38, "Label (38): the protective outer layer", "A", "The protective outer layer is the upper cortex.", skill_tag="reading_diagram_labelling", question_type="diagram_labelling"),
                select(39, "Label (39): the layer containing the photosynthetic partner", "B", "The algal layer contains the photosynthetic partner.", skill_tag="reading_diagram_labelling", question_type="diagram_labelling"),
                select(40, "Label (40): the central layer of fungal threads", "C", "The central fungal medulla consists of fungal threads.", skill_tag="reading_diagram_labelling", question_type="diagram_labelling"),
            ],
        },
    ],
}


def academic_reading_section() -> dict:
    return {
        "key": "reading",
        "skill": "reading",
        "title": "Reading",
        "duration_minutes": 60,
        "instructions": (
            "You have 60 minutes to complete all 40 questions. There are three "
            "passages. Each passage has a different set of question types. You "
            "may move between passages and questions, and the timer continues "
            "until you submit the section."
        ),
        "content": {"passage_count": 3},
        "passages": [
            {"order": 1, "title": OCTOPUS_PASSAGE["title"], "body": OCTOPUS_PASSAGE["body"], "groups": OCTOPUS_PASSAGE["groups"]},
            {"order": 2, "title": SLEEP_PASSAGE["title"], "body": SLEEP_PASSAGE["body"], "groups": SLEEP_PASSAGE["groups"]},
            {"order": 3, "title": LICHEN_PASSAGE["title"], "body": LICHEN_PASSAGE["body"], "groups": LICHEN_PASSAGE["groups"]},
        ],
    }


# -----------------------------------------------------------------------------
# GENERAL TRAINING READING
# -----------------------------------------------------------------------------

GT_SECTION_1 = {
    "title": "Section 1",
    "body": """Text A — Community Bike Share

The Riverside Community Bike Share scheme is open to everyone aged 16 or over. Bikes can be collected from the station forecourt between 7 a.m. and 8 p.m. on weekdays, and between 9 a.m. and 5 p.m. at weekends. The first 30 minutes of each journey are free. After that, a charge of £2 applies for each additional hour. Members must return the bike to a docking station before the end of the borrowing period. Helmets are not provided, so please bring your own. To join, bring proof of address to the community office. Membership costs £12 a year, and students pay half price.

Text B — Library event: Repair and Reuse

Do you have a small household item that no longer works? Bring it to the Central Library on Saturday 12 October between 10 a.m. and 2 p.m. Volunteer repairers will try to fix electrical goods, clothes and bicycles. The event is free, but places are limited, so book online or at the front desk. Please do not bring items that are dangerous or too large to carry. The library café will be open, and there will be a short talk at 11 a.m. about how to keep appliances working for longer. All repairs are attempted at the owner's risk.

Text C — Email from a workplace

From: Maya Chen, Office Manager
To: All staff
Subject: Changes to the staff room

From Monday, the staff room will be redecorated, so it will be closed for two weeks. During this time, the small meeting room on the second floor can be used for breaks. Please do not leave food in the meeting room overnight. The coffee machine will be moved to reception, and the fridge will be unavailable until the work is finished. If you need to store medication that requires refrigeration, please speak to me directly. We expect the staff room to reopen on the 18th, and a new notice will be sent when the exact date is confirmed.""",
    "groups": [
        {
            "title": "Questions 1-5",
            "instructions": "Do the following statements agree with the information in Section 1? Write TRUE, FALSE or NOT GIVEN.",
            "question_type": "true_false_not_given",
            "skill_tag": "reading_gt_true_false_not_given",
            "difficulty": "beginner",
            "content": {},
            "questions": [
                fixed_choice(1, "The bike share scheme is available to people under 16.", ["TRUE", "FALSE", "NOT GIVEN"], "FALSE", "Text A says the scheme is open to everyone aged 16 or over.", skill_tag="reading_gt_true_false_not_given", question_type="true_false_not_given", difficulty="beginner"),
                fixed_choice(2, "Students pay less than other members for bike share membership.", ["TRUE", "FALSE", "NOT GIVEN"], "TRUE", "Text A says membership costs £12 a year and students pay half price.", skill_tag="reading_gt_true_false_not_given", question_type="true_false_not_given", difficulty="beginner"),
                fixed_choice(3, "The library repair event accepts all household items regardless of size.", ["TRUE", "FALSE", "NOT GIVEN"], "FALSE", "Text B asks people not to bring items that are dangerous or too large to carry.", skill_tag="reading_gt_true_false_not_given", question_type="true_false_not_given", difficulty="beginner"),
                fixed_choice(4, "The repair event has unlimited places.", ["TRUE", "FALSE", "NOT GIVEN"], "FALSE", "Text B says places are limited and people should book online or at the front desk.", skill_tag="reading_gt_true_false_not_given", question_type="true_false_not_given", difficulty="beginner"),
                fixed_choice(5, "The staff room will definitely reopen on the 18th.", ["TRUE", "FALSE", "NOT GIVEN"], "FALSE", "Text C says the office expects it to reopen on the 18th but a new notice will confirm the exact date.", skill_tag="reading_gt_true_false_not_given", question_type="true_false_not_given", difficulty="intermediate"),
            ],
        },
        {
            "title": "Questions 6-10",
            "instructions": "Complete the sentences below. Write NO MORE THAN TWO WORDS AND/OR A NUMBER for each answer.",
            "question_type": "sentence_completion",
            "skill_tag": "reading_gt_sentence_completion",
            "difficulty": "beginner",
            "content": {},
            "questions": [
                blank(6, "Bikes can be collected from the station ______.", ["forecourt"], "Text A says bikes can be collected from the station forecourt.", skill_tag="reading_gt_sentence_completion", question_type="sentence_completion", word_limit=2),
                blank(7, "Bike share members must return the bike before the end of the ______.", ["borrowing period"], "Text A says members must return the bike before the end of the borrowing period.", skill_tag="reading_gt_sentence_completion", question_type="sentence_completion", word_limit=2),
                blank(8, "At the library event, volunteer repairers will try to fix electrical goods, clothes and ______.", ["bicycles"], "Text B lists electrical goods, clothes and bicycles.", skill_tag="reading_gt_sentence_completion", question_type="sentence_completion", word_limit=2),
                blank(9, "There will be a short talk at ______ about keeping appliances working.", ["11", "11 a.m.", "eleven"], "Text B says there will be a short talk at 11 a.m.", skill_tag="reading_gt_sentence_completion", question_type="sentence_completion", word_limit=2),
                blank(10, "During the decoration, staff can use the meeting room on the ______ floor.", ["second"], "Text C says the small meeting room is on the second floor.", skill_tag="reading_gt_sentence_completion", question_type="sentence_completion", word_limit=2),
            ],
        },
        {
            "title": "Questions 11-14",
            "instructions": "Answer the questions below. Write NO MORE THAN THREE WORDS AND/OR A NUMBER for each answer.",
            "question_type": "short_answer",
            "skill_tag": "reading_gt_short_answer",
            "difficulty": "intermediate",
            "content": {},
            "questions": [
                blank(11, "What must people bring when they join the bike share scheme?", ["proof of address"], "Text A says people should bring proof of address to the community office.", skill_tag="reading_gt_short_answer", question_type="short_answer", word_limit=4),
                blank(12, "How much does bike share membership cost each year?", ["£12", "12 pounds", "12"], "Text A says membership costs £12 a year.", skill_tag="reading_gt_short_answer", question_type="short_answer", word_limit=3),
                blank(13, "Where can people book a place at the repair event?", ["online or at the front desk", "online", "front desk"], "Text B says people can book online or at the front desk.", skill_tag="reading_gt_short_answer", question_type="short_answer", word_limit=6),
                blank(14, "Who should staff speak to about storing medication?", ["Maya Chen", "the office manager", "Maya"], "Text C says staff should speak to Maya Chen directly about medication that needs refrigeration.", skill_tag="reading_gt_short_answer", question_type="short_answer", word_limit=3),
            ],
        },
    ],
}

GT_SECTION_2 = {
    "title": "Section 2",
    "body": """Working from Home: A Guide for Staff

A. The company's working-from-home policy has been revised this year. The aim is to give staff more flexibility while protecting the quality of service our customers receive. The policy applies to everyone whose role can be performed remotely, but it does not replace the normal arrangements for booking leave. Employees should discuss their proposed pattern with their line manager before making any changes.

B. Staff may work at home for up to three days each week. The remaining days should normally be spent in the office, although teams may agree a different pattern if there is a clear operational reason. Requests are reviewed each quarter, and the arrangement can be changed if business needs alter. A decision is not permanent, and either the employee or the manager may ask for a review.

C. When working from home, employees are responsible for ensuring that their workspace is safe and that their internet connection is reliable enough for video calls. The company will provide a laptop and a headset, but it will not pay for home internet or electricity. Staff who need additional equipment should submit a request to the IT team, with an explanation of why it is necessary.

D. Communication is central to the policy. Teams are expected to agree a shared set of working hours during which colleagues can be contacted. Staff should update their calendars and respond to messages within a reasonable time. Meetings should have an agenda and, where possible, should be scheduled between 10 a.m. and 3 p.m. so that people who work different hours can attend.

E. The policy also covers training. All staff must complete the online course "Working Safely at Home" within their first month of remote work. The course takes about forty minutes and covers posture, screen breaks and emergency procedures. Managers are responsible for checking that their team members have completed it.

Training opportunities

The following courses are available to all staff:
- Effective Online Meetings: a two-hour workshop on planning and running remote meetings.
- Writing for Clarity: a four-week online course on concise business writing.
- Managing Hybrid Teams: a one-day workshop for managers.
Places are limited. Apply through the staff development portal at least two weeks before the course begins.""",
    "groups": [
        {
            "title": "Questions 15-18",
            "instructions": "The text has five paragraphs, A-E. Choose the correct heading for paragraphs A-D from the list of headings below.",
            "question_type": "matching_headings",
            "skill_tag": "reading_gt_matching_headings",
            "difficulty": "intermediate",
            "content": {
                "options": [
                    {"label": "i", "text": "Equipment and responsibility"},
                    {"label": "ii", "text": "The purpose of the revised policy"},
                    {"label": "iii", "text": "Training for managers only"},
                    {"label": "iv", "text": "How the arrangement is reviewed"},
                    {"label": "v", "text": "Keeping in contact with colleagues"},
                    {"label": "vi", "text": "The cost of working from home"},
                ],
            },
            "questions": [
                select(15, "Paragraph A", "ii", "Paragraph A explains the aims of the revised working-from-home policy.", skill_tag="reading_gt_matching_headings", question_type="matching_headings"),
                select(16, "Paragraph B", "iv", "Paragraph B explains that requests are reviewed each quarter and decisions can be changed.", skill_tag="reading_gt_matching_headings", question_type="matching_headings"),
                select(17, "Paragraph C", "i", "Paragraph C sets out what the company provides and what employees are responsible for.", skill_tag="reading_gt_matching_headings", question_type="matching_headings"),
                select(18, "Paragraph D", "v", "Paragraph D focuses on shared working hours, calendars and communication.", skill_tag="reading_gt_matching_headings", question_type="matching_headings"),
            ],
        },
        {
            "title": "Questions 19-21",
            "instructions": "Which paragraph contains the following information? Write the correct letter, A-E.",
            "question_type": "matching_information",
            "skill_tag": "reading_gt_matching_information",
            "difficulty": "intermediate",
            "content": {
                "options": [
                    {"label": "A", "text": "Paragraph A"},
                    {"label": "B", "text": "Paragraph B"},
                    {"label": "C", "text": "Paragraph C"},
                    {"label": "D", "text": "Paragraph D"},
                    {"label": "E", "text": "Paragraph E"},
                ],
            },
            "questions": [
                select(19, "the maximum number of days staff may work at home", "B", "Paragraph B states that staff may work at home for up to three days each week.", skill_tag="reading_gt_matching_information", question_type="matching_information"),
                select(20, "a requirement to complete a course within a certain time", "E", "Paragraph E says staff must complete the online course within their first month of remote work.", skill_tag="reading_gt_matching_information", question_type="matching_information"),
                select(21, "a suggested time window for meetings", "D", "Paragraph D suggests scheduling meetings between 10 a.m. and 3 p.m. where possible.", skill_tag="reading_gt_matching_information", question_type="matching_information"),
            ],
        },
        {
            "title": "Questions 22-24",
            "instructions": "Complete the summary below. Write NO MORE THAN TWO WORDS for each answer.",
            "question_type": "summary_completion",
            "skill_tag": "reading_gt_summary_completion",
            "difficulty": "intermediate",
            "content": {
                "layout": {
                    "kind": "summary",
                    "title": "Working from home",
                    "text": "Staff may work remotely for up to (22) ______ days a week. The company provides a laptop and a (23) ______, but does not pay for home internet or electricity. All staff must complete an online course about working (24) ______.",
                },
            },
            "questions": [
                blank(22, "(22) ______", ["three", "3"], "Paragraph B says staff may work at home for up to three days each week.", skill_tag="reading_gt_summary_completion", question_type="summary_completion", word_limit=1),
                blank(23, "(23) ______", ["headset"], "Paragraph C says the company will provide a laptop and a headset.", skill_tag="reading_gt_summary_completion", question_type="summary_completion", word_limit=1),
                blank(24, "(24) ______", ["safely at home", "safely"], "The course is called \"Working Safely at Home\".", skill_tag="reading_gt_summary_completion", question_type="summary_completion", word_limit=3),
            ],
        },
        {
            "title": "Questions 25-27",
            "instructions": "Choose the correct letter, A, B or C.",
            "question_type": "multiple_choice",
            "skill_tag": "reading_gt_multiple_choice",
            "difficulty": "intermediate",
            "content": {},
            "questions": [
                mc(25, "Who must approve a proposed working-from-home pattern?", ["The IT team", "The line manager", "The staff development portal"], "B", "Paragraph A says employees should discuss their proposed pattern with their line manager.", skill_tag="reading_gt_multiple_choice"),
                mc(26, "What should staff do if they need extra equipment?", ["Buy it and claim the cost", "Ask the IT team with an explanation", "Use their own equipment without telling anyone"], "B", "Paragraph C says staff should submit a request to the IT team with an explanation of why it is necessary.", skill_tag="reading_gt_multiple_choice"),
                mc(27, "When must staff apply for a training course?", ["At least two weeks before it begins", "On the first day of the course", "Within one month of joining"], "A", "The text says places should be applied for at least two weeks before the course begins.", skill_tag="reading_gt_multiple_choice"),
            ],
        },
    ],
}

GT_SECTION_3 = {
    "title": "Section 3",
    "body": """The Value of Repair Cafés

On the first Saturday of every month, a church hall in the north of the city fills with broken toasters, torn jackets and bicycles with slipping chains. Volunteers sit at long tables, surrounded by tools, and attempt to repair whatever their neighbours bring in. The event is one of a growing number of repair cafés, a movement that began in the Netherlands in 2009 and has since spread to thousands of communities around the world.

The idea is simple: instead of throwing away a broken object, people bring it to a café where volunteers help them fix it. The service is free, although donations are welcome. Visitors are encouraged to stay and watch the repair, so that they learn how the object works. Organisers argue that this is as important as the repair itself. "We are not just fixing things," says one coordinator. "We are passing on skills that many people have lost."

Supporters of the movement point to several benefits. The most obvious is environmental. Manufacturing a new product requires energy and materials, and discarded items often end up in landfill. Keeping an appliance in use for longer reduces both waste and demand for new resources. Repair also saves money: a replacement kettle may cost £30, while a new fuse or a small piece of solder costs almost nothing.

Yet repair cafés face practical difficulties. Modern products are often sealed, glued or designed so that parts cannot be replaced. Manufacturers may refuse to supply spare parts, or may charge more for a part than for a new product. Volunteers also need a wide range of skills, and some items cannot be made safe once they have failed. Electrical faults, in particular, can be dangerous if a repair is attempted without proper testing.

Some governments have started to address the problem. In several European countries, new rules require manufacturers to provide spare parts and repair information for certain appliances. Campaigners argue that these rules should be strengthened, and that products should be designed to last longer from the outset. They also call for tax systems that reward repair rather than replacement.

The social benefits of repair cafés may be just as significant as the environmental ones. They bring together people of different ages and backgrounds, and they create opportunities for older volunteers to share knowledge that would otherwise disappear. For many visitors, the café is a place to talk as much as a place to fix things. One volunteer describes the atmosphere as "a workshop and a community centre in one room".

Not every repair succeeds. Some objects cannot be saved, and volunteers are honest about the limits of what they can do. But even a failed repair can change attitudes. Visitors who see the inside of a machine often become more critical of products that are difficult to maintain. As one organiser puts it, the café does not simply extend the life of objects; it changes the way people think about ownership.""",
    "groups": [
        {
            "title": "Questions 28-32",
            "instructions": "Do the following statements agree with the claims of the writer? Write YES, NO or NOT GIVEN.",
            "question_type": "yes_no_not_given",
            "skill_tag": "reading_gt_yes_no_not_given",
            "difficulty": "advanced",
            "content": {},
            "questions": [
                fixed_choice(28, "The repair café movement began in the Netherlands.", ["YES", "NO", "NOT GIVEN"], "YES", "The passage says the movement began in the Netherlands in 2009.", skill_tag="reading_gt_yes_no_not_given", question_type="yes_no_not_given", difficulty="beginner"),
                fixed_choice(29, "Visitors must pay a fixed fee for repairs.", ["YES", "NO", "NOT GIVEN"], "NO", "The passage says the service is free, although donations are welcome.", skill_tag="reading_gt_yes_no_not_given", question_type="yes_no_not_given", difficulty="intermediate"),
                fixed_choice(30, "Manufacturers are always willing to supply spare parts.", ["YES", "NO", "NOT GIVEN"], "NO", "The passage says manufacturers may refuse to supply spare parts or charge more for a part than a new product costs.", skill_tag="reading_gt_yes_no_not_given", question_type="yes_no_not_given", difficulty="intermediate"),
                fixed_choice(31, "Repair cafés only accept electrical items.", ["YES", "NO", "NOT GIVEN"], "NO", "The passage mentions textiles such as torn jackets and bicycles as well as electrical goods.", skill_tag="reading_gt_yes_no_not_given", question_type="yes_no_not_given", difficulty="beginner"),
                fixed_choice(32, "All repairs at the cafés are successful.", ["YES", "NO", "NOT GIVEN"], "NO", "The passage says not every repair succeeds and some objects cannot be saved.", skill_tag="reading_gt_yes_no_not_given", question_type="yes_no_not_given", difficulty="intermediate"),
            ],
        },
        {
            "title": "Questions 33-35",
            "instructions": "Complete each sentence with the correct ending, A-F, below.",
            "question_type": "matching_sentence_endings",
            "skill_tag": "reading_gt_matching_sentence_endings",
            "difficulty": "advanced",
            "content": {
                "options": [
                    {"label": "A", "text": "learn how the object works."},
                    {"label": "B", "text": "spend less on replacement goods."},
                    {"label": "C", "text": "provide spare parts and repair information."},
                    {"label": "D", "text": "create a place for social contact."},
                    {"label": "E", "text": "make every product last forever."},
                    {"label": "F", "text": "avoid all electrical faults."},
                ],
            },
            "questions": [
                select(33, "Visitors are encouraged to stay and watch so that they can", "A", "The passage says visitors stay and watch so that they learn how the object works.", skill_tag="reading_gt_matching_sentence_endings", question_type="matching_sentence_endings"),
                select(34, "New rules in several European countries require manufacturers to", "C", "The passage says new rules require manufacturers to provide spare parts and repair information.", skill_tag="reading_gt_matching_sentence_endings", question_type="matching_sentence_endings"),
                select(35, "Beyond environmental benefits, repair cafés can", "D", "The passage says the social benefits include bringing people together and creating a place to talk.", skill_tag="reading_gt_matching_sentence_endings", question_type="matching_sentence_endings"),
            ],
        },
        {
            "title": "Questions 36-38",
            "instructions": "Answer the questions below. Write NO MORE THAN THREE WORDS AND/OR A NUMBER for each answer.",
            "question_type": "short_answer",
            "skill_tag": "reading_gt_short_answer",
            "difficulty": "intermediate",
            "content": {},
            "questions": [
                blank(36, "When did the repair café movement begin?", ["2009", "in 2009"], "The passage says the movement began in 2009.", skill_tag="reading_gt_short_answer", question_type="short_answer", word_limit=2),
                blank(37, "What kind of faults can be dangerous if repaired without testing?", ["electrical faults", "electrical", "electrical problems"], "The passage says electrical faults can be dangerous if a repair is attempted without proper testing.", skill_tag="reading_gt_short_answer", question_type="short_answer", word_limit=2),
                blank(38, "What do visitors often become more critical of after seeing inside a machine?", ["products", "products that are difficult to maintain"], "The passage says visitors often become more critical of products that are difficult to maintain.", skill_tag="reading_gt_short_answer", question_type="short_answer", word_limit=4),
            ],
        },
        {
            "title": "Questions 39-40",
            "instructions": "Complete the notes below. Write ONE WORD ONLY for each answer.",
            "question_type": "note_completion",
            "skill_tag": "reading_gt_note_completion",
            "difficulty": "intermediate",
            "content": {
                "layout": {
                    "kind": "notes",
                    "title": "Repair cafés: challenges",
                    "sections": [
                        {"heading": "Product design", "lines": ["Many products are sealed or (39) ______", "Spare parts may be expensive or unavailable"]},
                        {"heading": "Safety", "lines": ["Some items cannot be made safe", "Electrical work requires proper (40) ______"]},
                    ],
                },
            },
            "questions": [
                blank(39, "(39) ______", ["glued"], "The passage says modern products are often sealed, glued or designed so parts cannot be replaced.", skill_tag="reading_gt_note_completion", question_type="note_completion", word_limit=1),
                blank(40, "(40) ______", ["testing"], "The passage says electrical faults can be dangerous without proper testing.", skill_tag="reading_gt_note_completion", question_type="note_completion", word_limit=1),
            ],
        },
    ],
}


def general_reading_section() -> dict:
    return {
        "key": "reading",
        "skill": "reading",
        "title": "Reading",
        "duration_minutes": 60,
        "instructions": (
            "You have 60 minutes to complete all 40 questions. Section 1 contains "
            "short texts, Section 2 is about the workplace, and Section 3 is a "
            "longer article. You may move between sections and questions."
        ),
        "content": {"section_count": 3},
        "passages": [
            {"order": 1, "title": GT_SECTION_1["title"], "body": GT_SECTION_1["body"], "groups": GT_SECTION_1["groups"]},
            {"order": 2, "title": GT_SECTION_2["title"], "body": GT_SECTION_2["body"], "groups": GT_SECTION_2["groups"]},
            {"order": 3, "title": GT_SECTION_3["title"], "body": GT_SECTION_3["body"], "groups": GT_SECTION_3["groups"]},
        ],
    }