"""Örnek TOEFL (2026 formatı) soruları ve kelime listesi.

Kendi sorularını /admin sayfasından JSON olarak ekleyebilirsin (formatı orada yazar).
"""
import random

_rng = random.Random(2026)


def Q(q, correct, *wrong, explain=""):
    """Çoktan seçmeli soru; doğru şık rastgele bir konuma yerleştirilir."""
    opts = [correct, *wrong]
    _rng.shuffle(opts)
    return {"q": q, "options": opts, "answer": opts.index(correct), "explain": explain}


QUESTIONS = []


def add(skill, task, content):
    QUESTIONS.append({"skill": skill, "task": task, "content": content})


# ---------------------------------------------------------------- READING
# Fill the blanks: {{başlangıç|eksik_kısım}}
add("reading", "fill_blanks", {"time": 360, "text":
    "Cities are often warmer than the {{sur|rounding}} countryside, a phenomenon known as the urban heat island "
    "effect. Dark {{sur|faces}} such as asphalt and rooftops {{ab|sorb}} sunlight during the day and release it "
    "slowly at night. In {{add|ition}}, buildings block the wind, which {{red|uces}} natural cooling. Scientists "
    "suggest planting more trees and {{ins|talling}} reflective roofs to {{low|er}} temperatures. These "
    "{{meas|ures}} can also {{im|prove}} air quality and cut energy {{con|sumption}}."})
add("reading", "fill_blanks", {"time": 360, "text":
    "Sleep plays a vital {{ro|le}} in learning and memory. During deep sleep, the brain {{stren|gthens}} "
    "connections formed during the day. Students who {{sac|rifice}} sleep to study often {{perf|orm}} worse on "
    "tests than those who rest {{adeq|uately}}. Researchers {{rec|ommend}} that teenagers get eight to ten hours "
    "each night. A consistent {{sche|dule}}, a dark room, and limited {{scr|een}} time before bed can "
    "{{signif|icantly}} improve sleep {{qual|ity}}."})
add("reading", "fill_blanks", {"time": 360, "text":
    "The invention of the printing press in the fifteenth century {{trans|formed}} how information spread across "
    "Europe. Before then, books were copied by hand, which made them {{ex|pensive}} and rare. Printing "
    "{{dra|stically}} reduced costs, so more people could {{af|ford}} to read. As literacy {{inc|reased}}, new "
    "ideas about science and religion {{circ|ulated}} quickly. Historians {{ar|gue}} that this {{dev|elopment}} "
    "helped trigger major {{soc|ial}} {{ch|ange}}."})

add("reading", "daily_life", {"time": 240, "title": "Library notice", "text":
    "NOTICE TO ALL STUDENTS\n\nBeginning Monday, October 6, the Central Library will extend its weekday hours "
    "during the exam period. The building will open at 7:00 a.m. and close at midnight, Monday through Thursday. "
    "On Fridays, it will close at 8:00 p.m., and on weekends it will be open from 10:00 a.m. to 6:00 p.m. Group "
    "study rooms must be reserved online at least 24 hours in advance, and reservations are limited to two hours. "
    "Food is not allowed in the reading rooms, but covered drinks are permitted. Please note that the third floor "
    "will be closed for maintenance until October 20.",
    "questions": [
        Q("What is the main purpose of the notice?", "To announce longer opening hours during exams",
          "To close the library for repairs", "To introduce a new study room", "To ban food from the building"),
        Q("When does the library close on Fridays during the exam period?", "8:00 p.m.", "Midnight", "6:00 p.m.", "10:00 a.m."),
        Q("What must students do to use a group study room?", "Reserve it online at least a day ahead",
          "Ask the librarian on the third floor", "Pay a small fee", "Bring a student from another class"),
    ]})
add("reading", "daily_life", {"time": 240, "title": "Email from a landlord", "text":
    "Subject: Water shutoff on Thursday\n\nDear residents,\n\nThe city will be repairing a pipe on Maple Street this "
    "Thursday, March 12. As a result, water will be shut off in our building from 9:00 a.m. until approximately "
    "2:00 p.m. I recommend filling a few containers with water the night before for drinking and cooking. If the "
    "repair finishes early, I will send a text message. Please also remember that the laundry room will be "
    "unavailable all day, since the machines need water to operate. I apologize for the inconvenience and "
    "appreciate your understanding.\n\nBest regards,\nMr. Alvarez, Building Manager",
    "questions": [
        Q("Why will the water be shut off?", "The city is fixing a pipe", "The building has a broken heater",
          "The laundry room is being rebuilt", "The residents did not pay the bill"),
        Q("What does Mr. Alvarez suggest residents do?", "Store some water in advance", "Move out for the day",
          "Call the city office", "Use the laundry room early"),
        Q("How will residents learn if the work ends early?", "By text message", "By a note on the door",
          "By a phone call", "By a letter in the mail"),
    ]})

add("reading", "passage", {"time": 540, "title": "The Silk Road", "text":
    "The Silk Road was not a single road but a vast network of trade routes that connected China with the "
    "Mediterranean world for more than a thousand years. Beginning around the second century BCE, merchants "
    "carried silk, spices, and precious metals westward, while horses, glassware, and wool traveled east. Few "
    "traders journeyed the entire distance. Instead, goods passed through many hands, with each merchant selling "
    "to the next at a profit, which meant that a bolt of silk might be many times more expensive by the time it "
    "reached Rome.\n\nThe exchange was not limited to goods. Religions such as Buddhism spread from India into "
    "Central Asia and China along these routes, and technologies like papermaking gradually moved west. "
    "Unfortunately, the same caravans also carried disease; many historians believe the plague that devastated "
    "Europe in the fourteenth century traveled along trade routes from Asia.\n\nThe network declined as sea "
    "routes became faster and cheaper, and as political changes made overland travel more dangerous.",
    "questions": [
        Q("What does the passage say about the Silk Road?", "It was a network of routes rather than one road",
          "It was built by a single emperor", "It connected only China and India", "It was used for less than a century"),
        Q("Why was silk so expensive in Rome?", "Many merchants added profit as it changed hands",
          "It was made from rare metals", "Roman law set a high price", "Only one trader carried it"),
        Q("Which of the following spread along the Silk Road according to the passage?", "Buddhism and papermaking",
          "Gunpowder and printing presses", "Tea and sugar", "Christianity and glassmaking"),
        Q("According to the passage, why did the Silk Road decline?", "Sea routes became faster and cheaper",
          "The silk supply ran out", "Disease killed all the merchants", "Horses became too expensive"),
        Q("The word \"devastated\" in paragraph 2 is closest in meaning to:", "severely damaged",
          "slowly informed", "greatly improved", "carefully studied"),
    ]})
add("reading", "passage", {"time": 540, "title": "Octopus intelligence", "text":
    "Octopuses are widely regarded as the most intelligent invertebrates. Despite having a lifespan of only one "
    "to two years in most species, they can solve puzzles, open screw-top jars, and even escape from tightly "
    "sealed aquarium tanks. Their intelligence is surprising because octopuses are solitary animals; they do not "
    "learn from parents, who usually die before the eggs hatch.\n\nMuch of an octopus's nervous system is "
    "located not in its brain but in its arms. Each arm contains clusters of neurons that allow it to taste, "
    "touch, and make simple movements without instructions from the central brain. Researchers think this "
    "distributed system lets an octopus handle many tasks at once.\n\nScientists also study the animal's ability "
    "to change color. Specialized skin cells let it blend into its surroundings within a fraction of a second, "
    "even though octopuses are thought to be colorblind. How they achieve this remains an open question.",
    "questions": [
        Q("Why is octopus intelligence described as surprising?", "They live briefly and do not learn from parents",
          "They have very large brains", "They live in groups", "They are closely related to humans"),
        Q("What is stated about the octopus's arms?", "They contain neurons that can act on their own",
          "They are controlled entirely by the brain", "They cannot sense taste", "They grow back each year"),
        Q("The word \"distributed\" in paragraph 2 is closest in meaning to:", "spread out",
          "very fast", "hidden", "damaged"),
        Q("What is still unknown about octopuses?", "How they match their surroundings despite being colorblind",
          "Whether they can solve puzzles", "How long they live", "Where they lay their eggs"),
        Q("According to the passage, how quickly can an octopus change its color?", "Within a fraction of a second",
          "Over several hours", "Only after it hatches", "Once every season"),
    ]})

# -------------------------------------------------------------- LISTENING
add("listening", "choose_response", {"audio": "Excuse me, do you know if the library is open on Sundays?",
    "questions": [Q("Choose the best response.", "Yes, it opens at noon on Sundays.", "I borrowed three books yesterday.",
                    "The library is very quiet.", "I usually study on Mondays.")]})
add("listening", "choose_response", {"audio": "I'm so sorry I'm late. My bus broke down on the way here.",
    "questions": [Q("Choose the best response.", "Don't worry, we've only just started.", "I take the bus every day.",
                    "The driver was very tall.", "Please sit by the window.")]})
add("listening", "choose_response", {"audio": "Would you mind helping me carry these boxes upstairs?",
    "questions": [Q("Choose the best response.", "Not at all, I'd be glad to.", "The boxes are made of cardboard.",
                    "I live on the second floor.", "Upstairs is where they keep the paper.")]})

add("listening", "conversation", {"audio": [
    {"s": "Student", "t": "Hi, Professor Lee. Do you have a minute? I wanted to talk about dropping my statistics class."},
    {"s": "Advisor", "t": "Of course. Is something wrong? You started the semester so enthusiastically."},
    {"s": "Student", "t": "I know. The problem is that I'm also working twenty hours a week, and the homework takes more time than I expected."},
    {"s": "Advisor", "t": "I see. Well, the deadline to drop without a penalty is this Friday. After that it appears on your transcript."},
    {"s": "Student", "t": "That's what worried me. But I still need the course to graduate."},
    {"s": "Advisor", "t": "Then dropping may not be your best option. The math department offers free tutoring in the evenings. Why don't you try that for two weeks first?"},
    {"s": "Student", "t": "That's a good idea. I didn't know about the tutoring. I'll go tomorrow night."}],
    "questions": [
        Q("Why does the student want to drop the class?", "He has too little time because of work", "He dislikes the professor",
          "He failed the first exam", "He already took a similar course"),
        Q("What does the advisor say about the deadline?", "Dropping after Friday will show on the transcript",
          "It was last week", "It can be extended by the student", "It only applies to seniors"),
        Q("What will the student probably do next?", "Try the free tutoring", "Drop the class on Friday",
          "Change his major", "Reduce his work hours"),
    ]})
add("listening", "conversation", {"audio": [
    {"s": "Maria", "t": "Did you get a chance to look at the survey results for our marketing project?"},
    {"s": "Jun", "t": "Yes, and they're a bit surprising. Most people said they'd rather buy online than in a store."},
    {"s": "Maria", "t": "Hmm. Our original plan focused on a pop-up shop downtown. Maybe we should rethink that."},
    {"s": "Jun", "t": "I was thinking the same. We could keep a small shop as a way to build the brand, but put most of the budget into the website."},
    {"s": "Maria", "t": "I like that. Let's draft a new outline tonight and show it to Professor Grant tomorrow."}],
    "questions": [
        Q("What did the survey reveal?", "Most respondents prefer shopping online", "Most people dislike pop-up shops",
          "The budget is too small", "The website is hard to use"),
        Q("What does Jun suggest?", "Spending most of the budget on the website", "Cancelling the project",
          "Opening several stores", "Surveying more people"),
        Q("What will the students do tonight?", "Write a revised outline", "Visit the shop downtown",
          "Meet Professor Grant", "Redo the survey"),
    ]})

add("listening", "announcement", {"audio":
    "Attention, students. The campus bookstore will change its hours beginning next week. On weekdays, the store "
    "will now open at nine a.m. instead of eight, but it will stay open until seven in the evening, two hours "
    "later than before. Saturday hours remain the same, ten to four. Also, the used textbook buyback program "
    "will run only during the final week of the semester, so be sure to bring your books by then. Students "
    "must show a valid ID to sell books. Thank you.",
    "questions": [
        Q("What change is announced for weekday hours?", "The store opens later and closes later",
          "The store opens earlier and closes earlier", "The store will close on Fridays", "Nothing changes on weekdays"),
        Q("When can students sell back used textbooks?", "During the final week of the semester", "Every Saturday",
          "Only in the first week", "Any time during the semester"),
        Q("What do students need to sell books?", "A valid ID", "A receipt", "A professor's note", "A bookstore card"),
    ]})
add("listening", "announcement", {"audio":
    "Good morning, passengers. This is an update about the downtown express train. Because of track repairs, "
    "express service between Central Station and Harbor Street is suspended this weekend. Local trains will "
    "continue to run, but the trip will take about fifteen minutes longer. Shuttle buses are available at "
    "Central Station for those who need to reach the airport. Tickets purchased for the express train remain "
    "valid on all local trains. We apologize for the inconvenience.",
    "questions": [
        Q("Why is the express service suspended?", "The tracks need repairs", "There is a shortage of drivers",
          "A holiday is being celebrated", "The airport is closed"),
        Q("How will local trains differ from the express?", "They take longer", "They cost more",
          "They skip Central Station", "They run only at night"),
        Q("What can passengers with express tickets do?", "Use them on local trains", "Get a refund at the airport",
          "Exchange them for bus passes", "Save them for next year"),
    ]})

add("listening", "academic_talk", {"audio":
    "Today I'd like to talk about how honeybees communicate. When a forager bee finds a good source of nectar, "
    "she returns to the hive and performs what's known as the waggle dance. The dance has a figure-eight "
    "pattern, and the middle part, where the bee waggles her body, contains the information. The angle of that "
    "waggle run, relative to vertical, tells the other bees the direction of the food compared with the sun. "
    "And the duration of the waggle tells them the distance: the longer the waggle, the farther away the "
    "flowers. Now, you might wonder what happens on a cloudy day when the sun is hidden. Interestingly, bees can "
    "detect polarized light in the sky, which still reveals where the sun is. Karl von Frisch received a Nobel "
    "Prize in 1973 for decoding this behavior, which many scientists consider one of the most sophisticated "
    "forms of communication in the animal kingdom outside of humans.",
    "questions": [
        Q("What is the main topic of the talk?", "How bees share information about food", "How bees build hives",
          "Why bees sting", "How honey is produced"),
        Q("What does the length of the waggle indicate?", "The distance to the food", "The quality of the nectar",
          "The number of bees needed", "The time of day"),
        Q("How can bees find direction on a cloudy day?", "By detecting polarized light", "By smelling flowers",
          "By following other hives", "By flying higher"),
        Q("Why does the professor mention Karl von Frisch?", "He won a Nobel Prize for explaining the behavior",
          "He invented the beehive", "He disagreed with other scientists", "He kept bees at the university"),
    ]})
add("listening", "academic_talk", {"audio":
    "Let's turn to a fascinating question in engineering: why has Roman concrete survived for two thousand "
    "years when modern concrete often cracks within decades? The Romans mixed lime with volcanic ash, "
    "especially in harbor structures, where the concrete was placed directly in seawater. You'd expect "
    "seawater to weaken it, but the opposite happened. Chemical reactions between the seawater and the ash "
    "produced rare minerals that grew inside tiny cracks and sealed them, almost like a self-healing process. "
    "Modern concrete, by contrast, is designed to be as inert as possible, and it relies on steel bars that "
    "eventually rust and expand, breaking the structure from within. Researchers are now experimenting with "
    "adding volcanic materials to modern mixes, hoping to make bridges and buildings last far longer.",
    "questions": [
        Q("What is the lecture mainly about?", "Why Roman concrete lasts so long", "How to build harbors",
          "The history of Roman cities", "The cost of modern construction"),
        Q("What effect did seawater have on Roman concrete?", "It helped form minerals that sealed cracks",
          "It dissolved the lime", "It made the concrete lighter", "It had no effect"),
        Q("According to the professor, what causes modern concrete to fail?", "Steel bars that rust and expand",
          "Too much volcanic ash", "Poor harbors", "Lack of lime"),
        Q("What are researchers trying to do now?", "Add volcanic materials to modern concrete",
          "Replace steel with wood", "Rebuild Roman harbors", "Make concrete in seawater only"),
    ]})

# ---------------------------------------------------------------- WRITING
add("writing", "build_sentence", {"time": 360, "items": [
    {"prompt": "A student asks about the assignment.", "sentence": "Could you tell me when the paper is due?"},
    {"prompt": "A friend explains why he is late.", "sentence": "He said that the train had been delayed."},
    {"prompt": "A professor describes the experiment.", "sentence": "The results were not what we had expected."},
    {"prompt": "A classmate offers help.", "sentence": "I would be happy to review your draft tonight."}]})
add("writing", "build_sentence", {"time": 360, "items": [
    {"prompt": "A tourist asks for directions.", "sentence": "Do you know how far the museum is from here?"},
    {"prompt": "A manager gives feedback.", "sentence": "The report would have been better if it had included more data."},
    {"prompt": "Two students compare notes.", "sentence": "She wondered whether the lecture would be recorded."},
    {"prompt": "A neighbor makes a request.", "sentence": "Please let me know if you need anything from the store."}]})
add("writing", "build_sentence", {"time": 360, "items": [
    {"prompt": "An advisor talks about courses.", "sentence": "Students who finish early may register for an extra class."},
    {"prompt": "A customer calls support.", "sentence": "I have not received the package that I ordered last week."},
    {"prompt": "A scientist summarizes a study.", "sentence": "What surprised the researchers most was how quickly the plants grew."},
    {"prompt": "A friend recommends a book.", "sentence": "It is the kind of story that stays with you for years."}]})

add("writing", "email", {"time": 420, "min_words": 80,
    "scenario": "You recently bought a pair of headphones online, but they stopped working after one week.",
    "instructions": "Write an email to the customer service department. Describe the problem, explain what you have already tried, and say what you would like them to do.",
    "checklist": ["Greeting and a clear subject/purpose", "Describes the problem with details", "Mentions what you tried",
                  "States the request politely", "Closing and name", "Grammar and spelling checked"],
    "model": "Dear Customer Service Team,\n\nI am writing about the wireless headphones (order #48213) that I purchased on your website on March 3. "
             "Unfortunately, the left earphone stopped producing sound after only one week of normal use. I have charged the "
             "headphones fully, reset them according to the manual, and tried connecting them to two different devices, but "
             "the problem remains.\n\nSince the product is still under warranty, I would like to request either a replacement "
             "or a full refund. Please let me know what information you need from me, and whether I should return the "
             "item by mail.\n\nThank you for your time. I look forward to your reply.\n\nSincerely,\nAlex Kim"})
add("writing", "email", {"time": 420, "min_words": 80,
    "scenario": "You are taking a history course, and you will miss the next class because of a medical appointment.",
    "instructions": "Write an email to your professor. Explain why you will be absent, ask how you can catch up, and offer to submit the homework early.",
    "checklist": ["Polite greeting (Dear Professor ...)", "States the reason briefly", "Asks how to catch up",
                  "Offers to submit homework early", "Thanks the professor", "Grammar and spelling checked"],
    "model": "Dear Professor Daniels,\n\nI am writing to let you know that I will not be able to attend class on Thursday because I have a "
             "medical appointment that could not be rescheduled. I apologize for any inconvenience.\n\nCould you please tell me "
             "which topics we will cover so that I can read the relevant chapters in advance? I would also be grateful if I "
             "could borrow the slides or notes afterward. In addition, I would be happy to submit this week's homework on "
             "Wednesday, before I miss the class.\n\nThank you very much for your understanding.\n\nBest regards,\nSofia Rossi"})

add("writing", "discussion", {"time": 600, "min_words": 100,
    "professor": "Today we will discuss remote work. Many companies now allow employees to work from home. Do you think this "
                 "trend will improve or harm productivity and workplace relationships in the long run? Post your opinion and "
                 "support it with reasons.",
    "students": [{"name": "Emma", "text": "I believe remote work improves productivity. Without long commutes and office interruptions, people can focus and finish tasks faster."},
                 {"name": "Daniel", "text": "I disagree. Teams need face-to-face contact to build trust and share ideas spontaneously, which is hard to do through screens."}],
    "checklist": ["Clear opinion in the first sentence", "At least two supporting reasons", "Responds to a classmate's idea",
                  "Specific example", "Linking words (however, therefore...)", "Grammar and spelling checked"],
    "model": "I agree with Emma that remote work can raise productivity, but I think Daniel raises an important concern. In my "
             "experience, working from home saves nearly two hours a day that would otherwise be spent commuting, and that time "
             "can be used for focused work or rest. However, relationships do suffer when colleagues never meet. A balanced "
             "approach, such as two or three office days each week, would give employees quiet time to concentrate while still "
             "allowing the informal conversations that build trust. Therefore, hybrid work is likely to be the best solution."})
add("writing", "discussion", {"time": 600, "min_words": 100,
    "professor": "In our unit on education, we are considering whether universities should require all students to take a "
                 "course in a foreign language. Some argue it broadens perspectives, while others think the time is better spent "
                 "on a student's major. What is your view?",
    "students": [{"name": "Priya", "text": "I think it should be required. Learning a language helps students understand other cultures and improves job prospects."},
                 {"name": "Lucas", "text": "Students already have heavy workloads. A required language course takes time away from subjects that matter for their careers."}],
    "checklist": ["Clear opinion in the first sentence", "At least two supporting reasons", "Responds to a classmate's idea",
                  "Specific example", "Linking words (however, therefore...)", "Grammar and spelling checked"],
    "model": "While I understand Lucas's concern about workload, I side with Priya. A language course teaches more than vocabulary; it "
             "trains students to think about communication in a different way. For example, when I studied Spanish, I became more "
             "aware of my own grammar and learned to listen more carefully. These skills are useful in any career. To address "
             "the workload issue, universities could offer flexible formats such as online or evening classes."})

# --------------------------------------------------------------- SPEAKING
add("speaking", "listen_repeat", {"sentences": [
    "Welcome to the campus tour.", "The library is located next to the science building.",
    "Please keep your belongings with you at all times.", "Students are encouraged to visit the career center.",
    "The tour will take approximately forty-five minutes.", "If you have any questions, feel free to ask."]})
add("speaking", "listen_repeat", {"sentences": [
    "Thank you for calling the front desk.", "Breakfast is served between seven and ten every morning.",
    "The swimming pool is open until nine o'clock tonight.", "You can request extra towels at any time.",
    "Check-out is at eleven, but we can store your luggage.", "We hope you enjoy your stay with us."]})

add("speaking", "interview", {"time": 45, "intro": "An interviewer will ask you four questions about your daily life and studies. Answer each one in about 45 seconds.",
    "questions": ["Tell me about the place where you grew up.", "What do you usually do to relax after a busy day?",
                  "Describe a teacher who has influenced you and explain why.", "Do you prefer studying alone or with other people? Why?"]})
add("speaking", "interview", {"time": 45, "intro": "An interviewer will ask you four questions about technology and society. Answer each one in about 45 seconds.",
    "questions": ["How has technology changed the way you learn?", "Some people say social media brings people closer. Do you agree?",
                  "Describe an app or tool that you use every day and why it is useful.", "Would you like to live in a city with many robots and automated services? Why or why not?"]})

# ------------------------------------------------------------- VOCABULARY
VOCAB = [
    ("abate", "to become less intense or widespread", "The storm began to abate by evening."),
    ("abstain", "to choose not to do something", "Patients should abstain from alcohol."),
    ("accumulate", "to gather or build up over time", "Dust accumulates on unused shelves."),
    ("adept", "very skilled at something", "She is adept at solving puzzles."),
    ("advocate", "to publicly support a cause or idea", "He advocates for cleaner energy."),
    ("ambiguous", "having more than one possible meaning", "The instructions were ambiguous."),
    ("ample", "more than enough", "We have ample time to finish."),
    ("arbitrary", "based on random choice, not reason", "The rule seemed arbitrary."),
    ("articulate", "to express clearly in words", "He could not articulate his fears."),
    ("assert", "to state firmly", "She asserted that the data was correct."),
    ("benevolent", "kind and generous", "A benevolent donor funded the library."),
    ("bias", "an unfair preference or prejudice", "The study showed a bias toward urban areas."),
    ("brevity", "shortness of time or expression", "The brevity of the speech surprised everyone."),
    ("candid", "honest and direct", "I appreciate your candid feedback."),
    ("coherent", "logical and consistent", "She gave a coherent explanation."),
    ("compelling", "very convincing or interesting", "The author makes a compelling argument."),
    ("comprehensive", "complete; including everything", "The report is comprehensive."),
    ("concise", "brief but clear", "Keep your summary concise."),
    ("consecutive", "following one after another", "It rained for five consecutive days."),
    ("controversial", "causing public disagreement", "The policy is highly controversial."),
    ("deduce", "to reach a conclusion by reasoning", "We can deduce the cause from the evidence."),
    ("deteriorate", "to become worse", "His health began to deteriorate."),
    ("diminish", "to make or become smaller", "Interest in the project diminished."),
    ("discrepancy", "a difference between things that should match", "There is a discrepancy in the figures."),
    ("diverse", "showing variety", "The campus has a diverse population."),
    ("dormant", "temporarily inactive", "The volcano has been dormant for centuries."),
    ("elaborate", "detailed and complicated; to add detail", "Could you elaborate on that point?"),
    ("eloquent", "fluent and persuasive in speech", "She gave an eloquent speech."),
    ("emerge", "to come out or become known", "New evidence emerged last week."),
    ("empirical", "based on observation or experiment", "The theory needs empirical support."),
    ("enhance", "to improve the quality of", "Exercise can enhance memory."),
    ("ephemeral", "lasting a very short time", "Fame can be ephemeral."),
    ("exacerbate", "to make a problem worse", "Stress can exacerbate headaches."),
    ("explicit", "stated clearly and in detail", "The rules are explicit."),
    ("feasible", "possible to do", "The plan is not financially feasible."),
    ("fluctuate", "to change frequently", "Prices fluctuate throughout the year."),
    ("fundamental", "basic and essential", "Freedom is a fundamental right."),
    ("hinder", "to make progress difficult", "Bad weather hindered the rescue."),
    ("hypothesis", "a proposed explanation to be tested", "The experiment tested her hypothesis."),
    ("implicit", "suggested but not directly stated", "There was an implicit warning in his tone."),
    ("inevitable", "certain to happen", "Change is inevitable."),
    ("inherent", "existing as a natural part of something", "Risk is inherent in investing."),
    ("integrate", "to combine into a whole", "Schools integrate technology into lessons."),
    ("meticulous", "very careful about details", "He is meticulous about his notes."),
    ("mitigate", "to make less severe", "Trees help mitigate noise."),
    ("negligible", "so small it is not important", "The difference is negligible."),
    ("obsolete", "no longer used because newer things exist", "Floppy disks are obsolete."),
    ("pragmatic", "practical rather than idealistic", "She took a pragmatic approach."),
    ("prevalent", "widespread at a given time", "Flu is prevalent in winter."),
    ("profound", "very deep or intense", "The book had a profound effect on me."),
    ("reluctant", "unwilling and hesitant", "He was reluctant to speak."),
    ("scrutinize", "to examine very carefully", "Auditors scrutinize every record."),
    ("subtle", "not obvious; delicate", "There is a subtle difference in color."),
    ("sustain", "to keep going over time", "Farmers need water to sustain crops."),
    ("tangible", "real enough to be touched or measured", "There are tangible benefits."),
    ("trivial", "of little importance", "Don't worry about trivial details."),
    ("ubiquitous", "present everywhere", "Smartphones are ubiquitous."),
    ("undermine", "to weaken gradually", "Rumors undermined her confidence."),
    ("viable", "capable of working successfully", "Solar power is a viable option."),
    ("volatile", "likely to change suddenly", "The market is volatile."),
]
