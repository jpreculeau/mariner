"""What a browser that opens the port of the applications is shown.

OctoPod opens it as soon as it has asked to be let in: whoever holds the phone
is led to Meepearl's page, where the question is.
"""

from html import escape
from typing import Dict, Optional

from werkzeug.datastructures import LanguageAccept
from werkzeug.http import parse_accept_header

# No script, nothing fetched, and nowhere to be framed.
HEADERS: Dict[str, str] = {
    "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; "
    "frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
    "Referrer-Policy": "no-referrer",
    "Vary": "Accept-Language",
}
_SAID = {
    "en": (
        "An application asks to follow your prints?",
        "Answer it at the top of Meepearl's page.",
        "Open Meepearl's page",
        "Meepearl answers applications made for OctoPrint here. It is not OctoPrint.",
    ),
    "fr": (
        "Une application demande à suivre vos impressions\u00a0?",
        "Répondez-lui en haut de la page de Meepearl.",
        "Ouvrir la page de Meepearl",
        "Meepearl répond ici aux applications faites pour OctoPrint. Ce n'est pas "
        "OctoPrint.",
    ),
}


def page(languages: str, address: Optional[str]) -> str:
    """*address* is the one of Meepearl's page, where it can be told."""
    wanted = parse_accept_header(languages, LanguageAccept)
    lang = wanted.best_match(list(_SAID), default="en") or "en"
    question, where, link, what = _SAID[lang]
    leads = f'<p><a href="{escape(address)}">{link}</a></p>' if address else ""
    return (
        f'<!DOCTYPE html>\n<html lang="{lang}">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width">\n'
        "<title>Meepearl</title>\n<style>:root{color-scheme:light dark}"
        "body{font:1.125rem/1.5 system-ui,sans-serif;max-width:32rem;"
        "margin:2rem auto;padding:0 1rem}</style>\n</head>\n<body>\n"
        f"<h1>{question}</h1>\n<p>{where}</p>\n{leads}\n<p><small>{what}</small></p>\n"
        "</body>\n</html>\n"
    )
