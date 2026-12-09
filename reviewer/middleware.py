from django.utils.cache import patch_vary_headers

from .i18n import LANG_COOKIE, lang_from_accept, normalize_lang, CODES


class LanguageMiddleware:
    """Set ``request.lang`` from the language cookie, else from Accept-Language, else English."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        cookie = request.COOKIES.get(LANG_COOKIE)
        if cookie in CODES:
            request.lang = cookie
        else:
            request.lang = lang_from_accept(request.META.get("HTTP_ACCEPT_LANGUAGE", ""))
        response = self.get_response(request)
        patch_vary_headers(response, ("Cookie", "Accept-Language"))
        return response
