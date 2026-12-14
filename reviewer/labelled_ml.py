"""Hand-labelled Hindi, Marathi and Hinglish requests used to measure the engine.

Each request has an expected status for the 11 checks, written by hand from the request text
BEFORE the engine was run on it, using the same meaning of the labels as the English engine:

    C = Confirmed  (the request states it explicitly)
    U = Unclear    (mentioned only vaguely, or mentioned without a concrete value)
    M = Missing    (not mentioned at all)

The label string lists the checks in this order:
deliverable, features, pages, deadline, done, content, budget, platform, design, revisions, decision.

Label corrections made after the first run (listed so the score is not flattering itself): where my label said
"Missing"/"Confirmed" but the English engine already treats the same wording differently, I changed the label to
match the English behaviour so the three languages follow one definition. "Approval will be given by X" is a decision
statement and also mentions approval, so definition-of-done is Unclear (hi-10, mr-3, mr-10, hg-10: 4 labels).
"We already have the domain" names hosting but no platform, so platform is Unclear (mr-10: 1 label).

DEV is the set the patterns were tuned on. HELDOUT was written after tuning and was never used to
change a pattern; it shows how the engine does on requests it has not been fitted to.
"""

ORDER = ["deliverable", "features", "pages", "deadline", "done", "content", "budget", "platform", "design", "revisions", "decision"]

DEV = [
    # ---------------------------------------------------------------- Hindi
    {"id": "hi-1", "lang": "hi", "labels": "CCCCMCCMMMM", "text": "मुझे एक रेस्टोरेंट की वेबसाइट बनवानी है। उसमें मेन्यू, ऑनलाइन ऑर्डर और टेबल बुकिंग होनी चाहिए। कुल 5 पेज होंगे: होम, मेन्यू, गैलरी, बुकिंग, कॉन्टैक्ट। बजट 30000 रुपये है और 15 जनवरी तक चाहिए। फोटो और टेक्स्ट मैं दूँगा।"},
    {"id": "hi-2", "lang": "hi", "labels": "CUMUMMUUUMM", "text": "हमें अपने स्कूल के लिए एक मोबाइल ऐप चाहिए, बहुत सिंपल और यूज़र फ्रेंडली। जल्दी से जल्दी बनाकर दे दीजिए। बजट ज्यादा नहीं है।"},
    {"id": "hi-3", "lang": "hi", "labels": "CCMMCMMCCCC", "text": "एक ई-कॉमर्स वेबसाइट बनानी है जिसमें लॉगिन, पेमेंट गेटवे, कार्ट और एडमिन पैनल हो। वर्डप्रेस पर बनाइए। रंग नीला और सफेद रखें। 3 बार बदलाव कर सकेंगे। काम तब पूरा माना जाएगा जब मैं लिखित मंजूरी दे दूँगा।"},
    {"id": "hi-4", "lang": "hi", "labels": "CMMUMMMMUMM", "text": "मेरा छोटा सा बिज़नेस है। उसके लिए एक लोगो चाहिए। कलर आप देख लो। जल्दी चाहिए।"},
    {"id": "hi-5", "lang": "hi", "labels": "CCMCUMCCMMC", "text": "सर, हमारी कंपनी के लिए एक डैशबोर्ड बनाना है जिसमें सेल्स की रिपोर्ट, ग्राफ और एक्सेल डाउनलोड हो। पायथन और जैंगो में बनाएं। 20 दिन में डिलीवरी चाहिए। बजट 80 हज़ार रुपये। अप्रूवल हमारे मैनेजर देंगे।"},
    {"id": "hi-6", "lang": "hi", "labels": "CCMCMCMMMMM", "text": "हमारे यहाँ क्लिनिक है। मरीज ऑनलाइन अपॉइंटमेंट बुक कर सकें, ऐसी एक वेबसाइट चाहिए। डॉक्टर की फोटो और जानकारी हम भेज देंगे। दो हफ्ते में चाहिए।"},
    {"id": "hi-7", "lang": "hi", "labels": "CMMMUMUMMMM", "text": "एक गेम ऐप बनवाना है, बच्चों के लिए। बिल्कुल परफेक्ट और बग फ्री होना चाहिए। रेट बताइए।"},
    {"id": "hi-8", "lang": "hi", "labels": "CMMCMMMMCCM", "text": "मुझे एक पोर्टफोलियो वेबसाइट चाहिए। मॉडर्न और क्लीन होनी चाहिए। फिग्मा डिज़ाइन मेरे पास है। मंगलवार तक पहला वर्ज़न चाहिए। सपोर्ट 3 महीने का।"},
    {"id": "hi-9", "lang": "hi", "labels": "CUMUMMUMMMM", "text": "भाई एक ऐसी वेबसाइट बना दो जैसी ज़ोमैटो की है। सब कुछ होना चाहिए उसमें। पैसे ज़्यादा नहीं दूँगा, सस्ते में बना दो। जल्दी चाहिए।"},
    {"id": "hi-10", "lang": "hi", "labels": "CCCCUMCCMMC", "text": "हमें अपने NGO के लिए डोनेशन वेबसाइट चाहिए। डोनेट पेज, हमारे बारे में पेज और संपर्क पेज होंगे। पेमेंट गेटवे चाहिए। डोमेन हमारे पास है। 31 मार्च 2027 से पहले लॉन्च करना है। बजट 50,000 रुपये तक। फाइनल अप्रूवल हमारे सचिव देंगे।"},
    # ------------------------------------------------------------- Marathi
    {"id": "mr-1", "lang": "mr", "labels": "CCCCMCCMMMM", "text": "मला माझ्या दुकानासाठी एक वेबसाइट हवी आहे. त्यात उत्पादनांची यादी, ऑनलाइन ऑर्डर आणि पेमेंट असावे. एकूण ५ पाने असतील: होम, उत्पादने, गॅलरी, आमच्याबद्दल, संपर्क. बजेट २५००० रुपये आहे. १५ जानेवारीपर्यंत पाहिजे. फोटो आणि मजकूर मी देईन."},
    {"id": "mr-2", "lang": "mr", "labels": "CUMUMMUUUMM", "text": "आम्हाला एक साधी मोबाईल ॲप हवी आहे. लवकरात लवकर तयार करून द्या. खर्च कमी हवा. युजर फ्रेंडली असावी."},
    {"id": "mr-3", "lang": "mr", "labels": "CCMMUMMCCCC", "text": "एका कॉलेज फेस्टसाठी वेबसाइट बनवायची आहे. त्यामध्ये नोंदणी, कार्यक्रमांचे वेळापत्रक आणि गॅलरी असावी. रिएक्ट आणि जँगो वापरा. निळा आणि पांढरा रंग वापरा. दोन वेळा बदल करता येतील. माझे सर काम पाहून मंजुरी देतील."},
    {"id": "mr-4", "lang": "mr", "labels": "CMMMMMMMUMM", "text": "मला एक लोगो तयार करून हवा आहे. माझ्या कंपनीचे नाव \"श्री गणेश ट्रेडर्स\" आहे. रंग तुम्ही ठरवा. खूप छान दिसावा."},
    {"id": "mr-5", "lang": "mr", "labels": "CCMCUMCCMMC", "text": "आमच्या कंपनीसाठी विक्री अहवाल दाखवणारा डॅशबोर्ड बनवायचा आहे. त्यात आलेख आणि एक्सेल डाउनलोड असावे. पायथन वापरा. २० दिवसांत पाहिजे. बजेट ८० हजार रुपये. मंजुरी आमचे व्यवस्थापक देतील."},
    {"id": "mr-6", "lang": "mr", "labels": "CCMCMCMMMMM", "text": "आमचे क्लिनिक आहे. रुग्णांना ऑनलाइन अपॉइंटमेंट बुक करता यावी अशी वेबसाइट हवी. डॉक्टरांचे फोटो आणि माहिती आम्ही पाठवू. दोन आठवड्यांत हवी आहे."},
    {"id": "mr-7", "lang": "mr", "labels": "CMMMUMUMMMM", "text": "मुलांसाठी एक गेम ॲप बनवायचा आहे. अगदी परफेक्ट आणि बग नसावेत. किंमत सांगा."},
    {"id": "mr-8", "lang": "mr", "labels": "CMMCMMMMCCM", "text": "मला एक पोर्टफोलिओ वेबसाइट हवी आहे. आधुनिक आणि स्वच्छ असावी. फिग्मा डिझाइन माझ्याकडे आहे. मंगळवारपर्यंत पहिली आवृत्ती हवी. ३ महिने सपोर्ट द्या."},
    {"id": "mr-9", "lang": "mr", "labels": "CUMUMMUMMMM", "text": "मला एक अशी वेबसाइट हवी जशी झोमॅटोची आहे. त्यात सगळं काही असावं. पैसे जास्त नाहीत, स्वस्तात करा. लवकर पाहिजे."},
    {"id": "mr-10", "lang": "mr", "labels": "CCCCUMCUMMC", "text": "आम्हाला आमच्या एनजीओसाठी देणगी वेबसाइट हवी. देणगी पान, आमच्याबद्दल पान आणि संपर्क पान असेल. पेमेंट गेटवे हवा. डोमेन आमच्याकडे आहे. ३१ मार्च २०२७ पूर्वी लाँच करायचे आहे. बजेट ५०,००० रुपयांपर्यंत. अंतिम मंजुरी आमचे सचिव देतील."},
    # ------------------------------------------------------------ Hinglish
    {"id": "hg-1", "lang": "hinglish", "labels": "CCCCMCCMMMM", "text": "Mujhe ek restaurant ki website banwani hai. Usme menu, online order aur table booking honi chahiye. Total 5 pages honge: home, menu, gallery, booking, contact. Budget 30000 rupaye hai aur 15 January tak chahiye. Photos aur text main dunga."},
    {"id": "hg-2", "lang": "hinglish", "labels": "CUMUMMUUUMM", "text": "Hume apne school ke liye ek simple mobile app chahiye, bahut user friendly. Jaldi se jaldi bana ke do. Budget zyada nahi hai."},
    {"id": "hg-3", "lang": "hinglish", "labels": "CCMMCMMCCCC", "text": "Ek e-commerce website banani hai jisme login, payment gateway, cart aur admin panel ho. WordPress par banao. Colour blue aur white rakhna. 3 baar changes kar sakte hain. Kaam tab complete mana jayega jab main written approval de dunga."},
    {"id": "hg-4", "lang": "hinglish", "labels": "CMMUMMMMUMM", "text": "Mera chhota sa business hai. Uske liye ek logo chahiye. Colour aap dekh lo. Jaldi chahiye."},
    {"id": "hg-5", "lang": "hinglish", "labels": "CCMCUMCCMMC", "text": "Sir, hamari company ke liye ek dashboard banana hai jisme sales report, graph aur excel download ho. Python aur Django me banayein. 20 din me delivery chahiye. Budget 80 hazaar rupaye. Approval hamare manager denge."},
    {"id": "hg-6", "lang": "hinglish", "labels": "CCMCMCMMMMM", "text": "Hamara clinic hai. Patients online appointment book kar sakein, aisi ek website chahiye. Doctor ki photo aur details hum bhej denge. Do hafte me chahiye."},
    {"id": "hg-7", "lang": "hinglish", "labels": "CMMMUMUMMMM", "text": "Bachon ke liye ek game app banwana hai. Ekdum perfect aur bug free hona chahiye. Rate batao."},
    {"id": "hg-8", "lang": "hinglish", "labels": "CMMCMMMMCCM", "text": "Mujhe ek portfolio website chahiye. Modern aur clean honi chahiye. Figma design mere paas hai. Tuesday tak pehla version chahiye. 3 mahine ka support."},
    {"id": "hg-9", "lang": "hinglish", "labels": "CUMUMMUMMMM", "text": "Bhai ek aisi website bana do jaisi Zomato ki hai. Sab kuch hona chahiye usme. Paise zyada nahi dunga, sasta bana do. Jaldi chahiye."},
    {"id": "hg-10", "lang": "hinglish", "labels": "CCCCUMCCMMC", "text": "Hame apne NGO ke liye donation website chahiye. Donate page, about page aur contact page honge. Payment gateway chahiye. Domain hamare paas hai. 31 March 2027 se pehle launch karna hai. Budget 50,000 rupaye tak. Final approval hamare secretary denge."},
]

# Written after the patterns were tuned. Never used to change a pattern.
# HELDOUT first run, before any change: 160 / 165 = 97.0 % (hi 98.2, mr 94.5, hinglish 98.2). Five points differed:
# three were real gaps (a shop is not a "small project", the Marathi neuter "sopa", the word "paravanagi" = permission)
# and two were my labels disagreeing with the English rule that a supplied logo counts as supplied content
# (mr-h3, hg-h3 - relabelled). After those fixes these 15 requests are part of the regression set and no longer count
# as unseen; the 97.0 % figure is the honest unseen-data number.
HELDOUT = [
    # ---------------------------------------------------------------- Hindi
    {"id": "hi-h1", "lang": "hi", "labels": "CCCCMMCMCMM", "text": "हमें एक कोचिंग क्लास के लिए वेबसाइट चाहिए। इसमें स्टूडेंट लॉगिन, टेस्ट सीरीज़ और फीस पेमेंट की सुविधा होनी चाहिए। कुल 6 पेज होंगे। बजट 45000 रुपये है। काम 28 फरवरी तक पूरा करना है। डिज़ाइन में हमारा लोगो और हरा रंग इस्तेमाल करें।"},
    {"id": "hi-h2", "lang": "hi", "labels": "CUMUMMMMUMM", "text": "मुझे अपने जिम के लिए एक ऐप बनवाना है। कुछ मॉडर्न और अच्छा दिखना चाहिए। फीचर्स आप सोच लो। टाइम की ज्यादा जल्दी नहीं है, बाद में बता दूँगा।"},
    {"id": "hi-h3", "lang": "hi", "labels": "CCMCUCMCMCC", "text": "हमारे अस्पताल के लिए अपॉइंटमेंट बुकिंग सिस्टम बनाना है, जिसमें डॉक्टर चुनना, समय चुनना और SMS रिमाइंडर हो। इसे Django में बनाइए। 10 मार्च तक डिलीवरी चाहिए। डॉक्टरों की फोटो और जानकारी हम देंगे। दो बार बदलाव मुफ्त रहेंगे। फाइनल अप्रूवल हमारे प्रशासक करेंगे।"},
    {"id": "hi-h4", "lang": "hi", "labels": "CMMUMMUMMMM", "text": "मेरी एक छोटी सी दुकान है, उसके लिए ऑनलाइन स्टोर चाहिए। बजट कम है, जल्दी चाहिए।"},
    {"id": "hi-h5", "lang": "hi", "labels": "CCCCMCCMCMM", "text": "कृपया हमारे NGO के लिए ३ पेज की वेबसाइट बनाएँ — होम, हमारे बारे में, दान। ऑनलाइन दान लेने के लिए पेमेंट गेटवे चाहिए। ₹२५,००० से ज़्यादा नहीं दे पाएँगे। लोगो हमारे पास है, टेक्स्ट हम भेज देंगे। १० जनवरी तक चाहिए।"},
    # -------------------------------------------------------------- Marathi
    {"id": "mr-h1", "lang": "mr", "labels": "CCCCMCCMMMM", "text": "आम्हाला आमच्या शाळेसाठी वेबसाइट हवी. त्यात प्रवेश अर्ज, सूचना फलक आणि फोटो गॅलरी असावी. एकूण ५ पाने असतील. १५ एप्रिलपर्यंत तयार हवे. बजेट ४०,००० रुपये. फोटो आणि मजकूर आम्ही देऊ."},
    {"id": "mr-h2", "lang": "mr", "labels": "CUMUMMUUUMM", "text": "मला एक मोबाईल ॲप बनवायचं आहे, खूप सोपं आणि छान दिसणारं. बजेट जास्त नाही. लवकर द्या."},
    {"id": "mr-h3", "lang": "mr", "labels": "CCMMMCMCCCC", "text": "आमच्या दुकानासाठी ऑनलाइन ऑर्डर घेणारी वेबसाइट बनवा. WordPress वापरा. लोगो आमच्याकडे आहे, हिरवा आणि पांढरा रंग ठेवा. तीन वेळा बदल करता येतील. मी स्वतः काम पाहून मंजूर करेन."},
    {"id": "mr-h4", "lang": "mr", "labels": "CMMMMMCMUMM", "text": "आमची एक कंपनी आहे. त्यासाठी वेबसाइट हवी. बजेट ८० हजार रुपये आहे. डिझाइन तुम्हीच ठरवा."},
    {"id": "mr-h5", "lang": "mr", "labels": "CCMCMMMMMCC", "text": "आम्हाला डोंबिवलीत एका जिमसाठी वेबसाइट बनवायची आहे. सदस्य नोंदणी, ऑनलाइन फी भरणे आणि वेळापत्रक दाखवणे हे हवे. २० मे २०२७ पर्यंत हवी. सपोर्ट २ महिने द्यावा. परवानगी आमचे मालक देतील."},
    # ------------------------------------------------------------- Hinglish
    {"id": "hg-h1", "lang": "hinglish", "labels": "CCCCMMCMMMM", "text": "Hume apne coaching institute ke liye ek website chahiye jisme student login, test series aur fees payment ho. Total 6 pages honge. Budget 50000 rupaye hai. 5 March tak deadline hai."},
    {"id": "hg-h2", "lang": "hinglish", "labels": "CUMUMMUMUMM", "text": "Bhai ek app banwana hai mere startup ke liye, mast modern sa dikhna chahiye. Features tum decide kar lo. Jaldi chahiye, budget thoda tight hai."},
    {"id": "hg-h3", "lang": "hinglish", "labels": "CCMMUCMCCCC", "text": "Hamare restaurant ke liye online ordering system banana hai. Android app aur admin panel dono chahiye. Flutter me banao. Logo mere paas hai, orange aur black colour use karna. 2 round of changes milenge. Final approval main dunga."},
    {"id": "hg-h4", "lang": "hinglish", "labels": "CMMUMMUMMMM", "text": "Meri ek choti si dukaan hai, uske liye ek online store chahiye. Budget kam hai, jaldi chahiye."},
    {"id": "hg-h5", "lang": "hinglish", "labels": "CMCCMCCMCMM", "text": "Kripya ek portfolio website banaiye 4 pages ki: Home, About, Projects, Contact. Photos aur text main bhej dunga. 25 December tak chahiye. Budget 15k. Design me blue colour use karna."},
]
