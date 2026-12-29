import os
import re
from difflib import SequenceMatcher, get_close_matches

from flask import Flask, jsonify, request, render_template_string

app = Flask(__name__)

RECORDS = [
    {
        "category": 'Overview',
        "question": 'What is thyroid gland?',
        "keywords": 'thyroid gland neck butterfly hormone',
        "answer": 'The thyroid is a small butterfly-shaped gland located at the front of the neck. It produces hormones that help regulate how the body uses energy.',
        "source": 'NIDDK',
        "url": 'https://www.niddk.nih.gov/health-information/endocrine-diseases',
    },
    {
        "category": 'Hypothyroidism',
        "question": 'What is hypothyroidism?',
        "keywords": 'hypothyroidism underactive thyroid low hormone',
        "answer": 'Hypothyroidism occurs when the thyroid gland does not produce enough thyroid hormones. Possible symptoms include tiredness, weight gain, feeling cold, constipation and dry skin.',
        "source": 'NIDDK',
        "url": 'https://www.niddk.nih.gov/health-information/endocrine-diseases/hypothyroidism',
    },
    {
        "category": 'Hyperthyroidism',
        "question": 'What is hyperthyroidism?',
        "keywords": 'hyperthyroidism overactive thyroid high hormone',
        "answer": 'Hyperthyroidism occurs when the thyroid gland produces more thyroid hormones than the body needs. Possible symptoms include weight loss, a fast or irregular heartbeat, heat intolerance, sweating and nervousness.',
        "source": 'NIDDK',
        "url": 'https://www.niddk.nih.gov/health-information/endocrine-diseases/hyperthyroidism',
    },
    {
        "category": 'Symptoms',
        "question": 'What are the symptoms of thyroid problems?',
        "keywords": 'symptoms signs thyroid tiredness weight cold heat sweating constipation heartbeat',
        "answer": 'Thyroid-related symptoms may include tiredness, changes in temperature tolerance, constipation, sweating, weight changes and changes in heartbeat. These can have other causes, so testing is needed.',
        "source": 'NIDDK',
        "url": 'https://www.niddk.nih.gov/health-information/endocrine-diseases',
    },
    {
        "category": 'Causes',
        "question": 'What causes thyroid problems?',
        "keywords": 'causes reason thyroid autoimmune iodine inflammation genetics',
        "answer": 'Thyroid conditions can have different causes, including autoimmune conditions, thyroid inflammation and too little or too much iodine.',
        "source": 'NIDDK',
        "url": 'https://www.niddk.nih.gov/health-information/endocrine-diseases',
    },
    {
        "category": 'TSH Test',
        "question": 'What is TSH test?',
        "keywords": 'tsh test thyroid stimulating hormone blood test',
        "answer": 'TSH stands for thyroid-stimulating hormone. A TSH blood test is commonly used to assess thyroid function. Results need interpretation by a healthcare professional.',
        "source": 'NIDDK',
        "url": 'https://www.niddk.nih.gov/health-information/diagnostic-tests/thyroid-tests',
    },
    {
        "category": 'T3 and T4',
        "question": 'What are T3 and T4?',
        "keywords": 't3 t4 thyroid hormones blood test',
        "answer": 'T3 and T4 are thyroid hormones. Blood tests may measure these hormones along with TSH to help assess thyroid function.',
        "source": 'NIDDK',
        "url": 'https://www.niddk.nih.gov/health-information/diagnostic-tests/thyroid-tests',
    },
    {
        "category": 'Diet',
        "question": 'What food is good for thyroid health?',
        "keywords": 'diet food nutrition iodine healthy eating thyroid',
        "answer": 'A balanced diet supports general health. Iodine is important for thyroid hormone production, but excessive iodine can also cause thyroid problems. Ask a doctor before taking iodine supplements.',
        "source": 'NIH',
        "url": 'https://ods.od.nih.gov/factsheets/Iodine-HealthProfessional/',
    },
    {
        "category": 'Lifestyle',
        "question": 'How to maintain thyroid health?',
        "keywords": 'lifestyle healthy habits sleep exercise thyroid health',
        "answer": 'General healthy habits include balanced nutrition, adequate sleep and regular physical activity. People with symptoms or a thyroid condition should follow medical advice.',
        "source": 'NHS',
        "url": 'https://www.nhs.uk/conditions/thyroiditis/',
    },
    {
        "category": 'Medication',
        "question": 'Can I take thyroid medicine?',
        "keywords": 'medicine medication tablet dosage prescription treatment',
        "answer": "Thyroid medicines should only be used according to a qualified healthcare professional's prescription. Do not start, stop or change a dose on your own.",
        "source": 'NIDDK',
        "url": 'https://www.niddk.nih.gov/health-information/endocrine-diseases/hypothyroidism',
    },
    {
        "category": 'Medical Help',
        "question": 'When should I consult a doctor?',
        "keywords": 'doctor consult medical help hospital specialist thyroid',
        "answer": 'Consult a qualified healthcare professional if you have persistent symptoms, a neck lump, questions about test results or concerns about your medicines.',
        "source": 'NHS',
        "url": 'https://www.nhs.uk/conditions/thyroiditis/',
    },
    {
        "category": 'Thyroid Tests',
        "question": 'How is thyroid tested?',
        "keywords": 'thyroid diagnosis testing blood test tsh t3 t4',
        "answer": 'Thyroid function is commonly assessed through blood tests such as TSH and, when appropriate, T4 and T3.',
        "source": 'NIDDK',
        "url": 'https://www.niddk.nih.gov/health-information/diagnostic-tests/thyroid-tests',
    },
]

EMERGENCY_WORDS = [
    "chest pain", "difficulty breathing", "trouble breathing",
    "cannot breathe", "can't breathe", "cant breathe",
    "unconscious", "seizure",
    "நெஞ்சு வலி", "மூச்சு விட முடியவில்லை", "மூச்சுத் திணறல்",
]

MEDICINE_WORDS = ["medicine", "medication", "tablet", "dosage", "dose", "prescription"]

STOP_WORDS = set(
    "a an the is are am was what how when where why which who do does can could "
    "should would i my me you of for to in on and or with about tell explain "
    "please have has be it good".split()
)


def normalize_text(text):
    # Keep English letters, digits and the Tamil Unicode block
    text = re.sub(r"[^a-z0-9\u0b80-\u0bff\s]", " ", str(text).lower())
    return " ".join(text.split())


def reply(answer, source="NIDDK", url="https://www.niddk.nih.gov/health-information/endocrine-diseases"):
    return {"answer": answer, "source": source, "url": url}


def find_answer(question):
    q = normalize_text(question)
    if not q:
        return reply("Please enter a question.", "Help")

    # Normalize the phrases too, so that "can't breathe" matches
    if any(normalize_text(word) in q for word in EMERGENCY_WORDS):
        return reply(
            "This may require urgent medical attention. Call 112 or visit the "
            "nearest emergency department now. Do not wait for a chatbot response.",
            "India Emergency Services", "https://112.gov.in/")

    if any(word in q for word in MEDICINE_WORDS):
        return reply(
            "I cannot recommend medicines or dosages. Please consult a qualified "
            "healthcare professional. Do not change prescribed medication based on "
            "chatbot advice.",
            url="https://www.niddk.nih.gov/health-information/endocrine-diseases/hypothyroidism")

    if re.search(r"[\u0b80-\u0bff]", q):
        return reply(
            "மன்னிக்கவும், தற்போது ஆங்கிலத்தில் கேட்கப்படும் கேள்விகளுக்கு மட்டுமே "
            "பதிலளிக்க முடியும்.", "Help")

    # Ignore filler words, then match the remaining words against the keywords.
    # get_close_matches tolerates small spelling mistakes.
    words = set(q.split()) - STOP_WORDS
    topic = words - {"thyroid"}
    if not topic and "thyroid" in words:
        row = RECORDS[0]
        return reply(row["answer"], row["source"], row["url"])

    def score(row):
        keywords = normalize_text(row["keywords"] + " " + row["question"]).split()
        hits = sum(bool(get_close_matches(word, keywords, 1, 0.8)) for word in topic)
        similarity = SequenceMatcher(None, q, normalize_text(row["question"])).ratio()
        return hits / max(1, len(topic)), similarity

    best_record = max(RECORDS, key=score)
    if score(best_record)[0] >= 0.5:
        return reply(best_record["answer"], best_record["source"], best_record["url"])

    return reply(
        "Sorry, I could not find a suitable answer. You can ask about "
        "hypothyroidism, hyperthyroidism, thyroid symptoms, TSH, T3, T4, diet "
        "or thyroid tests.")


PAGE = r"""
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport"
content="width=device-width, initial-scale=1.0">
<title>Thyroid Health Assistant</title>
<style>
:root {
    --bg: #eaf3fb;
    --panel: #ffffff;
    --text: #17324d;
    --bot: #e5f1fb;
    --user: #126ca2;
    --line: #c9deef;
}
body.dark {
    --bg: #101b2a;
    --panel: #1b2b3e;
    --text: #edf5ff;
    --bot: #263d55;
    --user: #176d9f;
    --line: #38516b;
}
* {
       box-sizing: border-box;
}
body {
    margin: 0;
       padding: 15px;
       background: var(--bg);
       color: var(--text);
       font-family: Arial, sans-serif;
}
main {
    max-width: 900px;
    height: 95vh;
    margin: auto;
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: 18px;
    display: flex;
    flex-direction: column;
    overflow: hidden;
}
header {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
    padding: 15px;
    background: #126ca2;
    color: white;
}
h2 {
       font-size: 20px;
       flex: 1;
       margin: 0;
}
button {
    border: none;
    border-radius: 18px;
    padding: 10px 13px;
    cursor: pointer;
    background: var(--panel);
    color: var(--text);
    font-size: 13px;
}
header button {
    background: white;
    color: #126ca2;
}
.notice {
    padding: 10px;
    margin: 0;
    background: #fff4d8;
    color: #624a12;
    font-size: 13px;
}
#chat {
    flex: 1;
    overflow-y: auto;
    padding: 15px;
    display: flex;
    flex-direction: column;
    gap: 12px;
}
.msg {
    max-width: 85%;
    padding: 12px;
    border-radius: 14px;
    line-height: 1.5;
    overflow-wrap: anywhere;
}
.bot {
    align-self: flex-start;
    background: var(--bot);
    color: var(--text);
}
.user {
    align-self: flex-end;
       background: var(--user);
       color: white;
}
.source {
    display: block;
    margin-top: 9px;
    font-size: 12px;
}
.source a {
    color: inherit;
}
#quick {
    display: flex;
    gap: 8px;
    padding: 10px;
    overflow-x: auto;
    border-top: 1px solid var(--line);
}
#quick button {
    white-space: nowrap;
    border: 1px solid var(--line);
}
#faq {
    padding: 10px;
    border-top: 1px solid var(--line);
}
details {
    padding: 5px;
}
.faq-item {
    padding: 5px;
    font-size: 13px;
}
form {
    display: flex;
    gap: 8px;
    padding: 12px;
    border-top: 1px solid var(--line);
}
input {
    flex: 1;
    min-width: 0;
    padding: 12px;
    border: 1px solid var(--line);
    border-radius: 22px;
    font-size: 14px;
    background: var(--panel);
    color: var(--text);
}
#send {
    background: #126ca2;
    color: white;
}
#send:disabled {
    opacity: 0.5;
    cursor: not-allowed;
}
footer {
    text-align: center;
    padding: 8px;
    font-size: 11px;
}
@media(max-width:600px) {
       body {
           padding: 0;
       }
       main {
           height: 100dvh;
           border-radius: 0;
       }
       .msg {
           max-width: 95%;
       }
}
</style>
</head>
<body>
<main>
<header>
<h2 id="heading">
Thyroid Health Assistant
</h2>
<button id="lang">தமிழ்</button>
<button id="theme">Dark Mode</button>
<button id="clear">Clear Chat</button>
</header>
<p class="notice" id="notice">
Educational information only. This chatbot does not
diagnose diseases or prescribe medicines.
</p>
<div id="chat" aria-live="polite"></div>
<div id="quick"></div>
<section id="faq">
<details>
<summary id="faqtitle">
Frequently Asked Questions
</summary>
<div id="faqcontent">
<div class="faq-item">
What is hypothyroidism?
</div>
<div class="faq-item">
What is hyperthyroidism?
</div>
<div class="faq-item">
What is TSH?
</div>
<div class="faq-item">
What are T3 and T4?
</div>
<div class="faq-item">
What causes thyroid problems?
</div>
</div>
</details>
</section>
<form id="form">
<input
id="question"
type="text"
maxlength="400"
placeholder="Ask your thyroid question..."
autocomplete="off"
>
<button id="voice" type="button">
🎙️
</button>
<button id="send" type="submit">
Send
</button>
</form>
<footer>
Thyroid Health Assistant | Educational Purpose Only
</footer>
</main>
<script>
const $ = id => document.getElementById(id);
const chat = $("chat");
const input = $("question");
let tamil = false;
let busy = false;
// Quick Questions
const questions = [
[
"What is hypothyroidism?",
"Hypothyroidism என்றால் என்ன?"
],
[
"What is hyperthyroidism?",
"Hyperthyroidism என்றால் என்ன?"
],
[
"What is TSH?",
"TSH என்றால் என்ன?"
],
[
"What are thyroid symptoms?",
"தைராய்டு அறிகுறிகள் என்ன?"
],
[
"What is thyroid diet?",
"தைராய்டு உணவு முறை என்ன?"
],
[
"When should I consult a doctor?",
"எப்போது மருத்துவரை அணுக வேண்டும்?"
]
];
// Add Chat Message
function addMessage(text, type, source=null) {
       let message = document.createElement("div");
       message.className = "msg " + type;
       message.textContent = text;
       if (source) {
             let s = document.createElement("span");
             s.className = "source";
             s.append(
                 "Source: " + source.name + " | "
             );
             let a = document.createElement("a");
             a.href = source.url;
             a.target = "_blank";
             a.rel = "noopener noreferrer";
             a.textContent = "Read Medical Reference";
             s.append(a);
             message.append(s);
       }
       chat.append(message);
       chat.scrollTop = chat.scrollHeight;
}
// Welcome Message
function welcome() {
       chat.textContent = "";
       addMessage(
             tamil
             ? "வணக்கம்! தைராய்டு தொடர்பான பொதுவான கேள்விகளைக் கேளுங்கள்."
             : "Hello! Welcome to Thyroid Health Assistant. Ask your thyroid-related educational questions.",
             "bot"
       );
}
// Quick Question Buttons
function createQuickQuestions() {
       $("quick").textContent = "";
       questions.forEach(q => {
             let button = document.createElement("button");
             button.type = "button";
             button.textContent = q[tamil ? 1 : 0];
             button.onclick = () => askQuestion(q[0]);
             $("quick").append(button);
       });
}
// Send Question
async function askQuestion(question) {
       question = question.trim();
       if (!question || busy) return;
       busy = true;
       $("send").disabled = true;
       addMessage(question, "user");
       input.value = "";
       try {
           const response = await fetch("/chat", {
                 method: "POST",
                 headers: {
                     "Content-Type": "application/json"
                 },
                 body: JSON.stringify({
                     message: question
                 })
           });
           if (!response.ok) {
                 throw new Error("Server response error");
           }
           const data = await response.json();
           addMessage(
                 data.answer,
                 "bot",
                 {
                     name: data.source,
                     url: data.url
                 }
           );
       }
       catch (error) {
           addMessage(
                 "Unable to connect to chatbot server. Please try again.",
                 "bot"
           );
       }
       finally {
           busy = false;
           $("send").disabled = false;
           input.focus();
       }
}
// Form Submit
$("form").addEventListener("submit", function(event) {
       event.preventDefault();
       askQuestion(input.value);
});
// Clear Chat
$("clear").onclick = welcome;
// Dark and Light Mode
$("theme").onclick = function() {
       document.body.classList.toggle("dark");
       $("theme").textContent =
           document.body.classList.contains("dark")
           ? "Light Mode"
           : "Dark Mode";
};
// Tamil and English Interface
$("lang").onclick = function() {
       tamil = !tamil;
       $("lang").textContent =
           tamil ? "English" : "தமிழ்";
       $("heading").textContent =
           tamil
           ? "தைராய்டு சுகாதார உதவியாளர்"
           : "Thyroid Health Assistant";
       $("notice").textContent =
           tamil
           ? "இது பொதுவான கல்வித் தகவல்களை மட்டுமே வழங்கும். நோயறிதல் அல்லது மருந்துப் பரிந்துரை செய்யாது."
           : "Educational information only. This chatbot does not diagnose diseases or prescribe medicines.";
       $("faqtitle").textContent =
           tamil
           ? "அடிக்கடி கேட்கப்படும் கேள்விகள்"
           : "Frequently Asked Questions";
       input.placeholder =
           tamil
           ? "தைராய்டு கேள்வியை எழுதுங்கள்..."
           : "Ask your thyroid question...";
       $("send").textContent =
           tamil ? "அனுப்பு" : "Send";
       createQuickQuestions();
};
// Voice Input
$("voice").onclick = function() {
       const SpeechRecognition =
           window.SpeechRecognition ||
           window.webkitSpeechRecognition;
       if (!SpeechRecognition) {
           addMessage(
               "Voice input is not supported in this browser. Please type your question.",
               "bot"
           );
           return;
       }
       const recognition = new SpeechRecognition();
       recognition.lang = tamil ? "ta-IN" : "en-IN";
       recognition.continuous = false;
       recognition.interimResults = false;
       recognition.onresult = function(event) {
            input.value =
                event.results[0][0].transcript;
       };
       recognition.onerror = function() {
            addMessage(
                "Voice input unavailable. Please type your question.",
                "bot"
            );
       };
       recognition.start();
};
// Initialize
createQuickQuestions();
welcome();
</script>
</body>
</html>
"""


@app.route("/")
def home():
    return render_template_string(PAGE)


@app.route("/chat", methods=["POST"])
def chat_route():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        data = {}
    message = str(data.get("message", "")).strip()[:400]
    if not message:
        return jsonify(reply("Please enter a question.", "Help")), 400
    return jsonify(find_answer(message))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
