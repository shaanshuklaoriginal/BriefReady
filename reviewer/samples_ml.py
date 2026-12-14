"""One-click example requests written in Hindi, Marathi and Hinglish.

Shown on the home page after the English examples. They are kept apart from ``SAMPLES`` because the
English golden snapshot and several English-only tests iterate over ``SAMPLES``. ``expect`` is checked
by ``test_multilingual.SampleMLTests``; ``flags`` lists the risk flags that must be found.
"""

SAMPLES_ML = [
    {
        "title": "Hindi example",
        "text": ("नमस्ते, हमें अपनी कोचिंग क्लास के लिए एक मॉडर्न वेबसाइट चाहिए जिसमें स्टूडेंट रजिस्ट्रेशन फॉर्म "
                 "और फीस पेमेंट हो। हमें यह आज ही चाहिए, बस एक छोटा सा काम है। बजट के बारे में बाद में बात करेंगे। "
                 "बदलाव हम जितने चाहें उतने करवाएँगे।"),
        "lang": "hi",
        "expect": {"deliverable": "confirmed", "features": "confirmed", "pages": "missing", "deadline": "unclear",
                   "budget": "unclear", "design": "unclear", "revisions": "unclear", "decision": "missing"},
        "flags": ["unlimited", "rush", "understated"],
    },
    {
        "title": "Marathi example",
        "text": ("नमस्कार, आम्हाला आमच्या दुकानासाठी एक साधी वेबसाइट हवी आहे ज्यात उत्पादनांची यादी आणि ऑनलाइन ऑर्डर असेल. "
                 "आम्हाला ती १५ मार्च २०२७ पर्यंत हवी आहे. बजेट ५०,००० रुपये आहे. अंतिम मंजुरी मी स्वतः देईन."),
        "lang": "mr",
        "expect": {"deliverable": "confirmed", "features": "confirmed", "pages": "missing", "deadline": "confirmed",
                   "budget": "confirmed", "decision": "confirmed", "content": "missing"},
        "flags": [],
    },
    {
        "title": "Hinglish example",
        "text": ("Hi, mujhe apne gym ke liye ek modern website chahiye jisme member login aur online payment ho. "
                 "Ye kal tak chahiye, bas ek chhota sa kaam hai. Budget abhi decide nahi hai. Unlimited changes "
                 "chahiye honge, aur final approval mere partner dene wale hain."),
        "lang": "hinglish",
        "expect": {"deliverable": "confirmed", "features": "confirmed", "pages": "missing", "deadline": "unclear",
                   "budget": "unclear", "design": "unclear", "revisions": "confirmed", "decision": "confirmed"},
        "flags": ["unlimited", "rush", "understated"],
    },
]
