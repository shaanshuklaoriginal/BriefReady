"""Hindi, Marathi and Hinglish understanding for the analysis engine.

The engine stays rule-based and explainable: this module only adds more patterns (and a small
language detector). It is used when the request contains Devanagari or Hindi written in English
letters ("Hinglish"). English requests never see these patterns, so their results do not change.

Conventions
-----------
* Devanagari patterns are written without nukta marks; ``dev()`` lets every consonant carry an
  optional nukta, so "ज़्यादा" and "ज्यादा" both match. Anusvara and chandrabindu are folded together
  in the text that is matched (``fold``), which keeps character positions identical to the original.
* Devanagari has combining vowel signs that Python's ``\\b`` does not treat as word characters, so
  ``dev()`` uses its own word boundaries.
* Marathi attaches postpositions to nouns ("वेबसाइटसाठी"), so noun patterns accept an optional
  list of known endings.
* Every pattern returns a span of the client's own text. Nothing here writes new text.
"""

import re
import unicodedata

F = re.I

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_DEVCH = r"\w\u0900-\u0963\u0966-\u097F"  # letters, vowel signs, digits; not the danda
_LB = rf"(?<![{_DEVCH}])"
_RB = rf"(?![{_DEVCH}])"
# Endings Marathi and Hindi attach to nouns (plural, postpositions). Never a general wildcard.
_ENDINGS = (
    r"(?:ांमध्ये|ांमधे|ाच्या|ाचा|ाची|ाचे|ाला|ाना|ांना|ांचा|ांची|ांचे|ासाठी|ातून|ात|"
    r"मध्ये|मधे|साठी|वरून|वर|च्या|चा|ची|चे|ला|ना|ने|तून|त|ों|ें|ेस|्स|ही|च)*"
)

DEV_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
_FOLD = str.maketrans({"ँ": "ं", "\u200c": " ", "\u200d": " "})
# NOTE: the two joiner characters become spaces so "वेब\u200dसाइट"-style spellings still split cleanly.


def fold(text):
    """Same-length copy of ``text`` for matching: Devanagari digits become 0-9, chandrabindu
    becomes anusvara. Character positions are unchanged, so matches map back to the original."""
    return text.translate(DEV_DIGITS).translate(_FOLD)


def _nuk(pattern):
    pattern = unicodedata.normalize("NFC", pattern).replace("\u093c", "").replace("\u0901", "\u0902")
    return re.sub("([\u0915-\u0939])", "\\1\u093c?", pattern)


def dev(*alts, ends=False):
    """Compile Devanagari alternatives with word boundaries and optional nukta."""
    body = "|".join(_nuk(a) for a in sorted(alts, key=len, reverse=True))
    return re.compile(_LB + "(?:" + body + ")" + (_ENDINGS if ends else "") + _RB)


def devx(pattern):
    """Compile a longer Devanagari pattern (already regex) with boundaries and optional nukta."""
    return re.compile(_LB + "(?:" + _nuk(pattern) + ")" + _RB)


def lat(pattern):
    """Compile a Latin-script (Hinglish) pattern."""
    return re.compile(pattern, F)


def alt(words):
    return "|".join(sorted(words, key=len, reverse=True))


# ---------------------------------------------------------------------------
# Vocabulary
# ---------------------------------------------------------------------------

HI_NUM = (
    "एक|दो|तीन|चार|पाँच|पांच|छह|छः|छे|सात|आठ|नौ|दस|ग्यारह|बारह|तेरह|चौदह|पंद्रह|पन्द्रह|बीस|पच्चीस|तीस|चालीस|पचास|साठ|सौ"
)
MR_NUM = (
    "एक|एका|दोन|तीन|चार|पाच|सहा|सात|आठ|नऊ|दहा|अकरा|बारा|तेरा|चौदा|पंधरा|वीस|पंचवीस|तीस|चाळीस|पन्नास|साठ|शंभर"
)
NUMD = rf"(?:\d+|{HI_NUM}|{MR_NUM})"
HG_NUM = r"(?:\d+|ek|do|teen|char|chaar|paanch|panch|chhe|chhah|saat|aath|nau|das|barah|pandrah|bees|pachees|tees|pachaas|pachas|sau)"

MONTH_DEV = (
    "जनवरी|फरवरी|मार्च|अप्रैल|मई|जून|जुलाई|अगस्त|सितंबर|अक्टूबर|अक्तूबर|नवंबर|दिसंबर|"
    "जानेवारी|फेब्रुवारी|एप्रिल|मे|जुलै|ऑगस्ट|सप्टेंबर|ऑक्टोबर|नोव्हेंबर|डिसेंबर|"
    "जनवरी|फ़रवरी|नवम्बर|दिसम्बर|सितम्बर"
)
WEEKDAY_DEV = "सोमवार|मंगलवार|मंगळवार|बुधवार|गुरुवार|बृहस्पतिवार|शुक्रवार|शनिवार|रविवार"
MONTH_HG = (
    r"(?:janwari|january|farwari|febuary|february|march|april|may|mai|june|jun|july|jul|agast|august|sitambar|"
    r"september|sept|oct|october|november|nov|disambar|december|dec|jan|feb|mar|apr|aug|sep)"
)
WEEKDAY_HG = r"(?:somvar|somwar|mangalvar|mangalwar|budhvar|budhwar|guruvar|guruwar|veervar|shukravar|shukrawar|shanivar|shaniwar|ravivar|raviwar|itwar|monday|tuesday|wednesday|thursday|friday|saturday|sunday)"

CONTENT_DEV = (
    "कंटेंट|कंटेन्ट|कन्टेन्ट|सामग्री|टेक्स्ट|इमेज|इमेजेस|तस्वीरें|तस्वीर|फोटो|फोटोज़|लोगो|वीडियो|व्हिडिओ|व्हिडीओ|डेटा|डाटा|"
    "जानकारी|माहिती|मजकूर|फाइलें|फाइल|दस्तावेज़|दस्तावेज|चित्रे|छायाचित्रे|साहित्य|मटेरियल"
)
CONTENT_HG = r"(?:content|text|images?|photos?|pictures?|logo|videos?|data|material|matter|details|info|files?)"

COLOUR_DEV = (
    "लाल|नीला|नीले|नीली|हरा|हरे|हरी|पीला|पीले|पीली|नारंगी|बैंगनी|काला|काले|काली|सफेद|सफ़ेद|ग्रे|स्लेटी|गुलाबी|मैरून|सुनहरा|सुनहरे|भूरा|भूरे|"
    "निळा|निळे|निळ्या|निळी|हिरवा|हिरवे|हिरव्या|हिरवी|पिवळा|पिवळे|पिवळ्या|पिवळी|केशरी|जांभळा|जांभळे|काळा|काळ्या|पांढरा|पांढरे|पांढऱ्या|पांढरी|"
    "तपकिरी|सोनेरी|राखाडी|रेड|ब्लू|ग्रीन|येलो|ऑरेंज|ब्लैक|ब्लॅक|व्हाइट|वाइट|पर्पल|पिंक|गोल्डन|गोल्ड"
)
COLOUR_HG = (
    r"(?:neela|neeli|neele|nila|nili|hara|hare|hari|peela|peeli|peele|pila|lal|laal|kala|kali|kale|safed|safaid|gulabi|narangi|"
    r"bhura|bhure|sunehra|red|blue|green|yellow|orange|purple|black|white|grey|gray|pink|teal|navy|maroon|gold|brown|violet)"
)

BRAND_DEV = (
    "अमेज़न|अमेजन|अमेज़ॉन|उबर|एयरबीएनबी|फेसबुक|इंस्टाग्राम|नेटफ्लिक्स|ज़ोमैटो|जोमैटो|स्विगी|ओएलएक्स|फ्लिपकार्ट|अपवर्क|फाइवर|यूट्यूब|"
    "व्हाट्सएप|वॉट्सऐप|व्हॉट्सॲप|लिंक्डइन|ट्विटर|पेटीएम|टिकटॉक|स्पॉटिफाई|ओला|मिंत्रा|बुकमाईशो|बुकमायशो|गूगल|ऍमेझॉन|झोमॅटो"
)
BRAND_HG = (
    r"(?:amazon|uber|airbnb|facebook|instagram|netflix|zomato|swiggy|olx|flipkart|upwork|fiverr|youtube|whatsapp|linkedin|"
    r"twitter|shopify|google|paytm|tiktok|spotify|ola|myntra|bookmyshow|amazone)"
)

# ---------------------------------------------------------------------------
# Deliverable type
# ---------------------------------------------------------------------------

DELIVERABLES_ML = [
    dev(
        "वेब\\s?साइट", "वेब\\s?साईट", "वेबसाईट", "वेबसाइट", "वेब\\s?ऐप", "वेब\\s?एप", "वेब\\s?एप्लिकेशन", "वेब\\s?ऍप्लिकेशन",
        "वेबपेज", "वेब\\s?पोर्टल", "लैंडिंग\\s+पेज", "लँडिंग\\s+पेज", "लैन्डिंग\\s+पेज",
        "मोबाइल\\s+ऐप", "मोबाइल\\s+एप", "मोबाईल\\s+ॲप", "मोबाइल\\s+ॲप", "एंड्रॉइड\\s+ऐप", "एंड्रॉयड\\s+ऐप", "आईओएस\\s+ऐप", "आईफोन\\s+ऐप",
        "ऐप्लिकेशन", "एप्लिकेशन", "एप्लीकेशन", "ऍप्लिकेशन", "ॲप्लिकेशन", "ऐप", "एप", "ऍप", "ॲप", "अॅप", "अ‍ॅप", "अॅप्लिकेशन",
        "ई-?कॉमर्स", "ऑनलाइन\\s+स्टोर", "ऑनलाइन\\s+दुकान", "ऑनलाईन\\s+दुकान", "ऑनलाइन\\s+शॉप",
        "पोर्टफोलियो", "पोर्टफोलिओ", "लोगो", "ब्रांड\\s+आइडेंटिटी", "डैशबोर्ड", "डॅशबोर्ड", "डैशबोर्ड", "एपीआई", "चैटबॉट", "चॅटबॉट", "बॉट", "प्लगइन", "प्लगिन",
        "गेम", "सॉफ्टवेयर", "सॉफ़्टवेयर", "सॉफ्टवेअर", "प्रोटोटाइप", "रिपोर्ट", "अहवाल", "वीडियो", "व्हिडिओ", "व्हिडीओ", "प्रेजेंटेशन", "प्रेझेंटेशन", "सादरीकरण",
        "पोस्टर", "ब्रोशर", "पुस्तिका", "पोर्टल", "मार्केटप्लेस", "सिस्टम", "प्रणाली", "सॉफ्टवेयर", "सास",
        "(?:एरपी|ईआरपी|सीआरएम|एलएमएस)\\s*(?:सिस्टम)?", "(?:अटेंडेंस|उपस्थिति|हाजिरी|हजेरी|बुकिंग|इन्वेंटरी|मैनेजमेंट|व्यवस्थापन)\\s+(?:सिस्टम|ऐप|प्रणाली|ॲप)",
        ends=True,
    ),
    lat(r"\b(?:online\s+(?:dukaan|dukan)|vebsait|veb\s?site|web\s?saait|dukaan\s+ki\s+website)\b"),
]

# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------

_PAGE_N = "पेज|पेजेस|पेजों|पृष्ठ|पृष्ठों|स्क्रीन|स्क्रीन्स|स्क्रीनें|सेक्शन|पाने|पान|पानांचे|पानांची|पानांचा|पानांची"
_PAGE_NAMES = (
    "होम|अबाउट|अबाऊट|कॉन्टैक्ट|कॉन्टॅक्ट|संपर्क|सर्विसेज|सेवा|सेवाएं|सेवाएँ|प्रोडक्ट्स|प्रोडक्ट|उत्पाद|गैलरी|ब्लॉग|लॉगिन|चेकआउट|प्राइसिंग|"
    "कीमत|फोटो|टीम|करियर|दुकान|शॉप|बुकिंग|इवेंट्स|इवेंट|मेनू|न्यूज़|समाचार|संपर्क|माहिती|आमच्याबद्दल|हमारे\\s+बारे\\s+में|हमारे\\s+बारे\\s+मे"
)
PAGES_CONFIRM_ML = [
    devx(rf"{NUMD}\s*[-–]?\s*(?:{_PAGE_N})"),
    devx(rf"(?:{NUMD}\s*[-–]?\s*{NUMD}\s*(?:{_PAGE_N}))"),
    dev("सिंगल\\s+पेज", "एक\\s+ही\\s+पेज", "एकच\\s+पेज", "एकपृष्ठीय", "वन\\s+पेज", "वन-पेज", "सिंगल-पेज", "एक\\s+ही\\s+पृष्ठ"),
    devx(rf"(?:{_PAGE_NAMES})\s+(?:पेज|पृष्ठ|स्क्रीन|पान)(?:ों)?"),
    devx(rf"(?:पेज|पृष्ठ|पेजेस|पाने|पान|स्क्रीन)\s*(?::|-|–|में|मे|जैसे|जसे|होंगे|हों|होने|असतील|असावेत|यह|ये|इस\s+प्रकार|यांचा|म्हणजे)\s*[^।.;\n]{{3,100}}"),
    lat(rf"\b{HG_NUM}\s*[-]?\s*(?:pages?|screens?|sections?|panne|pannon|page)\b"),
    lat(r"\b(?:home|about|contact|services?|products?|gallery|blog|login|pricing|team|careers?|shop|booking)\s+(?:page|pej)\b"),
    lat(r"\b(?:pages?|screens?)\s*(?:ye|yeh|ye\s+honge|honge|hone\s+chahiye)\s*[:\-]?\s*[^.;\n]{3,100}"),
    lat(r"\b(?:ek|single|one)\s+(?:hi\s+)?page\b"),
]
PAGES_MENTION_ML = [
    dev("पेज", "पेजेस", "पृष्ठ", "स्क्रीन", "पाने", "पान", "पेज", ends=True),
    lat(r"\b(?:pages?|screens?|pej)\b"),
]

# ---------------------------------------------------------------------------
# Features
# ---------------------------------------------------------------------------

_USER_DEV = (
    "यूज़र|यूजर|उपयोगकर्ता|ग्राहक|कस्टमर|ग्राहकांना|विज़िटर|व्हिजिटर|छात्र|विद्यार्थी|शिक्षक|टीचर|पालक|माता-पिता|पेरेंट्स|मरीज|रुग्ण|"
    "डॉक्टर|ड्राइवर|चालक|एडमिन|ॲडमिन|अॅडमिन|मैनेजर|सदस्य|वापरकर्ते|वापरकर्ता|कर्मचारी|विक्रेता|दुकानदार|खरीदार"
)
_CAN_DEV = "सकें|सके|सकता|सकती|सकते|शकतील|शकेल|शकतो|शकते|शकावे|सकेंगे|पाहू|करू\\s+शकतील"
FEATURE_CLAUSE_ML = [
    devx(rf"(?:{_USER_DEV})(?:ों|ांना|ाने|ने|को)?\s+(?:[^\s।.;\n]+\s+){{1,9}}?(?:{_CAN_DEV})"),
    devx(r"(?:उसमें|इसमें|जिसमें|जिसमे|वेबसाइट\s+में|ऐप\s+में|साइट\s+में|वेबसाइट\s+पर|ऐप\s+पर|त्यात|त्यामध्ये|ज्यामध्ये|ज्यात|यामध्ये|यात|वेबसाइटमध्ये|ॲपमध्ये)\s+(?!(?:सब\s+कुछ|सारे|सभी|सारी|सगळं|सगळे|सर्व|सर्वकाही|सगळ्या)(?![\u0900-\u097F]))[^।.;\n]{3,100}"),
    devx(r"(?:फीचर्स|फ़ीचर्स|सुविधाएँ|सुविधाएं|सुविधा|फंक्शन्स|विशेषताएं|वैशिष्ट्ये|फीचर्|वैशिष्ट्य)\s*(?::|-|–|जैसे|जसे|होंगे|हों|असतील|असावेत|हैं)\s*[^।.;\n]{3,100}"),
    devx(r"(?:जो|जिससे|ताकि|ज्यामुळे|ज्यातून|जेणेकरून)\s+[^।.;\n]{3,100}"),
    lat(
        r"\b(?:jisme|jismein|usme|usmein|isme|ismein|website\s+(?:me|mein|mai)|app\s+(?:me|mein|mai)|"
        r"site\s+(?:me|mein|mai)|portal\s+(?:me|mein|mai))\s+(?!(?:sab|sabhi|saare|sare|saari|everything)\b)[^.;\n]{3,100}"
    ),
    lat(
        r"\b(?:users?|customers?|students?|teachers?|parents|patients|doctors?|drivers?|vendors?|sellers?|buyers?|admins?|log|logon|members?|staff|"
        r"clients?|visitors?)\s+(?:\w+\s+){1,8}?(?:kar\s+sak(?:e|ein|te|ta|ti)|sak(?:e|ein|te|ta|ti)|kar\s+paaye|kar\s+paye)\b"
    ),
    lat(r"\b(?:features?|facilities|suvidha(?:ye|en)?|fiture|feature)\s*(?::|-|jaise|jese|honge|ye)\s*[^.;\n]{3,100}"),
]
FEATURE_KW_ML = [
    dev(
        "लॉग\\s?इन", "लॉगिन", "लॉगइन", "साइन\\s?अप", "साइन\\s?इन", "रजिस्ट्रेशन", "पंजीकरण", "नोंदणी", "रजिस्टर",
        "ऑनलाइन\\s+पेमेंट", "ऑनलाईन\\s+पेमेंट", "पेमेंट\\s+गेटवे", "पेमेंट", "भुगतान", "देयक", "चेकआउट", "शॉपिंग\\s+कार्ट", "कार्ट", "सर्च", "खोज", "शोध",
        "बुकिंग", "अपॉइंटमेंट", "अपॉईंटमेंट", "आरक्षण", "एडमिन\\s+पैनल", "एडमिन\\s+डैशबोर्ड", "ॲडमिन\\s+पॅनेल", "अॅडमिन\\s+पॅनेल", "कॉन्टैक्ट\\s+फॉर्म", "संपर्क\\s+फॉर्म",
        "इन्क्वायरी\\s+फॉर्म", "इंक्वायरी\\s+फॉर्म", "लाइव\\s+चैट", "चैट", "नोटिफिकेशन", "नोटिफिकेशंस", "सूचना", "सूचनाएं", "अपलोड", "फाइल\\s+अपलोड", "फोटो\\s+अपलोड",
        "न्यूज़लेटर", "न्यूजलेटर", "कमेंट", "कमेंट्स", "रिव्यू", "रिव्यूज", "रेटिंग", "बहुभाषी", "मल्टी\\s*लैंग्वेज", "बहुभाषिक", "डार्क\\s+मोड", "एनालिटिक्स", "इनवॉइस", "इन्वॉइस", "बिलिंग",
        "इन्वेंटरी", "स्टॉक", "ऑर्डर\\s+ट्रैकिंग", "ऑर्डर\\s+ट्रॅकिंग", "गूगल\\s+मैप", "गूगल\\s+मॅप", "विशलिस्ट", "विशलिस्ट", "फ़िल्टर", "फिल्टर", "ईमेल\\s+नोटिफिकेशन", "एसएमएस",
        "व्हाट्सएप", "वॉट्सऐप", "व्हॉट्सॲप", "व्हाट्सएप\\s+इंटीग्रेशन", "ओटीपी", "क्यूआर\\s+कोड", "ब्लॉग", "गैलरी", "उपस्थिति", "हाजिरी", "हजेरी", "रिपोर्ट\\s+कार्ड", "अटेंडेंस",
        "सीएमएस", "चैट\\s+सपोर्ट", "कस्टमर\\s+सपोर्ट", "वेबसाइट\\s+एडिट", "ऑनलाइन\\s+ऑर्डर", "ऑनलाईन\\s+ऑर्डर", "होम\\s+डिलीवरी", "डिलीवरी\\s+ट्रैकिंग", "फीडबैक", "अभिप्राय",
        ends=True,
    ),
    lat(
        r"\b(?:log\s?in|sign\s?up|payment\s+gateway|payment|search\s+bar|booking|admin\s+panel|contact\s+form|live\s+chat|notification|upload|"
        r"newsletter|reviews?|ratings?|wishlist|invoice|inventory|order\s+tracking|otp|qr\s+code|attendance|feedback|cart|checkout)s?\b"
    ),
]

# ---------------------------------------------------------------------------
# Deadline
# ---------------------------------------------------------------------------

_DUR_HI = "दिन|दिनों|हफ्ते|हफ़्ते|हफ्तों|हफ्ता|सप्ताह|महीने|महीनों|महीना|माह|घंटे|घंटों|घण्टे|साल|वर्ष"
_DUR_MR_LOC = (
    "दिवसांत|दिवसात|दिवसांमध्ये|दिवसांमधे|आठवड्यात|आठवड्यांत|आठवड्यांमध्ये|आठवडयात|महिन्यात|महिन्यांत|महिन्यांमध्ये|तासांत|तासात|तासांमध्ये|वर्षात|वर्षांत"
)
_DUR_MR = "दिवस|आठवडे|आठवडा|महिने|महिना|तास|वर्ष|वर्षे"
DEADLINE_CONFIRM_ML = [
    devx(rf"{NUMD}\s*(?:वी\s+|ली\s+|को\s+|ला\s+|तारीख\s+)?(?:{MONTH_DEV})(?:\s*,?\s*\d{{4}})?(?:पर्यंत|पर्यन्त|पूर्वी|ला|पासून)?"),
    devx(rf"(?:{MONTH_DEV})\s*(?:को\s+)?\d{{1,2}}(?:\s*,?\s*\d{{4}})?"),
    devx(rf"(?:{MONTH_DEV})\s+(?:के\s+)?(?:अंत|आखिर|शुरू|मध्य|तक|पर्यंत|पहले|पूर्वी|शेवटी|अखेर)"),
    devx(rf"{NUMD}\s*(?:{_DUR_HI})\s+(?:में|मे|के\s+अंदर|के\s+अन्दर|के\s+भीतर|तक|के\s+बाद|बाद|मध्ये)"),
    devx(rf"{NUMD}\s*(?:{_DUR_MR_LOC})"),
    devx(rf"{NUMD}\s*(?:{_DUR_MR})\s+(?:आत|च्या\s+आत|पर्यंत|नंतर|मध्ये|मधे)"),
    devx(rf"{NUMD}\s*(?:दिवसां|आठवड्यां|महिन्यां|तासां)च्या\s+(?:आत|आतमध्ये)"),
    devx(rf"(?:{WEEKDAY_DEV})(?:\s+(?:तक|से\s+पहले|को|पर)|\s*(?:पर्यंत|पूर्वी|ला))"),
    devx(rf"(?:अगले|इस|आने\s+वाले|पुढच्या|या|येत्या)\s+(?:{WEEKDAY_DEV})"),
    devx(rf"(?:एक|दो|तीन|चार|पाँच|पांच|\d+)\s+(?:{_DUR_HI})\s+(?:पहले|तक)"),
    devx(r"(?:डेडलाइन|डेडलाईन|मुदत)\s*(?:है|है।|आहे|:|-|–)?\s*\d{1,2}[/\-.]\d{1,2}(?:[/\-.]\d{2,4})?"),
    lat(
        rf"\b{HG_NUM}\s+(?:din|dino|dinon|hafte|haftey|hafta|hafton|mahine|mahina|mahinon|ghante|ghanto|ghanta|saal|week|weeks|days?|months?)\s+"
        r"(?:me|mein|mai|ke\s+andar|ke\s+bhitar|ke\s+beech|tak|baad)\b"
    ),
    lat(rf"\b\d{{1,2}}(?:st|nd|rd|th|\s*tarikh|\s*tareekh)?\s+{MONTH_HG}\s*(?:tak|se\s+pehle|ko)?\b(?:\s*,?\s*\d{{4}})?"),
    lat(rf"\b{MONTH_HG}\s+\d{{1,2}}(?:st|nd|rd|th)?\s*(?:tak|se\s+pehle|ko)\b"),
    lat(rf"\b{WEEKDAY_HG}\s+(?:tak|se\s+pehle|ko)\b"),
    lat(rf"\b(?:agle|is|aane\s+wale|agla)\s+{WEEKDAY_HG}\b"),
    lat(r"\b\d{1,2}\s*(?:tarikh|tareekh)\s+(?:tak|se\s+pehle|ko)\b"),
]
DEADLINE_MENTION_ML = [
    dev("डेडलाइन", "डेडलाईन", "समय\\s*सीमा", "टाइमलाइन", "टाइम\\s+लिमिट", "डिलीवरी\\s+डेट", "लॉन्च\\s+डेट", "मुदत", "कालावधी", "तारीख", "तारखे", ends=True),
    lat(r"\b(?:deadline|timeline|time\s+limit|samay\s*seema|delivery\s+date|launch\s+date|tareekh|tarikh)\b"),
]

# ---------------------------------------------------------------------------
# Definition of done
# ---------------------------------------------------------------------------

DONE_CONFIRM_ML = [
    devx(r"(?:काम\s+पूरा\s+कब\s+माना\s+जाए|काम\s+पूर्ण\s+कधी)\s*[:\-–]\s*[^।.;\n]{3,100}"),
    devx(r"(?:काम|प्रोजेक्ट|वेबसाइट|ऐप|काम\s+तभी|तभी)\s+(?:तब\s+)?(?:पूरा|पूर्ण|तैयार|स्वीकार|फाइनल)\s+(?:माना|समझा|मानी|समझी)\s+जाएगा[^।.;\n]{0,60}"),
    devx(r"(?:जब|जैसे\s+ही|जब\s+मैं|जब\s+हम)\s+[^।.;\n]{3,100}\s+(?:तब|तभी)\s+(?:काम\s+)?(?:पूरा|पूर्ण|तैयार|स्वीकार|फाइनल)"),
    devx(r"(?:पूरा|पूर्ण|तैयार|स्वीकार|फाइनल)\s+(?:तब|तभी)\s+(?:माना|समझा)\s+जाएगा[^।.;\n]{0,60}"),
    devx(r"(?:काम|प्रोजेक्ट)\s+(?:तब|तभी)\s+(?:पूरा|पूर्ण|खत्म|समाप्त)\s+(?:होगा|माना)[^।.;\n]{0,60}"),
    devx(r"(?:मेरी|हमारी)\s+(?:लिखित\s+)?(?:मंजूरी|अप्रूवल|स्वीकृति|सहमति)\s+(?:मिलने|के|मिल)\s+(?:बाद|पर)[^।.;\n]{0,40}"),
    devx(r"(?:मंजूरी|अप्रूवल|स्वीकृति|सहमति)\s+(?:मिलने|के|मिल)\s+(?:बाद|पर)\s+(?:ही\s+)?(?:काम\s+)?(?:पूरा|पूर्ण|फाइनल)[^।.;\n]{0,40}"),
    devx(r"(?:लिखित|लिखित\s+में)\s+(?:मंजूरी|अप्रूवल|स्वीकृति|सहमति)\s+(?:तक|मिलने\s+तक)[^।.;\n]{0,40}"),
    devx(r"(?:एक्सेप्टेंस|स्वीकृति)\s+(?:क्राइटेरिया|मानदंड|शर्तें|शर्त)[^।.;\n]{0,80}"),
    devx(r"सफलता\s+(?:का\s+मतलब|यानी|मतलब|म्हणजे)[^।.;\n]{3,80}"),
    devx(r"(?:जेव्हा|जेंव्हा|जर)\s+[^।.;\n]{3,100}\s+(?:तेव्हा|तेंव्हा|तरच)\s+(?:काम\s+)?(?:पूर्ण|तयार|स्वीकार|अंतिम)"),
    devx(r"(?:काम|प्रोजेक्ट)\s+(?:तेव्हाच|तरच|तेव्हा)\s+(?:पूर्ण|तयार|स्वीकारले|अंतिम)\s+(?:मानले|समजले|होईल|झाले)[^।.;\n]{0,60}"),
    devx(r"(?:पूर्ण|तयार|अंतिम)\s+(?:मानले|समजले)\s+जाईल[^।.;\n]{0,60}"),
    devx(r"(?:माझी|आमची)\s+(?:लेखी\s+)?(?:मंजुरी|मंजूरी|मान्यता|संमती)\s+(?:मिळाल्यावर|मिळाल्यानंतर|मिळेपर्यंत|नंतर)[^।.;\n]{0,40}"),
    devx(r"(?:मान्यता|मंजुरी|मंजूरी)\s+(?:मिळाल्यावर|मिळाल्यानंतर|मिळेपर्यंत)[^।.;\n]{0,40}"),
    devx(r"(?:स्वीकृती|स्वीकार्यता)\s+(?:निकष|अटी|शर्ती)[^।.;\n]{0,80}"),
    lat(
        r"\b(?:jab|jaise\s+hi)\s+[^.;\n]{3,100}\s+(?:tab|tabhi)\s+(?:(?:kaam|project|website|app)\s+)?"
        r"(?:complete|pura|poora|done|final|finished|ready)\b[^.;\n]{0,40}"
    ),
    lat(r"\b(?:kaam|project|website|app)\s+(?:tab|tabhi|jab)\s+(?:complete|pura|poora|done|final|finished|ready)\b[^.;\n]{0,60}"),
    lat(r"\b(?:meri|hamari)\s+(?:written\s+|likhit\s+)?(?:approval|manzoori|manjoori|sahmati)\s+(?:ke\s+baad|milne\s+ke\s+baad|milne\s+par|milne\s+tak)\b[^.;\n]{0,40}"),
    lat(r"\b(?:approval|sign\s?off)\s+(?:ke\s+baad|milne\s+ke\s+baad|milne\s+par)\s+(?:hi\s+)?(?:kaam\s+)?(?:complete|pura|poora|done|final)\b[^.;\n]{0,40}"),
    lat(r"\b(?:acceptance\s+criteria|success\s+criteria)\b[^.;\n]{0,80}"),
    lat(r"\bsafalta\s+(?:ka\s+matlab|matlab)\b[^.;\n]{3,80}"),
]
DONE_MENTION_ML = [
    dev("अप्रूवल", "अप्रूव", "मंजूरी", "मंजुरी", "स्वीकृति", "टेस्टिंग", "परीक्षण", "हैंडओवर", "फाइनल\\s+वर्जन", "मान्यता", "चाचणी", "हस्तांतरण", "साइन\\s*ऑफ", "सहमति", "संमती", ends=True),
    lat(r"\b(?:approval|approve|testing|tested|handover|manzoori|manjoori|sahmati|final\s+version)\b"),
]

# ---------------------------------------------------------------------------
# Content owner
# ---------------------------------------------------------------------------

_GIVE_HI = (
    "दूँगा|दूंगा|दूँगी|दूंगी|दूँगे|दूंगे|दे\\s+दूँगा|दे\\s+दूंगा|दे\\s+दूंगी|देंगे|देगा|देगी|भेजूँगा|भेजूंगा|भेजूंगी|भेजेंगे|उपलब्ध\\s+कराऊँगा|उपलब्ध\\s+कराऊंगा|उपलब्ध\\s+कराएंगे|"
    "मुहैया\\s+कराऊँगा|मुहैया\\s+कराऊंगा|मुहैया\\s+कराएंगे|प्रदान\\s+करूँगा|प्रदान\\s+करूंगा|प्रदान\\s+करेंगे|दूँ|दूं|देना|भेजना|भेजूँ|भेजूं|उपलब्ध\\s+कराना|प्रोवाइड\\s+करूँगा|प्रोवाइड\\s+करूंगा|प्रोवाइड\\s+करेंगे|"
    "भेज\\s+दूँगा|भेज\\s+दूंगा|भेज\\s+दूंगी|भेज\\s+देंगे|भेज\\s+देगा|शेयर\\s+करूँगा|शेयर\\s+करूंगा|शेयर\\s+करेंगे"
)
_GIVE_MR = (
    "देईन|देऊ|देणार|देतो|देते|पाठवेन|पाठवू|पाठवणार|पुरवेन|पुरवू|पुरवणार|उपलब्ध\\s+करून\\s+देईन|उपलब्ध\\s+करून\\s+देऊ|उपलब्ध\\s+करून\\s+देणार|"
    "देणे|पाठवणे|शेअर\\s+करेन|शेअर\\s+करू|प्रोव्हाइड\\s+करेन|प्रोव्हाइड\\s+करू|प्रदान\\s+करेन"
)
CONTENT_CONFIRM_ML = [
    devx(rf"(?:{CONTENT_DEV})(?:{_ENDINGS})\s+(?:[^\s।.;\n]+\s+){{0,3}}?(?:मैं|हम|मी|आम्ही)\s+(?:[^\s।.;\n]+\s+){{0,3}}?(?:{_GIVE_HI}|{_GIVE_MR})"),
    devx(rf"(?:मैं|हम|मी|आम्ही)\s+(?:खुद\s+|स्वतः\s+|स्वतः|ख़ुद\s+|स्वत:\s+)?(?:[^\s।.;\n]+\s+){{0,3}}?(?:{CONTENT_DEV})(?:{_ENDINGS})\s+(?:[^\s।.;\n]+\s+){{0,3}}?(?:{_GIVE_HI}|{_GIVE_MR})"),
    devx(rf"(?:{CONTENT_DEV})(?:{_ENDINGS})\s+(?:मेरे|हमारे)\s+पास\s+(?:पहले\s+से\s+)?(?:है|हैं|तैयार\s+है|तैयार\s+हैं|उपलब्ध\s+है|उपलब्ध\s+हैं)"),
    devx(rf"(?:मेरे|हमारे)\s+पास\s+(?:[^\s।.;\n]+\s+){{0,3}}?(?:{CONTENT_DEV})(?:{_ENDINGS})\s+(?:है|हैं|तैयार|उपलब्ध)"),
    devx(rf"(?:{CONTENT_DEV})(?:{_ENDINGS})\s+(?:माझ्याकडे|आमच्याकडे)\s+(?:आधीच\s+)?(?:आहे|आहेत|तयार\s+आहे|तयार\s+आहेत)"),
    devx(rf"(?:माझ्याकडे|आमच्याकडे)\s+(?:[^\s।.;\n]+\s+){{0,3}}?(?:{CONTENT_DEV})(?:{_ENDINGS})\s+(?:आहे|आहेत|तयार)"),
    devx(rf"(?:{CONTENT_DEV})(?:{_ENDINGS})\s+(?:आप|तुम्ही|तू|तुम)\s+(?:[^\s।.;\n]+\s+){{0,2}}?(?:बनाना|बनाएँगे|बनाएंगे|बनाइए|बनाओ|लिखना|लिखिए|लिखें|तैयार\s+करना|तैयार\s+करें|बनवा|तयार\s+करा|तयार\s+करायचे|लिहा|लिहायचे|बनवायचे)"),
    devx(r"(?:कॉपीराइटिंग|कॉपी\s+राइटिंग)\s+(?:शामिल|सम्मिलित|चाहिए|जरूरी|जरुरी|समाविष्ट)[^।.;\n]{0,40}"),
    lat(
        rf"\b(?:main|mai|mein|hum|ham|mujhe)\s+(?:khud\s+)?(?:\w+\s+){{0,3}}?{CONTENT_HG}\s+(?:\w+\s+){{0,3}}?"
        r"(?:dunga|dungi|denge|bhejunga|bhejungi|bhejenge|bhej\s+dunga|bhej\s+dungi|bhej\s+denge|bhej\s+dega|de\s+dunga|de\s+dungi|provide\s+karunga|provide\s+karungi|provide\s+karenge|"
        r"share\s+karunga|share\s+karungi|share\s+karenge|supply\s+karunga|supply\s+karenge|dena\s+hai|bhejna\s+hai)\b"
    ),
    lat(
        rf"\b{CONTENT_HG}\s+(?:main|mai|mein|hum|ham|mai\s+khud|main\s+khud)\s+(?:\w+\s+){{0,2}}?"
        r"(?:dunga|dungi|denge|bhejunga|bhejungi|bhejenge|bhej\s+dunga|bhej\s+denge|de\s+dunga|provide\s+karunga|provide\s+karenge|share\s+karunga|share\s+karenge)\b"
    ),
    lat(rf"\b{CONTENT_HG}\s+(?:mere|hamare)\s+(?:paas|pass)\s+(?:pehle\s+se\s+)?(?:hai|hain|ready|tayyar|taiyar)\b"),
    lat(rf"\b(?:mere|hamare)\s+(?:paas|pass)\s+(?:\w+\s+){{0,3}}?{CONTENT_HG}\s+(?:hai|hain|ready)\b"),
    lat(rf"\b{CONTENT_HG}\s+(?:aap|tum|aap\s+log)\s+(?:\w+\s+){{0,2}}?(?:banana|banao|banaiye|likhna|likho|likhiye|create\s+karna|create\s+karo|karna|karo)\b"),
    lat(r"\bcopywriting\s+(?:included|shamil|zaroori|chahiye)\b"),
]
CONTENT_MENTION_ML = [
    dev("कंटेंट", "कंटेन्ट", "सामग्री", "इमेज", "इमेजेस", "फोटो", "तस्वीरें", "वीडियो", "व्हिडिओ", "मजकूर", "चित्रे", "कॉपीराइटिंग", "मटेरियल", ends=True),
    lat(r"\b(?:content|images?|photos?|pictures?|videos?|copywriting|material)\b"),
]

# ---------------------------------------------------------------------------
# Budget
# ---------------------------------------------------------------------------

_AMT_WORD_HI = (
    "एक|दो|तीन|चार|पाँच|पांच|छह|सात|आठ|नौ|दस|ग्यारह|बारह|पंद्रह|बीस|पच्चीस|तीस|चालीस|पचास|साठ|सत्तर|अस्सी|नब्बे|सौ|डेढ़|ढाई"
)
_AMT_WORD_MR = "एक|दोन|तीन|चार|पाच|सहा|सात|आठ|नऊ|दहा|पंधरा|वीस|पंचवीस|तीस|चाळीस|पन्नास|साठ|सत्तर|ऐंशी|नव्वद|शंभर|दीड|अडीच"
_AMT_UNIT = "हज़ार|हजार|हज़ारों|हजारों|लाख|लाखों|करोड़|करोड|कोटी|सौ|शे|शंभर"
BUDGET_CONFIRM_ML = [
    devx(
        r"(?:बजट|कीमत|दाम|मूल्य|रेट|खर्च|खर्चा|किंमत|दर|रकम|पैसे|बजेट|खर्चाची)\s*(?:है|हैं|होगा|रहेगा|आहे|असेल|:|-|–|लगभग|करीब|सुमारे|अंदाजे|तक|पर्यंत|फिक्स)*\s*"
        rf"(?:₹|रु\.?|रुपये|रुपए|रुपयां?)?\s*(?:\d[\d,]*(?:\.\d+)?|(?:{_AMT_WORD_HI}|{_AMT_WORD_MR}))\s*(?:{_AMT_UNIT}|रुपये|रुपए|रुपयां?|रु\.?|k|K)?(?:पर्यंत|च्या)?"
    ),
    devx(rf"\d[\d,]*(?:\.\d+)?\s*(?:रुपये|रुपए|रुपयां?|रु\.?|हज़ार|हजार|हज़ारों|हजारों|लाख|लाखों|करोड़|करोड|कोटी)(?:पर्यंत|च्या)?"),
    devx(rf"(?:{_AMT_WORD_HI}|{_AMT_WORD_MR})\s+(?:{_AMT_UNIT})(?:\s+(?:रुपये|रुपए|रुपयां?))?"),
    devx(rf"(?:{_AMT_WORD_HI}|{_AMT_WORD_MR})\s+(?:रुपये|रुपए|रुपयां?)"),
    lat(
        r"\b(?:budget|rate|price|cost|kharcha|kharch|paise|rakam|daam|dam)\s*(?:hai|hoga|rahega|:|-|around|lagbhag|approx(?:imately)?|tak|fix)?\s*"
        r"(?:rs\.?|rupees?|rupaye|rupaiye|₹|inr)?\s*\d[\d,]*(?:\.\d+)?\s*(?:k|hazaar|hazar|lakh|lac|rupaye|rupaiye|rupees|rs)?\b"
    ),
    lat(r"\b\d[\d,]*(?:\.\d+)?\s*(?:k\s)?(?:rupaye|rupaiye|rupay|rupees|rs|hazaar|hazar|lakh|lac|lakhs)\b"),
    lat(r"\b(?:\d+|ek|do|teen|char|paanch|panch|das|bees|pachees|pachaas|pachas|sau|dedh|dhai)\s+(?:hazaar|hazar|lakh|lac)(?:\s+(?:rupaye|rupaiye|rupees|rs))?\b"),
]
BUDGET_MENTION_ML = [
    dev("बजट", "बजेट", "कीमत", "दाम", "रेट", "खर्च", "खर्चा", "किंमत", "पैसे", "रकम", "भाव", "चार्ज", "शुल्क", "दर", ends=True),
    lat(r"\b(?:budget|cost|price|pricing|quote|kharcha|kharch|paise|daam|dam|rate|rates|charges)\b"),
]

# ---------------------------------------------------------------------------
# Platform
# ---------------------------------------------------------------------------

_TECH_DEV = (
    "वर्डप्रेस|वूकॉमर्स|शॉपिफाई|विक्स|स्क्वेयरस्पेस|वेबफ्लो|रिएक्ट(?:\\s?नेटिव)?|नेक्स्ट\\s?जेएस|व्यू|एंगुलर|जैंगो|जंगो|डिजैंगो|फ्लास्क|फास्टएपीआई|नोड(?:\\s?जेएस)?|लारावेल|"
    "पीएचपी|एचटीएमएल|सीएसएस|जावास्क्रिप्ट|टाइपस्क्रिप्ट|पायथन|पाइथन|फ्लटर|कोटलिन|एंड्रॉइड|एंड्रॉयड|अँड्रॉइड|ॲन्ड्रॉइड|आईओएस|आयओएस|आईफोन|फायरबेस|सुपाबेस|मोंगोडीबी|"
    "माईएसक्यूएल|मायएसक्यूएल|पोस्टग्रे(?:एसक्यूएल)?|एसक्यूएलाइट|एडब्ल्यूएस|वर्सेल|नेटलिफाई|हेरोकू|एज़्योर|एझर|बूटस्ट्रैप|टेलविंड|पावर\\s?बीआई|टेबलो|एक्सेल|गूगल\\s+शीट्स|गूगल\\s+शीट"
)
PLATFORM_CONFIRM_ML = [
    dev(*_TECH_DEV.split("|"), ends=True) if False else devx(rf"(?:{_TECH_DEV})(?:{_ENDINGS})"),
    devx(r"(?:होस्टिंग|होस्ट)\s+(?:पर|वर|में|मध्ये|को)\s+\S+"),
    devx(r"(?:मेरे|हमारे|माझ्याकडे|आमच्याकडे)\s+(?:पास\s+)?(?:[^\s।.;\n]+\s+){0,2}?(?:डोमेन|होस्टिंग|सर्वर)\s*(?:है|हैं|आहे|आहेत)?"),
    devx(r"(?:डोमेन|होस्टिंग|सर्वर)\s+(?:मेरे|हमारे)\s+पास\s+(?:है|हैं)"),
    lat(r"\b(?:mere|hamare)\s+(?:paas|pass)\s+(?:\w+\s+){0,2}?(?:domain|hosting|server)\b"),
    lat(r"\b(?:domain|hosting|server)\s+(?:mere|hamare)\s+(?:paas|pass)\s+(?:hai|hain)\b"),
    lat(r"\b(?:hosting|deploy(?:ment)?)\s+(?:par|pe|per|me|mein)\s+\w+"),
]
PLATFORM_MENTION_ML = [
    dev("मोबाइल", "मोबाईल", "डेस्कटॉप", "होस्टिंग", "डोमेन", "सर्वर", "रिस्पॉन्सिव", "रिस्पॉन्सिव्ह", "क्रॉस\\s+प्लेटफॉर्म", "क्रॉस-प्लेटफॉर्म", "तैनाती", ends=True),
    lat(r"\b(?:mobile|desktop|hosting|domain|deploy\w*|responsive|server|cross[-\s]platform)\b"),
]

# ---------------------------------------------------------------------------
# Design / branding
# ---------------------------------------------------------------------------

_COLOUR_LIST_DEV = rf"(?:{COLOUR_DEV})(?:\s*(?:,|और|व|तथा|आणि|&|एवं|तसेच)\s*(?:{COLOUR_DEV}))*"
_COLOUR_LIST_HG = rf"{COLOUR_HG}(?:\s*(?:,|aur|and|&)\s*{COLOUR_HG})*"
DESIGN_CONFIRM_ML = [
    devx(rf"(?:रंग|कलर|रंगां?चा|रंगसंगती|रंगों)\s*(?:है|हैं|होगा|होंगे|:|-|–|आहे|असेल|असतील|रखें|रखना|चाहिए|हवा|हवे)?\s*{_COLOUR_LIST_DEV}"),
    devx(rf"{_COLOUR_LIST_DEV}\s+(?:रंग|थीम|कलर|रंगाची|रंगसंगती|रंगां?चा|रंगों|कलर\s+स्कीम|पैलेट)"),
    devx(rf"{_COLOUR_LIST_DEV}\s+(?:और|आणि|व)\s+{_COLOUR_LIST_DEV}\s+(?:थीम|रंग|कलर)"),
    devx(rf"(?:{COLOUR_DEV})\s+(?:का|की|के|चा|ची|चे)\s+(?:इस्तेमाल|प्रयोग|वापर|उपयोग)"),
    devx(r"(?:लोगो|ब्रांड|ब्रँड|डिज़ाइन|डिजाइन|डिझाइन|मॉकअप|फिग्मा|ब्रांडिंग)\s+(?:मेरे\s+पास\s+|माझ्याकडे\s+|आमच्याकडे\s+|हमारे\s+पास\s+)(?:है|हैं|तैयार\s+है|तैयार\s+हैं|उपलब्ध|आहे|आहेत|तयार\s+आहे)|(?:लोगो|ब्रांड|ब्रँड|डिज़ाइन|डिजाइन|डिझाइन|मॉकअप|फिग्मा|ब्रांडिंग)\s+(?:तैयार\s+है|तैयार\s+हैं|तयार\s+आहे|संलग्न|भेज\s+दिया|भेजा|अटैच|उपलब्ध\s+है)"),
    devx(r"(?:मेरे|हमारे|माझ्याकडे|आमच्याकडे)\s+(?:पास\s+)?(?:[^\s।.;\n]+\s+){0,2}?(?:लोगो|डिज़ाइन|डिजाइन|डिझाइन|मॉकअप|फिग्मा|ब्रांड\s+गाइड|ब्रँड\s+गाइड)"),
    devx(r"(?:फिग्मा|वायरफ्रेम|मॉकअप|स्टाइल\s+गाइड|ब्रांड\s+गाइडलाइन|ब्रँड\s+गाइडलाइन|ब्रांड\s+किट|ब्रँड\s+किट)"),
    lat(rf"\b(?:rang|color|colour|colours?)\s*(?:hai|hoga|honge|:|-|rakho|rakhna|chahiye)?\s*{_COLOUR_LIST_HG}"),
    lat(rf"\b{_COLOUR_LIST_HG}\s+(?:rang|color|colour|theme|colour\s+scheme|palette)\b"),
    lat(rf"\b{_COLOUR_LIST_HG}\s+(?:aur|and)\s+{_COLOUR_LIST_HG}\s+(?:theme|rang|color)\b"),
    lat(r"\b(?:mere|hamare)\s+(?:paas|pass)\s+(?:\w+\s+){0,2}?(?:logo|design|mockup|mock-up|figma|brand\s+guide)\b"),
    lat(r"\b(?:logo|design|mockup|branding)\s+(?:mere|hamare)\s+(?:paas|pass)\s+(?:hai|hain|ready)\b"),
    lat(r"\b(?:logo|design|branding)\s+(?:hai|ready|attached|bhej\s+diya|bhejaa)\b"),
]
DESIGN_MENTION_ML = [
    dev("डिज़ाइन", "डिजाइन", "डिझाइन", "लोगो", "ब्रांडिंग", "ब्रँडिंग", "रंग", "कलर", "थीम", "लेआउट", "स्टाइल", "लुक", "दिखावट", "रूप", "दिसायला", "रंगसंगती", "शैली", ends=True),
    lat(r"\b(?:design|logo|branding|rang|colou?rs?|theme|layout|look|style|ui|ux)\b"),
]

# ---------------------------------------------------------------------------
# Revisions and support
# ---------------------------------------------------------------------------

_REV_HI = "बदलाव|रिवीजन|रिवीज़न|संशोधन|एडिट|सुधार|एडिटिंग|बदल|परिवर्तन"
_REV_MR = "बदल|बदलांचे|सुधारणा|रिव्हिजन|रीव्हिजन|दुरुस्त्या|एडिट|संपादन|बदलाव"
_SUP_DUR = "दिन|दिवस|हफ्ते|हफ्ता|आठवडे|सप्ताह|महीने|महिने|महिना|साल|वर्ष|वर्षे"
REVISIONS_CONFIRM_ML = [
    devx(rf"(?:{NUMD})\s+(?:बार\s+|वेळा\s+|राउंड\s+(?:के\s+)?|राउंड्स\s+(?:के\s+)?|फेऱ्या\s+)?(?:{_REV_HI}|{_REV_MR})(?:ों|ांचे|ांचा)?"),
    devx(rf"(?:{_REV_HI}|{_REV_MR})(?:ों)?\s+(?:के\s+|चे\s+)?(?:{NUMD})\s+(?:राउंड|बार|वेळा|फेऱ्या)"),
    devx(rf"(?:{NUMD})\s+(?:राउंड|चक्र|फेऱ्या|राउंड्स)\s+(?:के\s+|चे\s+|चा\s+)?(?:{_REV_HI}|{_REV_MR})"),
    devx(r"(?:अनलिमिटेड|असीमित|अमर्यादित|जितने\s+चाहें|जितनी\s+बार\s+चाहें|कितीही)\s+(?:बदलाव|रिवीजन|संशोधन|बदल|एडिट|सुधारणा)"),
    devx(rf"(?:मेंटेनेंस|मेंटेनन्स|सपोर्ट|वारंटी|देखभाल|रखरखाव|सहाय्य)\s+(?:के\s+|चे\s+|साठी\s+|का\s+)?(?:{NUMD})\s+(?:{_SUP_DUR})"),
    devx(rf"(?:{NUMD})\s+(?:{_SUP_DUR})\s*(?:का|की|के|चे|ची|चा)?\s*(?:मेंटेनेंस|मेंटेनन्स|सपोर्ट|वारंटी|देखभाल|रखरखाव|सहाय्य)"),
    devx(r"(?:कोई\s+बदलाव\s+नहीं|बिना\s+बदलाव|बदल\s+नाहीत|कोणतेही\s+बदल\s+नाहीत)"),
    lat(r"\b(?:\d+|ek|do|teen|char|chaar|paanch|panch|chhe|saat|barah)\s+(?:din|hafte|mahine|saal|week|weeks|months?|days?|years?)\s+(?:ka|ki|ke)\s+(?:support|maintenance|warranty)\b"),
    lat(r"\b(?:\d+|ek|do|teen|char|chaar|paanch|panch|unlimited)\s+(?:rounds?\s+(?:of\s+)?)?(?:revisions?|changes|edits|badlav|badlaav|badlao|round)\b"),
    lat(r"\b(?:\d+|ek|do|teen|char|chaar|paanch)\s+(?:baar|bar)\s+(?:changes?|badlav|badlaav|revision|revisions|edit|edits)\b"),
    lat(r"\b(?:support|maintenance|warranty)\s+(?:\d+|ek|do|teen|char|chaar|paanch|chhe|saat|barah)\s+(?:din|hafte|mahine|saal|week|weeks|months?|days?|years?)\b"),
    lat(r"\b(?:koi\s+change\s+nahi|no\s+changes|bina\s+change)\b"),
]
REVISIONS_MENTION_ML = [
    dev("बदलाव", "रिवीजन", "सुधार", "मेंटेनेंस", "मेंटेनन्स", "सपोर्ट", "बदल", "देखभाल", "रखरखाव", "सुधारणा", "दुरुस्ती", "संपादन", ends=True),
    lat(r"\b(?:revisions?|tweaks|maintenance|support|badlav|badlaav|changes)\b"),
]

# ---------------------------------------------------------------------------
# Decision maker
# ---------------------------------------------------------------------------

_APPROVE_HI = "मंजूरी|अप्रूवल|अप्रूव|स्वीकृति|फाइनल|मंजूर|तय|फैसला|निर्णय|सहमति|इजाज़त|इजाजत|परमिशन|अनुमति"
DECISION_CONFIRM_ML = [
    devx(rf"(?:मेरे|हमारे|मेरी|हमारी)\s+(?:[^\s।.;\n]+\s+){{0,2}}?(?:{_APPROVE_HI})\s+(?:देंगे|देगा|देगी|करेंगे|करेगा|करेगी|कर\s+देंगे|करेंगे)"),
    devx(rf"(?:मेरे|हमारे)\s+(?:[^\s।.;\n]+\s+){{0,2}}?(?:देखेंगे|देखेगा|देखेगी|मंजूर\s+करेंगे|अप्रूव\s+करेंगे|तय\s+करेंगे|फाइनल\s+करेंगे)"),
    devx(r"(?:मैं|हम)\s+(?:खुद\s+|ख़ुद\s+|स्वयं\s+)?(?:[^\s।.;\n]+\s+){0,2}?(?:अप्रूवल|अप्रूव|मंजूरी|मंजूर|स्वीकृति|फाइनल|तय|देखूँगा|देखूंगा|देखूंगी)(?:\s+(?:दे\s+दूँगा|दे\s+दूंगा|दे\s+दूंगी|दूँगा|दूंगा|दूंगी|करूँगा|करूंगा|करूँगी|करूंगी|करेंगे|करूँ|देंगे))?"),
    devx(r"(?:फाइनल\s+|अंतिम\s+)?(?:अप्रूवल|मंजूरी|मंज़ूरी|अप्रूव)\s+(?:मेरे|हमारे|मेरी|हमारी)\s+(?:[^\s।.;\n]+\s+){0,2}?(?:देंगे|देगा|देगी|करेंगे|करेगा|करेगी)"),
    devx(r"(?:अप्रूव|मंजूर|फाइनल|तय)\s+(?:मैं|हम)\s+(?:खुद\s+)?(?:करूँगा|करूंगा|करूंगी|करेंगे)"),
    devx(r"(?:फाइनल\s+|अंतिम\s+)?(?:अप्रूवल|मंजूरी|मंज़ूरी|स्वीकृति)\s+(?:मैं|हम)\s+(?:खुद\s+|ख़ुद\s+)?(?:दूँगा|दूंगा|दूंगी|दे\s+दूँगा|दे\s+दूंगा|दे\s+दूंगी|देंगे|करूँगा|करूंगा|करेंगे)"),
    devx(r"(?:अंतिम|फाइनल)\s+(?:फैसला|निर्णय|मंज़ूरी|मंजूरी|अप्रूवल)\s+(?:मेरा|मेरी|हमारा|हमारी|मेरे|हमारे)\b[^।.;\n]{0,40}"),
    devx(r"(?:संपर्क\s+व्यक्ति|कॉन्टैक्ट\s+पर्सन|पॉइंट\s+ऑफ़?\s+कॉन्टैक्ट|निर्णय\s+लेने\s+वाला)\s*(?:है|होंगे|होगा|:|-|–)\s*[^।.;\n]{2,40}"),
    devx(r"(?:फाइनल\s+अप्रूवल|अंतिम\s+(?:मंज़ूरी|मंजूरी|फैसला|निर्णय)|फैसला\s+लेने\s+वाला|फ़ैसला\s+लेने\s+वाला)\s*[:\-–]\s*[^।.;\n]{2,40}"),
    devx(r"(?:मेरे|हमारे)\s+(?:पार्टनर|मैनेजर|बॉस|सर|मैडम|डायरेक्टर|सीईओ|मालिक|पिताजी|भैया)\s+(?:[^\s।.;\n]+\s+){0,2}?(?:देखेंगे|अप्रूव|मंजूर|तय|फाइनल)[^।.;\n]{0,30}"),
    devx(rf"(?:माझे|आमचे|माझी|आमची)\s+(?:[^\s।.;\n]+\s+){{0,2}}?(?:मंजुरी|मंजूरी|मान्यता|अप्रूव्हल|संमती|परवानगी)\s+(?:देतील|देईल|देणार|करतील|करेल)"),
    devx(r"(?:माझे|आमचे)\s+(?:[^\s।.;\n]+\s+){0,4}?(?:पाहतील|पाहील|ठरवतील|ठरवेल|मंजूर\s+करतील|अप्रूव्ह\s+करतील|अंतिम\s+करतील)[^।.;\n]{0,30}"),
    devx(r"(?:माझे|आमचे|माझी|आमची)\s+(?:[^\s।.;\n]+\s+){0,4}?(?:मंजुरी|मंजूरी|मान्यता|अप्रूव्हल|संमती|परवानगी)\s+(?:देतील|देईल|देणार|करतील|करेल)"),
    devx(r"(?:अंतिम\s+|फायनल\s+)?(?:मंजुरी|मंजूरी|मान्यता|अप्रूव्हल|संमती|परवानगी)\s+(?:आमचे|माझे|आमची|माझी)\s+(?:[^\s।.;\n]+\s+){0,2}?(?:देतील|देईल|देणार|करतील|करेल)"),
    devx(r"(?:मी|आम्ही)\s+(?:स्वतः\s+|स्वतः|स्वत:\s+)?(?:[^\s।.;\n]+\s+){0,2}?(?:मंजूर|मंजुर|मान्य|अप्रूव्ह|फायनल|ठरव)\s*(?:करेन|करू|करणार|करीन|करतो|करते)?"),
    devx(r"(?:अंतिम|फायनल)\s+(?:निर्णय|मंजुरी|मंजूरी|मान्यता)\s+(?:माझा|माझी|आमचा|आमची|माझे|आमचे)\b[^।.;\n]{0,40}"),
    devx(r"(?:अंतिम|फायनल)\s+(?:मंजुरी|मंजूरी|मान्यता|संमती|परवानगी)\s+(?:मी|आम्ही)\s+(?:स्वतः\s+|स्वत:\s+)?(?:देईन|देऊ|देणार|करेन|करू|करणार)"),
    devx(r"(?:संपर्क\s+व्यक्ती|कॉन्टॅक्ट\s+पर्सन)\s*(?:आहे|असतील|असेल|:|-|–)\s*[^।.;\n]{2,40}"),
    devx(r"(?:अंतिम\s+(?:मंजुरी|मंजूरी|मान्यता|निर्णय)|फायनल\s+(?:मंजुरी|निर्णय)|निर्णय\s+घेणारी\s+व्यक्ती)\s*[:\-–]\s*[^।.;\n]{2,40}"),
    lat(
        r"\b(?:main|mai|mein|hum|ham)\s+(?:khud\s+)?(?:\w+\s+)?(?:approve|approval|decide|sign\s?off|final|dekh)\s*(?:karunga|karungi|karenge|dunga|dungi|denge|lunga|lenge|kar\s+dunga)?\b"
    ),
    lat(r"\b(?:approve|approval|decide|final)\s+(?:main|mai|mein|hum|ham)\s+(?:\w+\s+)?(?:karunga|karungi|karenge|dunga|denge)\b"),
    lat(r"\b(?:final\s+)?(?:approval|approve|sign\s?off|decision)\s+(?:mere|hamare|meri|hamari)\s+(?:\w+\s+){0,2}?(?:denge|dega|degi|karenge|karega|karegi)\b"),
    lat(
        r"\b(?:mere|hamare)\s+(?:\w+\s+){1,2}?(?:approve|approval|decide|dekhenge|dekhega|final|sign\s?off)\s*(?:karenge|karega|karegi|denge|dega|degi)\b[^.;\n]{0,30}"
    ),
    lat(r"\bfinal\s+(?:decision|approval|faisla)\s+(?:mera|meri|hamara|hamari|mere|hamare)\b[^.;\n]{0,40}"),
    lat(r"\b(?:point\s+of\s+contact|contact\s+person|sampark\s+vyakti)\s+(?:hai|honge|hoga|:|-)\s*[^.;\n]{2,40}"),
]

# ---------------------------------------------------------------------------
# Vague words: (pattern, category, why or None for the category default)
# ---------------------------------------------------------------------------

_APP_NOUNS_DEV = "वेबसाइट|साइट|ऐप|ॲप|एप|एप्लिकेशन|ऍप्लिकेशन|प्रोजेक्ट|प्लेटफॉर्म|सिस्टम|टूल|सॉफ्टवेयर|पेज|पोर्टल|डैशबोर्ड|काम"

VAGUE_ML = [
    # design / style
    (dev("मॉडर्न", "मॉडर्न", "आधुनिक", "क्लीन", "साफ़\\s*-?\\s*सुथरा", "साफ\\s+सुथरा", "साफसुथरा", "मिनिमल", "मिनिमलिस्ट", "स्टाइलिश", "एलिगेंट", "ट्रेंडी", "प्रीमियम", "शानदार", "जबरदस्त", "ज़बरदस्त", "झक्कास", "मस्त", "कूल", "फ्रेश", "स्वच्छ", "छान", "देखणे", "देखणी", "देखणा", "आकर्षक", "खूबसूरत", "खूबसुरत", "सुंदर", "क्रिएटिव", "क्रिएटिव्ह", "बढ़िया", "बढिया", "प्रोफेशनल", "प्रोफेशनल्", ends=True), "design", None),
    (devx(r"(?:अच्छा|अच्छी|अच्छे|चांगला|चांगली|चांगले|चांगल्या)\s+(?:दिखे|दिखना|दिखने|दिखाई|लगे|लुक|दिसावे|दिसायला|दिसणारी|दिसणारे|दिसणारा|डिज़ाइन|डिजाइन|डिझाइन)"), "design", None),
    (devx(r"(?:यूज़र|यूजर|युजर|वापरकर्ता)\s*[-]?\s*(?:फ्रेंडली|फ्रेंडली|फ्रेन्डली)|इस्तेमाल\s+में\s+आसान|इस्तेमाल\s+करने\s+में\s+आसान|आसान\s+(?:इस्तेमाल|उपयोग)|वापरायला\s+सोपे|वापरण्यास\s+सोपे|सोपे\s+वापरता\s+येईल|सहज\s+वापर"),
     "design", "Usability word with no fixed meaning. Who the users are and what they must find easy is not stated."),
    (devx(r"(?:मेरे|हमारे)\s+(?:\S+\s+)?(?:को|को\s+)?\S+\s+(?:जैसा|जैसी|जैसे)\s+(?:स्टाइल|डिज़ाइन|डिजाइन|लुक)"), "design", "A reference, not a specification. Which parts to copy are not stated."),
    (lat(r"\b(?:mast|badhiya|badiya|bdiya|zabardast|jabardast|sundar|jhakaas|jhakas|solid\s+look|ekdum\s+(?:badhiya|mast|solid|zabardast|first\s+class|set)|sahi\s+(?:dikhna|dikhe|look)|(?:achha|accha|acha|achhi|acchi)\s+(?:dikhna|dikhe|dikhne|look|design|lage)|achha|achhi|acchi|accha|acha|mazedar|shandar|shaandar)\b"), "design", None),
    (lat(r"\b(?:aasan|asaan|easy)\s+(?:ho|hona|use|interface|to\s+use)\b|\buser\s*friendly\b|\bintuitive\b"), "design",
     "Usability word with no fixed meaning. Who the users are and what they must find easy is not stated."),
    # deadline
    (dev("जल्दी", "जल्द", "जल्द\\s+से\\s+जल्द", "जल्दी\\s+से\\s+जल्दी", "जितनी\\s+जल्दी\\s+हो\\s+सके", "तुरंत", "तुरन्त", "फौरन", "फ़ौरन", "अर्जेंट", "अर्जेन्ट", "फटाफट", "तेजी\\s+से", "तेज़ी\\s+से", "शीघ्र", "जल्दी\\s+ही", "इमीडिएटली",
          "लवकर", "लवकरात\\s+लवकर", "तातडीने", "तातडीचे", "तातडीची", "अर्जंट", "ताबडतोब", "लगेच", "झटपट", "त्वरित", "शक्य\\s+तितक्या\\s+लवकर", "लवकरच", ends=True), "deadline", None),
    (devx(r"(?:आज|आजच|कल|परसों|उद्या|परवा)\s*(?:ही|तक|पर्यंत)?|(?:अगले|इस|अगली|पुढच्या|या|पुढील)\s+(?:हफ्ते|हफ्ता|सप्ताह|महीने|महीना|आठवड्यात|आठवड्यापर्यंत|महिन्यात|महिन्यापर्यंत|आठवडा|महिना)|(?:इस|इसी|या)\s+(?:हफ्ते|महीने|आठवड्यात|महिन्यात)|महीने\s+के\s+(?:अंत|आखिर)|महिन्याच्या\s+(?:शेवटी|अखेर)"), "deadline",
     "Relative time, not a calendar date. The exact date is needed."),
    (lat(r"\b(?:jaldi|jldi|jaldi\s+se\s+jaldi|jald\s+se\s+jald|turant|fatafat|shighra|shigra|abhi\s+ke\s+abhi|aaj\s+hi|jitni\s+jaldi\s+ho\s+sake)\b"), "deadline", None),
    (lat(r"\b(?:aaj|kal|parso|agle\s+(?:hafte|mahine)|is\s+(?:hafte|mahine)|agla\s+(?:hafta|mahina)|mahine\s+ke\s+(?:end|ant))\b(?:\s+tak)?"), "deadline",
     "Relative time, not a calendar date. The exact date is needed."),
    # budget
    (dev("सस्ता", "सस्ती", "सस्ते", "सस्त्यात", "स्वस्त", "किफायती", "किफ़ायती", "परवडणारे", "परवडणारी", "परवडणारा", "बजट\\s+फ्रेंडली", "बजेट\\s+फ्रेंडली", "कम\\s+बजट", "कमी\\s+बजेट", "कम\\s+खर्च", "कमी\\s+खर्च", "कम\\s+(?:कीमत|दाम|रेट)", "कमी\\s+(?:किंमत|दर|दरात)", "बजट\\s+में", "बजेटमध्ये", "बजेट\\s+मध्ये", "वाजवी\\s+(?:दर|किंमत|दरात)", "रीजनेबल\\s+(?:रेट|प्राइस|दाम)", "रीजनेबल", "खिशाला\\s+परवडेल", ends=True), "budget", None),
    (devx(r"(?:ज़्यादा|ज्यादा|जास्त)\s+(?:महंगा|महँगा|महाग)\s+(?:नहीं|नको|नाही)"), "budget", None),
    (lat(r"\b(?:sasta|sasti|saste|sastha|kam\s+(?:budget|kharcha|kharch|paise|rate|price|daam)|thoda\s+(?:sasta|kam)|zyada\s+mehenga\s+nahi|jyada\s+mehenga\s+nahi|zyada\s+mehnga\s+nahi|budget\s+me|budget\s+mein|kifayati|reasonable\s+rate)\b"), "budget", None),
    # features / scope
    (dev("सिंपल", "सिम्पल", "सादा", "साधा", "साधी", "साधे", "सोपे", "सोपी", "सोपा", "सोपं", "सोप्पं", "साधं", "बेसिक", "मूलभूत", "कॉम्प्लेक्स", "एडवांस्ड", "एडवांस", "पावरफुल", "स्मार्ट", "फुल\\s+फीचर्ड", ends=True), "features",
     "Can mean few features or only a plain look. Which one is not stated."),
    (devx(rf"(?:छोटा\s+सा|छोटी\s+सी|छोटे\s+से|छोटेसे|छोटीशी|छोटासा|बड़ा|बड़ी|बड़े|मोठा|मोठी|मोठे)\s+(?:\S+\s+){{0,2}}?(?:{_APP_NOUNS_DEV})(?:{_ENDINGS})"), "features",
     "Can mean few features or only a plain look. Which one is not stated."),
    (devx(r"(?:सब\s+कुछ|सारे\s+(?:फीचर्स|फ़ीचर्स|फंक्शन्स)|सभी\s+(?:फीचर्स|फ़ीचर्स|सुविधाएँ|सुविधाएं|फंक्शन)|सारी\s+(?:सुविधाएँ|सुविधाएं)|सगळे\s+फीचर्स|सर्व\s+फीचर्स|सर्व\s+सुविधा|सगळं\s+काही|सर्वकाही|जरूरी\s+फीचर्स|ज़रूरी\s+फीचर्स|सामान्य\s+फीचर्स|नेहमीचे\s+फीचर्स|आवश्यक\s+फीचर्स|स्टैंडर्ड\s+फीचर्स|स्टँडर्ड\s+फीचर्स)"), "features", None),
    (devx(r"(?:वगैरह|वगैरा|इत्यादि|आदि|वगैरे|इत्यादी|और\s+भी|आणि\s+बरेच\s+काही|आणि\s+इतर|वगैरह\s+वगैरह)"), "features", "Open-ended list. What else is included is not stated."),
    (devx(rf"(?:{BRAND_DEV})\s+(?:जैसा|जैसी|जैसे|सारखे|सारखी|सारखा|वाला|वाली|की\s+तरह|प्रमाणे)"), "features", "A reference product. Which parts of it should be copied is not stated."),
    (devx(rf"(?:{BRAND_DEV})\s+(?:जैसा|जैसी|जैसे)\s+(?:ही\s+)?(?:वेबसाइट|ऐप|साइट|प्लेटफॉर्म|सिस्टम)"), "features", "A reference product. Which parts of it should be copied is not stated."),
    (lat(r"\b(?:chhota\s+sa|chhoti\s+si|chhote\s+se|chota\s+sa|choti\s+si|bada\s+sa|badi\s+si|thoda\s+sa|basic\s+sa|simple\s+sa|simple\s+si)\s+(?:\w+\s+){0,2}?(?:website|site|app|application|project|store|shop|platform|system|tool|software|page|portal|dashboard|kaam)\b|\b(?:basic|simple)\s+sa\b"), "features",
     "Can mean few features or only a plain look. Which one is not stated."),
    (lat(r"\b(?:sab\s+kuch|sabhi\s+features|saare\s+features|sare\s+features|saari\s+features|sab\s+features|zaroori\s+features|jaruri\s+features|standard\s+features|sab\s+kuchh|jo\s+bhi\s+zaroori)\b"), "features", None),
    (lat(r"\b(?:wagairah|wagaira|vagaira|vagairah|waghera|and\s+so\s+on|aur\s+bhi|etcetera)\b"), "features", "Open-ended list. What else is included is not stated."),
    (lat(rf"\b{BRAND_HG}\s+(?:jaisa|jaisi|jaise|ke\s+jaisa|ke\s+jaise|ki\s+tarah|type|wala|wali|jaisa\s+hi)\b|\b{BRAND_HG}\s+(?:clone)\b"), "features", "A reference product. Which parts of it should be copied is not stated."),
    # pages
    (devx(r"(?:कुछ|कई|काही|अनेक|बरीच|बरेच|दो-तीन|दो\s+तीन|दोन-तीन|दोन\s+तीन|थोड़े|थोडे|थोड्या)\s+(?:पेज|पृष्ठ|पेजेस|स्क्रीन|सेक्शन|पाने|पान)(?:ों)?"), "pages", None),
    (lat(r"\b(?:kuch|kai|kayi|do[-\s]teen|thode|thoda)\s+(?:pages?|screens?|sections?)\b"), "pages", None),
    # definition of done
    (devx(r"(?:बिल्कुल|बिलकुल|एकदम|अगदी)\s+(?:सही|ठीक|बरोबर|परफेक्ट)|(?:सही|ठीक|व्यवस्थित)\s+(?:से\s+)?(?:काम|चले|चालले|चालेल|चलना)|बग\s+(?:फ्री|नहीं)|कोई\s+बग\s+नहीं|बग\s+नसावेत|परफेक्ट|(?:अच्छी|हाई|बेस्ट|उत्तम|चांगल्या)\s+(?:क्वालिटी|दर्जा|दर्जाचे)|फुली\s+फंक्शनल|पूरी\s+तरह\s+से\s+काम|उत्कृष्ट"), "done", None),
    (lat(r"\b(?:sahi\s+se\s+(?:kaam|chalna|chale)|theek\s+(?:se|thaak)\s+(?:kaam|chale)|ekdum\s+(?:sahi|perfect)|quality\s+(?:achhi|acchi|badhiya|top)|sab\s+kuch\s+sahi|bina\s+bug)\b"), "done", None),
    # revisions
    (devx(r"(?:थोड़े|थोड़ी|थोडे|थोडी|कुछ|काही|छोटे|किरकोळ|छोटा|छोटी)\s+(?:बदलाव|बदल|एडिटिंग|एडिट|संशोधन|सुधारणा|रिवीजन)(?:ों)?"), "revisions", None),
    (lat(r"\b(?:thode|thoda|kuch|chhote|chote)\s+(?:changes?|badlav|badlaav|edits?|revisions?)\b"), "revisions", None),
    # platform
    (devx(r"(?:सभी|हर|सब|सर्व|कोणत्याही|कुठल्याही)\s+(?:डिवाइस|डिव्हाइस|ब्राउज़र|ब्राउजर|ब्राउझर)(?:ों)?|मोबाइल\s*[-]?\s*फ्रेंडली|मोबाईल\s*[-]?\s*फ्रेंडली|क्रॉस\s*[-]?\s*प्लेटफॉर्म"), "platform", None),
    (lat(r"\b(?:sab|sabhi|har)\s+(?:devices?|browsers?)\b|\bmobile\s+friendly\b"), "platform", None),
]

# ---------------------------------------------------------------------------
# Combined lists used by the engine
# ---------------------------------------------------------------------------

CONFIRM_ML = {
    "pages": PAGES_CONFIRM_ML,
    "deadline": DEADLINE_CONFIRM_ML,
    "done": DONE_CONFIRM_ML,
    "content": CONTENT_CONFIRM_ML,
    "budget": BUDGET_CONFIRM_ML,
    "platform": PLATFORM_CONFIRM_ML,
    "design": DESIGN_CONFIRM_ML,
    "revisions": REVISIONS_CONFIRM_ML,
    "decision": DECISION_CONFIRM_ML,
}
MENTION_ML = {
    "pages": PAGES_MENTION_ML,
    "deadline": DEADLINE_MENTION_ML,
    "done": DONE_MENTION_ML,
    "content": CONTENT_MENTION_ML,
    "budget": BUDGET_MENTION_ML,
    "platform": PLATFORM_MENTION_ML,
    "design": DESIGN_MENTION_ML,
    "revisions": REVISIONS_MENTION_ML,
}
FEATURES_MENTION_ML = [
    dev("फीचर्स", "फ़ीचर्स", "फीचर", "सुविधाएँ", "सुविधाएं", "सुविधा", "फंक्शन", "फंक्शनैलिटी", "विशेषताएं", "वैशिष्ट्ये", "वैशिष्ट्य", ends=True),
    lat(r"\b(?:features?|functionality|suvidha(?:ye|en)?)\b"),
]

# Risk-flag phrases in Hindi, Marathi and Hinglish (the same flags, the same advice texts as English).
FLAG_ML = {
    "unlimited": [
        devx(r"(?:अनलिमिटेड|असीमित|अमर्यादित|कितीही)\s+(?:बदलाव|रिवीजन|संशोधन|बदल|एडिट|सपोर्ट|सुधारणा|राउंड)(?:ों)?"),
        devx(r"(?:जितने|जितनी\s+बार|जितना)\s+(?:चाहें|चाहूँ|चाहूं|चाहिए|हवे)\s+(?:बदलाव|रिवीजन|एडिट|बदल)?[^।.;\n]{0,30}"),
        devx(r"(?:बदलाव|रिवीजन|एडिट|बदल)\s+(?:कभी\s+भी|जब\s+भी|कधीही|केव्हाही)\s*[^।.;\n]{0,20}"),
        lat(r"\b(?:unlimited|jitne)\s+(?:changes|revisions?|edits|badlav|badlaav|baar)\b|\bjitni\s+baar\s+(?:chahe|chahiye|chahun|chahu)\b|\bkabhi\s+bhi\s+(?:changes|badlav|edit)\b"),
    ],
    "unpaid": [
        devx(r"(?:फ्री|मुफ़्त|मुफ्त|फुकट|विनामूल्य)\s+(?:में|मे|ट्रायल|सैंपल|सॅम्पल|टेस्ट|डेमो|काम)|बिना\s+(?:पैसे|भुगतान|पेमेंट)|बिना\s+पैसों\s+के|फ्री\s+ऑफ़?\s+चार्ज|पहला\s+(?:प्रोजेक्ट|काम)\s+फ्री|पहिले\s+(?:काम|प्रोजेक्ट)\s+फुकट|पहले\s+सैंपल\s+बनाकर|सैंपल\s+वर्क"),
        lat(r"\b(?:free\s+(?:me|mein|mai|trial|sample|test|demo)|bina\s+(?:paise|payment|paison)|muft|mufat|pehla\s+(?:project|kaam)\s+free|sample\s+work\s+pehle|free\s+of\s+charge)\b"),
    ],
    "future_income": [
        devx(r"(?:एक्सपोज़र|एक्सपोजर|इक्विटी|रेवेन्यू\s+शेयर|प्रॉफिट\s+शेयर|मुनाफे\s+में\s+हिस्सा|फायदे\s+में\s+हिस्सा|कमाई\s+होने\s+पर|कमाई\s+के\s+बाद|कमाई\s+झाल्यावर|नफ्यात\s+वाटा|नफा\s+वाटा|नफ्यातील\s+वाटा)[^।.;\n]{0,30}"),
        lat(r"\b(?:exposure|equity|revenue\s+share|profit\s+share|munafe\s+me\s+hissa|kamai\s+hone\s+par|kamai\s+ke\s+baad|paise\s+tab\s+denge\s+jab)\b"),
    ],
    "pay_later": [
        devx(r"(?:पेमेंट|भुगतान|पैसे|पैसा)\s+(?:बाद\s+में|काम\s+के\s+बाद|डिलीवरी\s+के\s+बाद|बाद\s+मे|नंतर|काम\s+झाल्यावर)|बाद\s+में\s+(?:पेमेंट|भुगतान|पैसे)|एडवांस\s+नहीं|अडवान्स\s+नाही|ऍडव्हान्स\s+नाही|बिना\s+एडवांस|एडवांस\s+(?:नहीं\s+दूँगा|नहीं\s+दूंगा)|पूरा\s+पेमेंट\s+(?:डिलीवरी|काम)\s+के\s+बाद|नंतर\s+पेमेंट|पेमेंट\s+नंतर"),
        lat(r"\b(?:payment|paise|paisa)\s+(?:baad\s+(?:me|mein)|baad\s+mein|kaam\s+ke\s+baad|delivery\s+ke\s+baad|baad\s+me)\b|\bbaad\s+(?:me|mein)\s+(?:payment|paise)\b|\b(?:advance\s+nahi|no\s+advance|bina\s+advance|advance\s+nahin)\b|\bpura\s+payment\s+(?:delivery|kaam)\s+ke\s+baad\b"),
    ],
    "rush": [
        devx(r"(?:आज\s+(?:ही|रात|शाम)|आजच|कल\s+(?:तक|सुबह|शाम)|उद्या\s+(?:पर्यंत|सकाळी|संध्याकाळी)|रातोंरात|रात\s+तक|आज\s+रात\s+तक|आजच्या\s+आज|२४\s+घंटे|24\s+घंटे|२४\s+तास|24\s+तास|एक\s+दिन\s+में|एका\s+दिवसात|कुछ\s+घंटों\s+में|काही\s+तासांत)"),
        lat(r"\b(?:aaj\s+(?:hi|raat|shaam)|aaj\s+tak|kal\s+tak|kal\s+subah|raat\s+tak|raaton\s+raat|ek\s+din\s+(?:me|mein)|24\s+ghante|kuch\s+ghanto\s+(?:me|mein)|ghante\s+(?:me|mein)|abhi\s+ke\s+abhi)\b"),
    ],
    "always_on": [
        devx(r"(?:२४\s*[/×x]\s*७|24\s*[/×x]\s*7|चौबीसों\s+घंटे|चोवीस\s+तास|हर\s+समय\s+उपलब्ध|कभी\s+भी\s+सपोर्ट|कधीही\s+सपोर्ट|नेहमी\s+उपलब्ध|दिन\s+रात\s+सपोर्ट|सदैव\s+उपलब्ध)"),
        lat(r"\b(?:24\s*/\s*7|24x7|chaubeeson\s+ghante|hamesha\s+available|kabhi\s+bhi\s+support|din\s+raat\s+support|always\s+available)\b"),
    ],
    "understated": [
        devx(r"(?:बस|सिर्फ|केवल|फक्त|फक्त\s+एक)\s+(?:एक\s+)?(?:छोटा|छोटी|छोटे|सिंपल|साधा|साधी|छोटासा|छोटीशी|थोड़ा|थोडा)(?:\s+सा|\s+सी|\s+से)?[^।.;\n]{0,30}|(?:ज्यादा|ज़्यादा|जास्त)\s+(?:मुश्किल|कठीण|कठिण)\s+(?:नहीं|नाही)|(?:आसान|सोपे|सोपं|आसान)\s+(?:है|होगा|आहे|असेल|काम)|कुछ\s+खास\s+नहीं|काही\s+विशेष\s+नाही|(?:छोटा|छोटी)\s+सा\s+काम"),
        lat(r"\b(?:bas|sirf|bs)\s+(?:ek\s+)?(?:chhota|chhoti|chhote|chota|choti|simple|small|basic)(?:\s+(?:sa|si|se))?\b[^.;\n]{0,30}|\b(?:easy|aasan|asaan)\s+(?:hai|hoga|kaam)\b|\bzyada\s+mushkil\s+nahi\b|\bkuch\s+khaas\s+nahi\b|\bchhota\s+sa\s+kaam\b"),
    ],
    "clone": [
        devx(rf"(?:{BRAND_DEV})\s+(?:की\s+)?(?:कॉपी|क्लोन|जैसी\s+ही\s+कॉपी|की\s+तरह\s+ही)|(?:क्लोन|हूबहू\s+कॉपी|बिल्कुल\s+वैसा\s+ही|जसेच्या\s+तसे|हुबेहूब)"),
        devx(rf"(?:{BRAND_DEV})\s+(?:जैसा|जैसी|जैसे|सारखे|सारखी|सारखा)\s+(?:ही\s+)?(?:वेबसाइट|ऐप|साइट|ॲप|प्लेटफॉर्म|सिस्टम)"),
        lat(rf"\b(?:{BRAND_HG[3:-1]})\s+(?:ka\s+)?(?:clone|copy)\b|\bclone\b|\bhubahu\b|\bhoobahoo\b|\bbilkul\s+waisa\s+hi\b|\bexact\s+copy\b|\b(?:{BRAND_HG[3:-1]})\s+jaisa\s+(?:hi\s+)?(?:website|app|site|platform)\b"),
    ],
    "many_approvers": [
        devx(r"(?:मेरी|मेरे|हमारी|हमारे|माझी|माझे|आमची|आमचे)\s+(?:टीम|पार्टनर्स?|दोस्त|दोस्तों|परिवार|घरवाले|मित्र|कुटुंब)\s+(?:भी\s+)?(?:\S+\s+){0,2}?(?:देखेंगे|देखेगी|रिव्यू|चेक|अप्रूव|सुझाव|पाहतील|तपासतील|सूचना)|सब\s+लोग\s+(?:अप्रूव|देखेंगे|सहमत)|सर्वांनी\s+(?:मंजूर|पाहणे|मान्य)|कई\s+लोग\s+(?:देखेंगे|अप्रूव)"),
        lat(r"\b(?:meri|mere|hamari|hamare)\s+(?:team|partner|partners|dost|doston|family|ghar\s+wale)\s+(?:bhi\s+)?(?:\w+\s+){0,2}?(?:dekhenge|dekhegi|review|check|approve|suggestion|suggestions)\b|\bsab\s+log\s+(?:approve|dekhenge)\b|\bkai\s+log\s+(?:dekhenge|approve)\b"),
    ],
    "not_final": [
        devx(r"(?:रिक्वायरमेंट्स?|ज़रूरतें|जरूरतें|फीचर्स|स्कोप|आवश्यकता|गरजा)\s+(?:बदल\s+सकती|बदल\s+सकते|बदलेंगी|बदलेंगे|बदल\s+भी\s+सकते|बदलू\s+शकतात|बदलतील|बदलू\s+शकते)|(?:बाद\s+में|नंतर)\s+(?:बताऊँगा|बताऊंगा|बताऊंगी|बताएंगे|भेजूंगा|भेजेंगे|देईन|सांगेन|पाठवेन)|डिटेल्स?\s+(?:बाद\s+में|नंतर)|(?:बाकी|बाकि)\s+(?:डिटेल्स?|चीज़ें|चीजें|जानकारी)\s+(?:बाद\s+में|नंतर)"),
        lat(r"\b(?:requirements?|features?|scope)\s+(?:change\s+ho\s+sak\w*|badal\s+sak\w*|badal\s+jayenge|badlenge)\b|(?<!payment\s)(?<!paise\s)(?<!paisa\s)(?<!pay\s)\bbaad\s+(?:me|mein)\s+(?:bataunga|batayenge|bhejunga|bhejenge|dunga|denge)\b|\bdetails?\s+baad\s+(?:me|mein)\b|\bbaaki\s+(?:details?|cheezein|jaankari)\s+baad\s+(?:me|mein)\b"),
    ],
    "tech_buzzword": [
        devx(r"(?:एआई|ए\.?आई\.?|आर्टिफिशियल\s+इंटेलिजेंस|कृत्रिम\s+बुद्धिमत्ता|मशीन\s+लर्निंग|ब्लॉकचेन|ब्लॉकचैन|चैटबॉट|चॅटबॉट)"),
        lat(r"\b(?:ai\s+based|ai\s+wala|ai\s+wali|ai\s+se|ai\s+ka)\b"),
    ],
}

# ---------------------------------------------------------------------------
# Language detection
# ---------------------------------------------------------------------------

_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
_LATIN_WORD = re.compile(r"[A-Za-z]+")
_LETTER = re.compile(r"[^\W\d_]", re.U)

_HI_MARKERS = set(
    "है हैं नहीं मुझे मुझको आप हम और चाहिए चाहिये करना करें कृपया में का की के को से पर लिए होगा होगी होंगे कर दूँगा दूंगा दूँगी तो यह ये वह जिसमें उसमें इसमें बहुत थोड़ा कुछ सभी सब अभी जल्दी "
    "तक बाद पहले फिर क्योंकि इसलिए काम पैसे रुपये बनाना बनाओ चाहता चाहती चाहते सकता सकते सकती दिखे हमारा हमारी हमारे मेरा मेरी मेरे".split()
)
_MR_MARKERS = set(
    "आहे आहेत नाही नको मला आम्हाला तुम्ही आम्ही आणि हवे हवी हवा हवेत पाहिजे पाहिजेत करा करायचे करायची काय कसे पण म्हणून तर ज्यात त्यात होईल असेल असावे असावी "
    "देईन पाठवेन च्या मध्ये साठी वर नंतर आधी बनवा बनवायची बनवायचा माझे माझी माझा आमचे आमची आमचा येथे खूप थोडे काही सर्व सगळे लवकर पैसे रुपये".split()
)
_HG_MARKERS = set(
    "hai hain chahiye chahie chaahiye mujhe mujhko mera meri mere hamara hamari hamare humein hamein aapka aapki aapke aapko karna karni karunga karungi karenge kiya nahi nahin "
    "aur bhi wala wali wale jaisa jaisi jaise bahut thoda thodi kuch abhi jaldi baad pehle phir kyunki isliye kaam paise paisa rupaye rupaiye banana banao banwana dena denge dunga dungi "
    "bhejna chahta chahti chahte sakta sakte sakti dikhe dikhna hoga hogi honge hona honi hone mein liye isme usme jisme ismein usmein jismein tumhe humko lena sabhi saare sare saari "
    "zyada jyada hafte mahine mahina ghante agle agla iske uske kyun kaise kaisa kitna kitne kitni yeh woh tak tab tabhi jab main mai sasta sasti badhiya mast bas sirf bhejunga bhejenge "
    "dekhenge dekhega karega karegi approve karoge kijiye kijiyega chahiyega aaj kal parso ho hu hun hoon".split()
)
_HG_STRONG = _HG_MARKERS - {"main", "mai", "ho", "hu", "kal", "aaj", "tak", "tab", "jab", "hun", "approve", "sirf", "bas", "mast", "dena", "lena", "kaam"}

LANG_NAMES = {"en": "English", "hi": "Hindi", "mr": "Marathi", "hinglish": "Hinglish"}


def _words(text):
    return re.findall(r"[\u0900-\u097F]+", text)


def detect(text):
    """Guess the language of a request: ``en``, ``hi``, ``mr`` or ``hinglish`` (Hindi in English letters).

    Devanagari text is Hindi unless it contains more Marathi than Hindi function words.
    A text with no Devanagari is Hinglish only if it contains several Hindi function words written
    in English letters; otherwise it is English, so English requests are never affected.
    """
    letters = _LETTER.findall(text)
    if not letters:
        return "en"
    dev_count = len(_DEVANAGARI.findall(text))
    share = dev_count / len(letters)
    words = _words(text)
    if dev_count >= 3 and ((len(words) >= 3 and share >= 0.08) or share >= 0.5):
        mr = sum(1 for w in words if w in _MR_MARKERS or w.endswith(("साठी", "मध्ये", "ाची", "ाचा", "ाचे")))
        hi = sum(1 for w in words if w in _HI_MARKERS)
        return "mr" if mr > hi else "hi"
    tokens = [w.lower() for w in _LATIN_WORD.findall(text)]
    if len(tokens) < 4:
        return "en"
    strong = sum(1 for w in tokens if w in _HG_STRONG)
    weak = sum(1 for w in tokens if w in _HG_MARKERS)
    if strong >= 2 and weak / len(tokens) >= 0.12:
        return "hinglish"
    if strong >= 4:
        return "hinglish"
    return "en"


REPLY_MARKER = "--- Client reply ---"


def detect_thread(text):
    """Language of a request that may also hold the client's replies. Each block (the request and every
    reply after the divider) is checked on its own, so a Hindi reply to an English request, or the other way
    round, is still understood. The first block that is not English decides; English-only text stays English."""
    for block in text.split(REPLY_MARKER):
        code = detect(block)
        if code != "en":
            return code
    return "en"


def active(code):
    """Should the extra patterns run for a request in this language?"""
    return code in ("hi", "mr", "hinglish")
