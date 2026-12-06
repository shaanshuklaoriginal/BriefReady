"""Sample client requests.

Used for the one-click examples on the home page and as a regression set
in tests. ``expect`` maps a group key to the status the engine should give.
"""

SAMPLES = [
    {
        "title": "Vague website request",
        "text": "Build a modern website quickly",
        "expect": {"deliverable": "confirmed", "design": "unclear", "deadline": "unclear",
                   "pages": "missing", "budget": "missing", "features": "missing"},
    },
    {
        "title": "Mixed: some details, some gaps",
        "text": (
            "Hi, I run a small bakery and need a simple website. It should have a menu, "
            "an online ordering form and a contact page. I want it to look clean and "
            "professional. Please deliver by 20 December 2026. Budget is flexible."
        ),
        "expect": {"deliverable": "confirmed", "pages": "confirmed", "deadline": "confirmed",
                   "design": "unclear", "budget": "unclear", "content": "missing"},
    },
    {
        "title": "Detailed request",
        "text": (
            "We need an e-commerce store with login, payment gateway and an admin panel. "
            "5 pages: home, products, cart, checkout, contact. Budget is Rs 60,000. "
            "Deadline is 15 January 2027. We will provide the logo and product images. "
            "Use blue and white colours. 2 rounds of revisions are included. "
            "The site will be done when I approve the final version. Built with Django and hosted on Vercel."
        ),
        "expect": {"deliverable": "confirmed", "features": "confirmed", "pages": "confirmed",
                   "deadline": "confirmed", "budget": "confirmed", "content": "confirmed",
                   "design": "confirmed", "revisions": "confirmed", "platform": "confirmed"},
    },
    {
        "title": "Mobile app, no details",
        "text": "I want a mobile app for my gym, ASAP. Make it user-friendly with all the usual features.",
        "expect": {"deliverable": "confirmed", "platform": "unclear", "deadline": "unclear",
                   "features": "unclear", "design": "unclear", "budget": "missing"},
    },
    {
        "title": "Logo job",
        "text": "Need a logo for my coffee brand. Colours: green and brown. I need it within 5 days. Budget around $150.",
        "expect": {"deliverable": "confirmed", "design": "confirmed", "deadline": "confirmed",
                   "budget": "confirmed", "pages": "missing"},
    },
    {
        "title": "Portfolio, content unclear",
        "text": (
            "I need a portfolio website with about a few pages. There will be photos and videos "
            "of my work. I want it to look beautiful. Needs to work on all devices."
        ),
        "expect": {"deliverable": "confirmed", "pages": "unclear", "content": "unclear",
                   "design": "unclear", "platform": "unclear", "deadline": "missing"},
    },
    {
        "title": "Dashboard with acceptance",
        "text": (
            "Create a sales dashboard in Python. Users should be able to filter by month and "
            "export a report. It is complete when the totals match our accounting sheet. "
            "Our manager will approve the result. Due by Friday."
        ),
        "expect": {"deliverable": "confirmed", "features": "confirmed", "platform": "confirmed",
                   "done": "confirmed", "decision": "confirmed", "deadline": "confirmed",
                   "budget": "missing"},
    },
    {
        "title": "Booking site, loose ends",
        "text": (
            "We want a website like Airbnb for local tour guides. Some pages, booking and "
            "reviews, etc. It must be fast and bug-free. Next week would be great."
        ),
        "expect": {"deliverable": "confirmed", "features": "confirmed", "pages": "unclear",
                   "done": "unclear", "deadline": "unclear", "budget": "missing"},
    },
    {
        "title": "Chatbot",
        "text": (
            "Make a WhatsApp chatbot for my clinic that books appointments. I have the "
            "list of doctors and timings. Finish within 2 weeks."
        ),
        "expect": {"deliverable": "confirmed", "features": "confirmed", "content": "confirmed",
                   "deadline": "confirmed", "budget": "missing", "design": "missing"},
    },
    {
        "title": "Very short",
        "text": "Need an app. Cheap and simple.",
        "expect": {"deliverable": "confirmed", "budget": "unclear", "features": "unclear",
                   "deadline": "missing", "pages": "missing"},
    },
]
