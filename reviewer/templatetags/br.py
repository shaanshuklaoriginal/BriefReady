from django import template

from ..i18n import DEFAULT_LANG, tr

register = template.Library()


@register.simple_tag(takes_context=True)
def t(context, text, **values):
    """Translate an English string into the visitor's language: {% t "Save" %} or {% t "Hi {name}" name=user %}."""
    # joining its characters turns a template string literal (which Django marks safe) into plain text, so every
    # language is escaped the same way.
    return tr("".join(text), context.get("lang", DEFAULT_LANG), **values)
