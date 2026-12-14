"""BriefReady analysis engine.

Rule-based and deterministic on purpose: no AI model, no network calls.
Every Confirmed or Unclear point is tied to a phrase that exists in the
pasted request, so the tool cannot invent a requirement.

Public entry point: ``analyze(text) -> dict``.
"""

import re
import unicodedata
from bisect import bisect_right

from django.utils.html import escape
from django.utils.safestring import mark_safe

from . import multilingual as ml
from .i18n import identity, translator

# --------------------------------------------------------------------------
# Categories (the 10 decision checks) in priority order.
# tier: High / Medium / Low, used to sort the client questions.
# --------------------------------------------------------------------------

CATEGORIES = [
    {
        "key": "features",
        "name": "Key features",
        "tier": "High",
        "missing_title": "What the product must do is not stated",
        "missing_why": "No specific feature or requirement was found in the request.",
        "q_missing": "What should the {deliverable} let people do? Please list the must-have features (for example login, payments, forms, an admin area).",
        "q_unclear": "You wrote {terms}. Which exact features are included in the first version?",
    },
    {
        "key": "pages",
        "name": "Pages / screens",
        "tier": "High",
        "missing_title": "Number and list of pages or screens not stated",
        "missing_why": "The request gives no page count and names no pages.",
        "q_missing": "How many pages or screens do you need, and which ones (for example Home, About, Contact)?",
        "q_unclear": "You wrote {terms}. Can you give the exact number and list of pages or screens?",
    },
    {
        "key": "deadline",
        "name": "Deadline",
        "tier": "High",
        "missing_title": "No delivery date or timeframe stated",
        "missing_why": "No date, duration or deadline was found.",
        "q_missing": "What is the final delivery date, and are there milestones before it?",
        "q_unclear": "You wrote {terms}. What exact date does it need to be delivered by?",
    },
    {
        "key": "done",
        "name": "Definition of done",
        "tier": "High",
        "missing_title": "How the work will be accepted is not stated",
        "missing_why": "No acceptance condition or completion test was found.",
        "q_missing": "How will we both agree the work is finished (for example a list of features that must work, or your written approval)?",
        "q_unclear": "You wrote {terms}. What specific checks must pass before you accept the work?",
    },
    {
        "key": "content",
        "name": "Content owner",
        "tier": "Medium",
        "missing_title": "Who provides text, images and logo is not stated",
        "missing_why": "The request does not say who supplies the content.",
        "q_missing": "Who will provide the text, images and logo - you or me - and by when?",
        "q_unclear": "Content is mentioned ({terms}) but not who supplies it. Who provides it, and by when?",
    },
    {
        "key": "budget",
        "name": "Budget",
        "tier": "Medium",
        "missing_title": "No budget or price stated",
        "missing_why": "No amount or range was found.",
        "q_missing": "What is your budget for this project?",
        "q_unclear": "You wrote {terms}. What is the budget figure or range?",
    },
    {
        "key": "platform",
        "name": "Platform / hosting",
        "tier": "Medium",
        "missing_title": "Platform, technology and hosting not stated",
        "missing_why": "No technology, device target or hosting detail was found.",
        "q_missing": "Where should it run and be hosted (web, Android, iOS)? Do you already have a domain, hosting, or a required technology?",
        "q_unclear": "You mentioned {terms}. Which exact platforms, devices or technology are required?",
    },
    {
        "key": "design",
        "name": "Design / branding",
        "tier": "Low",
        "missing_title": "No design direction stated",
        "missing_why": "No colours, logo, mockup or design reference was found.",
        "q_missing": "Do you have a logo, brand colours or example designs I should follow?",
        "q_unclear": "You wrote {terms}. Can you share 2-3 examples you like, or describe the colours and style?",
    },
    {
        "key": "revisions",
        "name": "Revisions / support",
        "tier": "Low",
        "missing_title": "Number of revisions or after-delivery support not stated",
        "missing_why": "No revision rounds or support period were found.",
        "q_missing": "How many rounds of changes are included, and is support needed after delivery?",
        "q_unclear": "You wrote {terms}. How many rounds of changes do you expect?",
    },
    {
        "key": "decision",
        "name": "Decision maker",
        "tier": "Low",
        "missing_title": "Who approves the work is not stated",
        "missing_why": "The request does not say who gives final approval or is the contact person.",
        "q_missing": "Who is the single person who gives final approval and answers my questions?",
        "q_unclear": "You wrote {terms}. Who exactly gives final approval?",
    },
]
CAT = {c["key"]: c for c in CATEGORIES}

DELIVERABLE_GROUP = {
    "key": "deliverable",
    "name": "Deliverable type",
    "tier": "High",
    "missing_title": "What should be delivered is not stated",
    "missing_why": "No deliverable such as website, app or logo was found.",
    "q_missing": "What exactly should I deliver (website, mobile app, logo, something else)?",
    "q_unclear": "",
}
GROUPS = [DELIVERABLE_GROUP] + CATEGORIES
GROUP = {g["key"]: g for g in GROUPS}

# --------------------------------------------------------------------------
# Patterns
# --------------------------------------------------------------------------

F = re.I
NUM = r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty)"
MONTH = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|"
    r"sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
)
WEEKDAY = r"(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)"
COLOUR = r"(?:red|blue|green|yellow|orange|purple|black|white|grey|gray|pink|teal|navy|maroon|gold|brown|violet)"


def rx(pattern):
    return re.compile(pattern, F)


def alt(words):
    return "|".join(sorted(words, key=len, reverse=True))


DELIVERABLES = rx(
    r"\b(?:"
    + alt(
        [
            r"web\s?apps?", r"web\s?applications?", r"web\s?sites?", r"landing\s+pages?",
            r"mobile\s+apps?", r"android\s+apps?", r"ios\s+apps?", r"iphone\s+apps?",
            r"apps?", r"applications?", r"e-?commerce\s+(?:store|site|website|shop)",
            r"online\s+(?:store|shop)", r"portfolio", r"logos?", r"brand\s+identity",
            r"dashboards?", r"rest\s+apis?", r"apis?", r"chatbots?", r"bots?", r"plugins?",
            r"games?", r"saas", r"prototypes?", r"reports?", r"videos?", r"presentations?",
            r"posters?", r"brochures?", r"software", r"(?:erp|crm|lms|attendance|booking|inventory|management)\s+systems?",
            r"systems?", r"erp", r"crm", r"portals?", r"marketplace",
        ]
    )
    + r")\b"
)

# ---- pages -----------------------------------------------------------------
PAGES_CONFIRM = [
    rx(rf"\b{NUM}[-\s]+(?:pages?|screens?|sections?|views?)\b"),
    rx(r"\bsingle[-\s]page\b|\bone[-\s]?pager\b"),
    rx(
        r"\b(?:home\s?page|home|about(?:\s+us)?|contact(?:\s+us)?|pricing|services?|products?|"
        r"portfolio|blog|faq|gallery|login|checkout|team|careers?|shop|booking|testimonials?|"
        r"privacy|terms|schedule|events?|menu|news|resources?|donate|registration|apply)\s+page\b"
    ),
    rx(r"\bpages?\s*(?::|-|including|include[sd]?|such as|are|like)\s+[^.;\n]{3,100}"),
]
PAGES_MENTION = rx(r"\b(?:(?<!landing\s)pages?|screens?|multi[-\s]?page)\b")

# ---- features --------------------------------------------------------------
SUBJ = (
    r"(?:it|they|users?|customers?|visitors?|admins?|administrators?|members|students|patients|"
    r"buyers|sellers|people|teachers?|parents|doctors?|drivers?|vendors?|employees|managers?|staff|owners?|(?:the\s+)?(?:web\s?site|site|web\s?app|app|application|system|"
    r"platform|page|store|shop|portal|dashboard|software|tool))"
)
MODAL = r"(?:must|should|needs?\s+to|has\s+to|have\s+to|can|could|will|shall)"
NOT_FEATURE = (
    r"(?!(?:also\s+)?(?:be\s+able\s+to\s+)?(?:provide|send|share|give|supply|pay|review|approve|write|handle|"
    r"deliver|prepare|check|decide|look|feel|cost|take|be\s+(?:done|ready|delivered|finished|completed|"
    r"live|launched|built|developed|designed|hosted|deployed)\b|be\s+(?!able\b)\w+)\b)"
)
FEATURE_CLAUSE = [
    rx(rf"\b{SUBJ}\s+{MODAL}\s+{NOT_FEATURE}(?:also\s+)?(?:be\s+able\s+to\s+)?[^.;\n]{{3,100}}"),
    rx(r"\b(?:including|featuring|features?\s*(?::|-|like|such as|include[sd]?|are))\s+[^.;\n]{3,100}"),
    rx(
        r"\b(?:teachers?|parents|students|users?|customers?|visitors?|patients|doctors?|drivers?|vendors?|"
        r"sellers?|buyers?|employees|managers?|admins?|members)\s+(?:get|gets|mark|marks|see|sees|view|views|book|books|"
        r"upload|uploads|pay|pays|order|orders|track|tracks|receive|receives|submit|submits|search|searches)\b[^.;\n]{3,100}"
    ),
    rx(r"\b(?:that|which)\s+(?:answers?|books?|sends?|tracks?|shows?|lets?|allows?|helps?|manages?|generates?|collects?|notifies|displays?)\s+[^.;\n]{3,100}"),
]
FEATURE_KW = rx(
    r"\b(?:"
    + alt(
        [
            r"log[-\s]?in", r"sign[-\s]?up", r"sign[-\s]?in", r"registration", r"user accounts?",
            r"user profiles?", r"payments?(?:\s+gateway)?", r"online payments?", r"checkout",
            r"shopping cart", r"cart", r"search(?:\s+bar|\s+function(?:ality)?)?", r"bookings?",
            r"appointments?", r"reservations?", r"contact form", r"enquiry form", r"inquiry form",
            r"admin(?:istrator)?\s+(?:panel|dashboard|area|login)", r"live chat", r"chat\s+(?:feature|function(?:ality)?|support)", r"registration form",
            r"blog", r"gallery", r"notifications?", r"(?:file|image|photo|document)\s+uploads?",
            r"uploads?", r"newsletter", r"comments?", r"reviews?", r"ratings?", r"multi[-\s]?language",
            r"multilingual", r"dark mode", r"analytics", r"invoic(?:e|es|ing)", r"inventory",
            r"order tracking", r"google maps?", r"wishlist", r"filters?", r"filtering", r"cms",
            r"email notifications?", r"sms", r"whatsapp(?:\s+integration)?",
        ]
    )
    + r")\b"
)
FEATURES_MENTION = rx(r"\bfeatures?\b|\bfunctionalit(?:y|ies)\b")

# ---- deadline ---------------------------------------------------------------
DEADLINE_CONFIRM = [
    rx(rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s+(?:of\s+)?{MONTH}\b(?:\s*,?\s*\d{{4}})?"),
    rx(rf"\b{MONTH}\.?\s+\d{{1,2}}(?:st|nd|rd|th)?\b(?:\s*,?\s*\d{{4}})?"),
    rx(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b"),
    rx(r"\b\d{4}-\d{2}-\d{2}\b"),
    rx(rf"\b(?:by|before|until)\s+(?:early\s+|mid[-\s]|late\s+)?{MONTH}\b(?:\s+\d{{4}})?"),
    rx(rf"\b(?:within|in|inside|under)\s+(?:the\s+next\s+|about\s+|around\s+)?(?:a|an|{NUM})\s*(?:hours?|days?|weeks?|months?)\b"),
    rx(rf"\b(?:by|before|until|on|this|next)\s+{WEEKDAY}\b"),
]
DEADLINE_MENTION = rx(r"\b(?:deadline|timeline|turnaround|schedule|due date|launch date)\b")

# ---- definition of done -------------------------------------------------------
DONE_CONFIRM = [
    rx(r"\b(?:done|complete|completed|finished|accepted|ready|signed[-\s]off)\s+(?:when|once|after|if)\b[^.;\n]{3,100}"),
    rx(r"\bacceptance criteria\b[^.;\n]{0,80}"),
    rx(r"\bsuccess\s+(?:is|means|will be|criteria)\b[^.;\n]{3,80}"),
    rx(r"\bwill be (?:considered|deemed)\s+(?:done|complete|finished|accepted)\b[^.;\n]{0,60}"),
    rx(r"\buntil\s+(?:i|we|the client|you)\s+(?:approve|accept|sign)\b[^.;\n]{0,40}"),
]
DONE_MENTION = rx(r"\b(?:acceptance|approval|sign[-\s]?off|handover|handoff|testing|tested|final version)\b")

# ---- content ------------------------------------------------------------------
CONTENT_WORDS = r"(?:content|text|copy|images?|photos?|pictures?|logos?|videos?|material|data|assets|lists?|details|information|files|documents)"
CONTENT_CONFIRM = [
    rx(
        rf"\b(?:i|we|you|client)(?:'ll|\s+will|\s+shall|\s+can|\s+should)?\s+(?:will\s+)?"
        rf"(?:provide|send|share|supply|give|write|prepare|create|source)\s+(?:you\s+|me\s+)?(?:the\s+|all\s+(?:the\s+)?|my\s+|our\s+)?{CONTENT_WORDS}\b"
    ),
    rx(rf"\b{CONTENT_WORDS}\s+(?:will be|is|are|to be)\s+(?:provided|supplied|sent|shared|written|ready)\b"),
    rx(rf"\b(?:i|we)\s+(?:have|already have)\s+(?:the\s+|all\s+(?:the\s+)?)?{CONTENT_WORDS}\b"),
    rx(r"\bcopywriting\s+(?:is\s+)?(?:included|not included|needed)\b"),
    rx(r"\b(?:i|we)(?:'ll|\s+will)\s+(?:share|send|provide|give)\s+(?:it|them|that|those|everything|the\s+rest)\b"),
]
CONTENT_MENTION = rx(r"\b(?:content|images?|photos?|pictures?|videos?|copywriting)\b")

# ---- budget ---------------------------------------------------------------------
BUDGET_CONFIRM = [
    rx(r"\b(?:budget|pay|paying|price|cost)\b\s*(?:is|of|:|around|about|approx(?:imately)?)?\s*(?:rs\.?|inr|\$|₹)?\s?\d[\d,]*(?:\.\d+)?\s?(?:k|lakhs?)?\b"),
    rx(r"(?:₹|\brs\.?|\binr|\$|\busd|\beur|€|£)\s?\d[\d,]*(?:\.\d+)?\s?(?:k|lakhs?|lacs?|crores?|m)?\b"),
    rx(r"\b\d[\d,]*(?:\.\d+)?\s?(?:k\s)?(?:rupees|dollars|usd|inr|bucks|lakhs?)\b"),
]
BUDGET_MENTION = rx(r"\b(?:budget|cost|price range|pricing|quote|charges|rates?)\b")

# ---- platform -------------------------------------------------------------------
PLATFORM_CONFIRM = [
    rx(
        r"\b(?:wordpress|woocommerce|shopify|wix|squarespace|webflow|react(?:\s?native)?|next\.?js|vue|angular|"
        r"django|flask|fastapi|node(?:\.?js)?|laravel|php|html|css|javascript|typescript|python|flutter|"
        r"kotlin|android|ios|iphone|firebase|supabase|mongodb|mysql|postgres(?:ql)?|sqlite|aws|vercel|"
        r"netlify|heroku|digitalocean|azure|bootstrap|tailwind|power\s?bi|tableau|excel|google sheets)\b"
    ),
    rx(r"\b(?:hosted|hosting|deploy(?:ed|ment)?)\s+(?:on|at|with|in)\s+\w+"),
    rx(r"\b(?:i|we)\s+(?:have|own)\s+(?:a\s+|the\s+)?(?:domain|hosting|server)\b"),
]
PLATFORM_MENTION = rx(
    r"\b(?:mobile|desktop|hosting|domain|deploy\w*|responsive|server|cross[-\s]platform)\b"
)

# ---- design ---------------------------------------------------------------------
DESIGN_CONFIRM = [
    rx(rf"\buse\s+(?:the\s+)?{COLOUR}(?:\s*(?:,|and|&)\s*{COLOUR})*\b"),
    rx(r"\bsize\s*(?::|is)?\s*(?:A[0-6]|\d+\s?(?:x|by)\s?\d+\s?(?:px|cm|mm|in|inches)?)\b"),
    rx(r"#[0-9a-f]{6}\b|#[0-9a-f]{3}\b"),
    rx(r"\b(?:figma|adobe xd|wireframes?|mock-?ups?|style guide|brand (?:guidelines?|book|colou?rs?|kit))\b"),
    rx(rf"\bcolou?rs?\s*(?:are|is|:|-)?\s*{COLOUR}(?:\s*(?:,|and|&)\s*{COLOUR})*\b"),
    rx(rf"\b{COLOUR}\s*(?:and|&)\s*{COLOUR}\s+(?:theme|colou?rs?|colou?r\s+scheme|palette)\b"),
    rx(r"\b(?:logo|brand(?:ing)?)\s+(?:is\s+)?(?:provided|attached|ready|available)\b"),
    rx(r"\b(?:i|we)\s+have\s+(?:a\s+|the\s+)?(?:logo|design|mock-?ups?|figma)\b"),
]
DESIGN_MENTION = rx(r"\b(?:logo|branding|colou?rs?|theme|layout|look and feel|ui|ux|style)\b")

# ---- revisions ------------------------------------------------------------------
REVISIONS_CONFIRM = [
    rx(r"\b(?:\d+|one|two|three|four|five|unlimited)\s+(?:rounds?\s+of\s+)?(?:revisions?|rounds?|changes|edits|iterations|amendments)\b"),
    rx(rf"\b(?:maintenance|support|warranty)\s+(?:for|of)\s+{NUM}\s+(?:day|week|month|year)s?\b"),
    rx(r"\bno\s+revisions\b"),
]
REVISIONS_MENTION = rx(r"\b(?:revisions?|tweaks|maintenance|after[-\s]sales)\b")

# ---- decision maker ---------------------------------------------------------------
DECISION_CONFIRM = [
    rx(r"\b(?:my|our)\s+(?:\w+\s+){1,2}?(?:will\s+)?(?:approves?|decides?|reviews?|signs?\s+off)\b[^.;\n]{0,40}"),
    rx(r"\bi\s+(?:will\s+)?(?:approve|decide)\b[^.;\n]{0,40}"),
    rx(r"\b(?:i|we|my\s+\w+|our\s+\w+|the\s+(?:client|manager|owner|ceo|team))\s+(?:will|shall)\s+(?:approve|decide|review|sign[-\s]?off)\b[^.;\n]{0,40}"),
    rx(r"\bapproved?\s+by\b[^.;\n]{2,40}"),
    rx(r"\bpoint of contact\b[^.;\n]{0,40}"),
    rx(r"\bcontact(?:\s+person)?\s+is\b[^.;\n]{2,40}"),
    rx(r"\b(?:final|sign[-\s]?off)\s+(?:decision|approval)\b[^.;\n]{0,40}"),
    rx(r"\bdecision[-\s]maker\b"),
]

CONFIRM = {
    "pages": PAGES_CONFIRM,
    "deadline": DEADLINE_CONFIRM,
    "done": DONE_CONFIRM,
    "content": CONTENT_CONFIRM,
    "budget": BUDGET_CONFIRM,
    "platform": PLATFORM_CONFIRM,
    "design": DESIGN_CONFIRM,
    "revisions": REVISIONS_CONFIRM,
    "decision": DECISION_CONFIRM,
}
MENTION = {
    "pages": (PAGES_MENTION, "Pages are mentioned but no number or list is given."),
    "features": (FEATURES_MENTION, "Features are mentioned but none are listed."),
    "deadline": (DEADLINE_MENTION, "A timeline is mentioned but no date or duration is given."),
    "done": (DONE_MENTION, "Approval or testing is mentioned but no concrete condition is given."),
    "content": (CONTENT_MENTION, "Content is mentioned but who supplies it is not stated."),
    "budget": (BUDGET_MENTION, "Cost is mentioned but no amount or range is given."),
    "platform": (PLATFORM_MENTION, "A platform or hosting topic is mentioned but no exact choice is given."),
    "design": (DESIGN_MENTION, "Design is mentioned but no concrete direction is given."),
    "revisions": (REVISIONS_MENTION, "Revisions or support are mentioned but no number or period is given."),
}

# ---- vague terms: (pattern, category, why or None for the category default) -----------
VAGUE_DEFAULT_WHY = {
    "design": "Style word with no fixed meaning. Examples, colours or a reference are needed.",
    "deadline": "Time word, not a date. A calendar date or number of days is needed.",
    "budget": "Price word, not a figure. An amount or range is needed.",
    "features": "Scope word. Which features are included is not stated.",
    "pages": "Quantity word, not a number or list of pages.",
    "done": "Quality word that cannot be tested. Concrete acceptance checks are needed.",
    "revisions": "Size word, not a number of revision rounds.",
    "platform": "Coverage word. The exact devices, browsers or platforms are not named.",
}
APP_NOUNS = r"(?=\s+(?:\w+\s+){0,2}?(?:web\s?site|site|app|application|project|store|shop|platform|system|tool|software|page|portal|dashboard)\b)"
BRANDS = r"(?:amazon|uber|airbnb|facebook|instagram|netflix|zomato|swiggy|olx|flipkart|upwork|fiverr|youtube|whatsapp|linkedin|twitter|shopify|google|paytm|tiktok|spotify|ola|myntra|bookmyshow)"


def V(pattern, cat, why=None):
    return (rx(pattern), cat, why or VAGUE_DEFAULT_WHY[cat])


VAGUE = [
    # design / style
    V(r"\bmodern\b", "design"),
    V(r"\bclean(?:\s+and\s+(?:simple|minimal))?\b", "design"),
    V(r"\bminimal(?:ist|istic)?\b", "design"),
    V(r"\b(?:sleek|stylish|elegant|trendy|catchy|aesthetic|premium|high[-\s]end|fresh|cool)\b", "design"),
    V(r"\b(?:beautiful|attractive|eye[-\s]catching|creative)\b", "design"),
    V(r"\bprofessional(?:\s+look(?:ing)?)?\b", "design"),
    V(r"\blooks?\s+(?:good|great|nice|amazing|awesome)\b", "design"),
    V(r"\bnice\b", "design"),
    V(r"\b(?:i|we)\s+(?:like|love)\s+\w+'?s?\s+(?:style|design|look)\b", "design",
      "A reference, not a specification. Which parts to copy are not stated."),
    V(r"\buser[-\s]friendly\b|\beasy[-\s]to[-\s](?:use|navigate|manage|update)\b|\bintuitive\b", "design",
      "Usability word with no fixed meaning. Who the users are and what they must find easy is not stated."),
    # deadline
    V(r"\bas soon as possible\b|\basap\b", "deadline"),
    V(r"\bquick(?:ly)?\b|\bfast\b|\burgent(?:ly)?\b|\bimmediately\b|\bright away\b|\bshortly\b|\bsoon\b|\bat the earliest\b", "deadline"),
    V(r"\b(?:next|this)\s+(?:week|month)\b|\btomorrow\b|\btoday\b|\bend of (?:the\s+)?(?:week|month|year)\b", "deadline",
      "Relative time, not a calendar date. The exact date is needed."),
    # budget
    V(r"\bcheap(?:ly)?\b|\baffordable\b|\binexpensive\b|\blow[-\s]cost\b|\blow budget\b|\bbudget[-\s]friendly\b|\btight budget\b|\bflexible budget\b|\bnot too expensive\b|\breasonable\s+(?:price|cost|rate)s?\b", "budget"),
    # features / scope
    V(r"\bsimple\b", "features",
      "Can mean few features or only a plain look. Which one is not stated."),
    V(rf"\b(?:basic|small|big|large|complex|comprehensive|advanced|powerful|robust|smart|full[-\s]featured){APP_NOUNS}", "features"),
    V(r"\b(?:full|complete|entire|whole)\b(?=\s+(?:web\s?site|site|app|application|system|platform|solution))", "features"),
    V(r"\b(?:all|the)\s+(?:the\s+)?(?:usual|standard|basic|normal|necessary|required|important)\s+features\b|\bstandard features\b|\busual features\b", "features"),
    V(r"\ball\s+(?:the\s+)?(?:modules|features|functions|functionality)\b", "features"),
    V(r"\band so on\b|\band more\b|\betc\b\.?", "features", "Open-ended list. What else is included is not stated."),
    V(rf"\bsimilar to\b|\blike\s+{BRANDS}\b|\b{BRANDS}[-\s]like\b", "features",
      "A reference product. Which parts of it should be copied is not stated."),
    # pages
    V(r"\b(?:a few|few|some|several|multiple|many|various|couple of)\s+(?:pages?|screens?|sections?)\b", "pages"),
    # done
    V(r"\bfully\s+(?:functional|working)\b|\bworking\s+(?:properly|well|perfectly)\b|\bworks?\s+(?:well|properly|perfectly|fine)\b|\bperfect(?:ly)?\b|\bflawless(?:ly)?\b|\b(?:bug|error)[-\s]free\b|\bno\s+(?:bugs|issues|errors)\b|\b(?:high|good|best|top)[-\s](?:quality|notch)\b|\bproduction[-\s]ready\b", "done"),
    # revisions
    V(r"\b(?:a few|few|some|several|couple of|minor|small)\s+(?:changes|edits|tweaks|revisions|modifications)\b", "revisions"),
    # platform
    V(r"\b(?:all|any|every)\s+(?:devices?|browsers?)\b|\bcross[-\s]platform\b|\bworks everywhere\b|\bmobile[-\s]friendly\b", "platform"),
]

# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

SEGMENT_RE = re.compile(r"(?:[^.!?।\n]|[.!?।](?!\s|$))+(?:[.!?।]+(?=\s|$))?")
STATUS_ORDER = {"confirmed": 0, "unclear": 1, "missing": 2}
STATUS_LABEL = {"confirmed": "Confirmed", "unclear": "Unclear", "missing": "Missing"}


def normalize(text):
    text = unicodedata.normalize("NFC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t ]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def clean(s, limit=120):
    s = re.sub(r"\s+", " ", s).strip(" ,;:-•*")
    if len(s) > limit:
        s = s[: limit - 1].rstrip() + "…"
    return s


def segment(text):
    segs = []
    for m in SEGMENT_RE.finditer(text):
        raw = m.group(0)
        if raw.strip():
            segs.append((m.start(), m.end(), raw))
    return segs


class Segments:
    def __init__(self, text):
        self.items = segment(text)
        self.starts = [s for s, _, _ in self.items]

    def sentence_at(self, pos):
        if not self.items:
            return ""
        i = max(0, bisect_right(self.starts, pos) - 1)
        return clean(self.items[i][2], 220)


def covered(spans, s, e):
    return any(s >= a and e <= b for a, b in spans)


def norm_key(s):
    return re.sub(r"[\s\-]+", "", s.lower())


# --------------------------------------------------------------------------
# Core analysis
# --------------------------------------------------------------------------


def find_items(text, use_ml=False):
    """Find every labelled point. ``use_ml`` adds the Hindi, Marathi and Hinglish patterns; the text
    that is matched is a same-length copy (Devanagari digits as 0-9), so positions and quotes always
    come from the client's own characters."""
    segs = Segments(text)
    mtext = ml.fold(text) if use_ml else text

    def grab(m):
        return text[m.start(): m.end()]

    found = []  # dicts: group, status, title, value, quote, why, start, end, kind
    seen = set()

    def add(group, status, title, value, start, end, why, kind):
        key = (group, status, norm_key(value or title))
        if key in seen:
            return False
        seen.add(key)
        found.append(
            {
                "group": group,
                "status": status,
                "title": title,
                "value": value,
                "quote": segs.sentence_at(start) if start is not None else "",
                "why": why,
                "start": start,
                "end": end,
                "kind": kind,
            }
        )
        return True

    # Content the client supplies (logo, images...) is not a deliverable
    supplied = [m.span() for pat in CONTENT_CONFIRM + (ml.CONTENT_CONFIRM_ML if use_ml else []) for m in pat.finditer(mtext)]

    # Deliverable type
    for m in (x for pat in [DELIVERABLES] + (ml.DELIVERABLES_ML if use_ml else []) for x in pat.finditer(mtext)):
        if covered(supplied, m.start(), m.end()):
            continue
        v = clean(grab(m))
        add("deliverable", "confirmed", v, v, m.start(), m.end(), "Named as something to deliver.", "deliverable")

    claimed = []  # confirmed spans, used to avoid double-reporting a keyword inside a clause

    # Key features: requirement clauses first, then keywords not already inside a clause
    for pat in FEATURE_CLAUSE + (ml.FEATURE_CLAUSE_ML if use_ml else []):
        for m in pat.finditer(mtext):
            value = clean(grab(m), 140)
            if add("features", "confirmed", value, value, m.start(), m.end(),
                   "Stated as a requirement.", "feature"):
                claimed.append((m.start(), m.end()))
    for m in (x for pat in [FEATURE_KW] + (ml.FEATURE_KW_ML if use_ml else []) for x in pat.finditer(mtext)):
        if covered(claimed, m.start(), m.end()):
            continue
        v = clean(grab(m)).lower()
        add("features", "confirmed", v, v, m.start(), m.end(), "Named feature.", "feature")

    # Other categories: explicit statements
    kind_for = {
        "pages": "page", "deadline": "date", "done": "constraint", "content": "responsibility",
        "budget": "constraint", "platform": "constraint", "design": "constraint",
        "revisions": "constraint", "decision": "responsibility",
    }
    for cat, patterns in CONFIRM.items():
        if use_ml:
            patterns = patterns + ml.CONFIRM_ML.get(cat, [])
        matches = sorted((m for pat in patterns for m in pat.finditer(mtext)), key=lambda m: -(m.end() - m.start()))
        kept = []
        for m in matches:
            if covered(kept, m.start(), m.end()):
                continue
            if cat == "budget" and any(m.start() < b and a < m.end() for a, b in kept):
                continue
            kept.append((m.start(), m.end()))
            v = clean(grab(m))
            add(cat, "confirmed", v, v, m.start(), m.end(), "Stated explicitly.", kind_for[cat])

    # Vague terms
    for pat, cat, why in VAGUE + (ml.VAGUE_ML if use_ml else []):
        why = why or VAGUE_DEFAULT_WHY[cat]
        for m in pat.finditer(mtext):
            v = clean(grab(m))
            add(cat, "unclear", v, v, m.start(), m.end(), why, "vague")

    # Topic mentioned but not settled (only if the category has nothing else)
    have = {}
    for it in found:
        have.setdefault(it["group"], set()).add(it["status"])
    for cat, (pat, why) in MENTION.items():
        if have.get(cat):
            continue
        pats = [pat]
        if use_ml:
            pats += ml.MENTION_ML.get(cat, []) + (ml.FEATURES_MENTION_ML if cat == "features" else [])
        hits = [h for h in (p.search(mtext) for p in pats) if h]
        m = min(hits, key=lambda h: h.start()) if hits else None
        if m:
            v = clean(grab(m))
            add(cat, "unclear", v, v, m.start(), m.end(), why, "mention")
            have.setdefault(cat, set()).add("unclear")

    # Missing
    for g in GROUPS:
        if not have.get(g["key"]):
            found.append(
                {
                    "group": g["key"], "status": "missing", "title": g["missing_title"],
                    "value": "", "quote": "", "why": g["missing_why"], "start": None,
                    "end": None, "kind": "missing",
                }
            )
    return found


def order_items(found):
    gi = {g["key"]: i for i, g in enumerate(GROUPS)}
    found.sort(key=lambda it: (gi[it["group"]], STATUS_ORDER[it["status"]],
                               it["start"] if it["start"] is not None else 0))
    for n, it in enumerate(found, 1):
        it["id"] = f"i{n}"
        it["status_label"] = STATUS_LABEL[it["status"]]
    return found


def build_groups(items):
    groups = []
    for g in GROUPS:
        its = [i for i in items if i["group"] == g["key"]]
        statuses = {i["status"] for i in its}
        status = "confirmed" if "confirmed" in statuses else "unclear" if "unclear" in statuses else "missing"
        unresolved = bool(statuses & {"unclear", "missing"})
        groups.append(
            {
                "key": g["key"], "name": g["name"], "tier": g["tier"], "status": status,
                "status_label": STATUS_LABEL[status], "unresolved": unresolved, "items": its,
            }
        )
    return groups


def highlight_html(text, items, tr=identity):
    spans = sorted(
        [i for i in items if i["start"] is not None],
        key=lambda i: (i["start"], -(i["end"] - i["start"])),
    )
    out, pos = [], 0
    for it in spans:
        if it["start"] < pos:
            continue
        out.append(escape(text[pos: it["start"]]))
        out.append(
            '<mark class="hl hl-%s" data-item="%s" tabindex="0" title="%s: %s">%s</mark>'
            % (it["status"], it["id"], it["status_label"], escape(tr(GROUP[it["group"]]["name"])),
               escape(text[it["start"]: it["end"]]))
        )
        pos = it["end"]
    out.append(escape(text[pos:]))
    return mark_safe("".join(out))


def _terms(group):
    vals, seen = [], set()
    for i in group["items"]:
        if i["status"] == "unclear" and i["value"].lower() not in seen:
            seen.add(i["value"].lower())
            vals.append('"%s"' % i["value"])
    return ", ".join(vals)


def _confirmed_values(group):
    return [i["value"] for i in group["items"] if i["status"] == "confirmed"]


TBC = "To be confirmed"


def make_brief(groups, tr=identity):
    by = {g["key"]: g for g in groups}
    tbc = tr(TBC)

    def lines(key, label):
        g = by[key]
        label = tr(label)
        vals = _confirmed_values(g)
        out = []
        if vals:
            out.append(f"- {label}: " + "; ".join(vals))
        if g["unresolved"]:
            terms = _terms(g)
            note = " " + tr("(client wrote {terms})").format(terms=terms) if terms else ""
            if not vals:
                out.append(f"- {label}: {tbc}{note}")
            else:
                out.append(f"- {label} {tr('(more detail)')}: {tbc}{note}")
        return out

    out = [
        tr("PROJECT BRIEF - DRAFT, verify with client"),
        tr("Built only from details stated in the original request. Anything not stated is marked To be confirmed."),
        "",
        tr("DELIVERABLE"),
        *lines("deliverable", "Type"),
        "",
        tr("SCOPE"),
        *lines("pages", "Pages / screens"),
        *lines("features", "Key features"),
        "",
        tr("RESPONSIBILITIES"),
        *lines("content", "Content provided by"),
        *lines("decision", "Final approval by"),
        "",
        tr("DESIGN"),
        *lines("design", "Design / branding"),
        "",
        tr("TIMELINE AND COMMERCIALS"),
        *lines("deadline", "Deadline"),
        *lines("budget", "Budget"),
        *lines("revisions", "Revisions / support"),
        "",
        tr("TECHNICAL"),
        *lines("platform", "Platform / hosting"),
        "",
        tr("ACCEPTANCE"),
        *lines("done", "Definition of done"),
    ]
    return "\n".join(out)


CHECK_LABEL = {
    "deliverable": "Deliver", "pages": "Page", "features": "Feature", "deadline": "Due",
    "content": "Content", "budget": "Budget", "platform": "Platform", "design": "Design",
    "revisions": "Revisions", "decision": "Approval", "done": "Done when",
}


def make_checklist(groups, tr=identity):
    tbc = tr(TBC)
    out = [tr("DELIVERABLES CHECKLIST - from confirmed details only"), ""]
    any_conf = False
    for g in groups:
        for v in _confirmed_values(g):
            any_conf = True
            out.append(f"- [ ] {tr(CHECK_LABEL[g['key']])}: {v}")
    if not any_conf:
        out.append("- [ ] " + tr("Nothing is confirmed yet"))
    out += ["", tr("PENDING - TO BE CONFIRMED")]
    pending = [g for g in groups if g["unresolved"]]
    if pending:
        for g in pending:
            out.append(f"- [ ] {g['name']}: {tbc}")
    else:
        out.append("- [x] " + tr("Nothing pending"))
    return "\n".join(out)


def make_questions(groups, tr=identity):
    deliverable = tr("project")
    for i in next(g for g in groups if g["key"] == "deliverable")["items"]:
        if i["status"] == "confirmed":
            deliverable = i["value"].lower()
            break
    qs = []
    for g in groups:
        if not g["unresolved"]:
            continue
        spec = GROUP[g["key"]]
        terms = _terms(g)
        if terms and spec["q_unclear"]:
            text = tr(spec["q_unclear"]).format(terms=terms)
        else:
            text = tr(spec["q_missing"]).format(deliverable=deliverable)
        qs.append({"key": g["key"], "priority": spec["tier"], "priority_label": tr(spec["tier"]), "text": text, "category": g["name"]})
    return qs


def questions_text(qs, tr=identity):
    if not qs:
        return tr("No open questions - every key point is confirmed in the request.")
    out = [tr("Hi! Before I start, could you confirm these points so I don't have to guess?"), ""]
    for n, q in enumerate(qs, 1):
        out.append(f"{n}. [{q.get('priority_label', q['priority'])}] {q['text']}")
    return "\n".join(out)


def analyze(text, lang="en"):
    """Analyse a request. ``lang`` only changes the wording of the output, never the rules.

    The language of the request itself (English, Hindi, Marathi or Hinglish) is detected here and
    decides whether the extra Hindi, Marathi and Hinglish patterns are used.
    """
    tr = translator(lang)
    text = normalize(text)
    input_lang = ml.detect_thread(text)
    items = order_items(find_items(text, ml.active(input_lang)))
    for it in items:
        it["status_label"] = tr(it["status_label"])
        it["why"] = tr(it["why"])
        if it["kind"] == "missing":
            it["title"] = tr(it["title"])
    groups = build_groups(items)
    for g in groups:
        g["name"] = tr(g["name"])
        g["status_label"] = tr(g["status_label"])
    qs = make_questions(groups, tr)
    counts = {s: sum(1 for i in items if i["status"] == s) for s in STATUS_ORDER}
    return {
        "text": text,
        "input_lang": input_lang,
        "items": items,
        "groups": groups,
        "counts": counts,
        "highlighted": highlight_html(text, items, tr),
        "brief": make_brief(groups, tr),
        "checklist": make_checklist(groups, tr),
        "questions": qs,
        "questions_text": questions_text(qs, tr),
    }
