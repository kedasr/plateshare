import re
from pathlib import Path

TEMPLATES = Path(__file__).resolve().parent.parent / "app" / "templates"
FORM = re.compile(r"<form\b[^>]*>.*?</form>", re.DOTALL | re.IGNORECASE)


def test_every_post_form_includes_a_csrf_token():
    checked = 0
    missing = []
    for path in sorted(TEMPLATES.glob("*.html")):
        for form in FORM.findall(path.read_text()):
            opening_tag = form.split(">", 1)[0].lower()
            if 'method="post"' in opening_tag:
                checked += 1
                if "csrf_token()" not in form:
                    missing.append(path.name)

    assert checked >= 10, "expected to find the app's POST forms"
    assert missing == [], "forms without a CSRF token: " + ", ".join(missing)
