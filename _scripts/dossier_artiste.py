#!/usr/bin/env python3
"""Génère le dossier d'artiste PDF (fr et en) à partir du site construit dans _site.

Usage (après `jekyll build`) : python3 _scripts/dossier_artiste.py
Produit documents/dossier-artiste-stephanie-pommeret.pdf et ...-en.pdf,
puis les copie dans _site/documents pour la vérification locale.
Les textes et images viennent des pages du site : rien n'est écrit à la main ici,
sauf les intitulés de rubriques.
"""
import html
import pathlib
import re
import shutil
import subprocess
import tempfile

import yaml
from PIL import Image, ImageOps

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT / "_site"
OUT = ROOT / "documents"
URL = "https://stephaniepommeret.com"

LABELS = {
    "fr": {
        "doc": "Dossier d'artiste",
        "job": "Artiste plasticienne, photographe, réalisatrice et poétesse — Saint-Brieuc, Bretagne",
        "sections": {"Expositions": "Exposition", "Résidences": "Résidence",
                     "Séries photographiques": "Série photographique", "Court-métrage": "Court-métrage"},
        "more": "Voir la page en ligne",
        "cv": "Bio / CV",
        "contact": "Contact",
        "file": "dossier-artiste-stephanie-pommeret.pdf",
        "cv_page": "cv/index.html",
        "home": "index.html",
    },
    "en": {
        "doc": "Artist portfolio",
        "job": "Visual artist, photographer, filmmaker and poet — Saint-Brieuc, Brittany",
        "sections": {"Expositions": "Exhibition", "Résidences": "Residency",
                     "Séries photographiques": "Photography series", "Court-métrage": "Short film"},
        "more": "See the page online",
        "cv": "Bio / CV",
        "contact": "Contact",
        "file": "dossier-artiste-stephanie-pommeret-en.pdf",
        "cv_page": "cv-en/index.html",
        "home": "en/index.html",
    },
}

MAX_WORDS = 170


def text_of(fragment, keep_br=False):
    t = re.sub(r"<br\s*/?>", "\x00" if keep_br else " ", fragment)
    t = re.sub(r"<[^>]+>", "", t)
    t = re.sub(r"\s+", " ", html.unescape(t)).strip()
    return re.sub(r"\s*\x00\s*", "\n", t)


def excerpt(page_html):
    """Premiers paragraphes du contenu du projet, limités à MAX_WORDS mots."""
    m = re.search(r'<div class="project-content">(.*)</article>', page_html, re.S)
    body = m.group(1) if m else ""
    body = re.sub(r'<div class="(credits|attribution)[^"]*">.*?</div>', "", body, flags=re.S)
    out, words = [], 0
    for p in re.findall(r"<p[^>]*>(.*?)</p>", body, re.S):
        t = text_of(p, keep_br=True)
        if len(t.split()) < 6:
            continue
        n = len(t.split())
        if words and words + n > MAX_WORDS:
            break
        if not words and n > MAX_WORDS:
            t = " ".join(t.split()[:MAX_WORDS]).rstrip(",;:") + " […]"
            n = MAX_WORDS
        out.append(t)
        words += n
    return out


def main_image(page_html):
    page_html = page_html.split("<footer")[0]  # pas les logos du pied de page
    m = re.search(r'<figure class="project-image-full">.*?<img[^>]*?src="([^"]+)"[^>]*?alt="([^"]*)"', page_html, re.S)
    if not m:
        m = re.search(r'<img[^>]*?src="(/images/[^"]+)"[^>]*?alt="([^"]*)"', page_html, re.S)
    return (m.group(1), html.unescape(m.group(2))) if m else (None, "")


def page_file(url, lang):
    url = url.strip("/")
    if lang == "en":
        url += "-en"
    return SITE / (url + ".html")


def build(lang):
    L = LABELS[lang]
    cfg = yaml.safe_load((ROOT / "_config.yml").read_text())
    projects = []
    for item in cfg["navigation"]:
        if "dropdown" not in item:
            continue
        kind = L["sections"].get(item["title"])
        for sub in item["dropdown"]:
            f = page_file(sub["url"], lang)
            h = f.read_text()
            img, alt = main_image(h)
            title = sub["title_en"] if lang == "en" else sub["title"]
            href = URL + sub["url"] + ("-en" if lang == "en" else "")
            projects.append(dict(kind=kind, title=title, img=img, alt=alt, paras=excerpt(h), href=href))

    home = (SITE / L["home"]).read_text()
    quote = re.search(r'<div class="text-block">\s*<p>(.*?)</p>', home, re.S)
    author = re.search(r'<div class="author">\s*<p>(.*?)</p>', home, re.S)
    hero = re.search(r'<section class="hero">.*?<img[^>]*?src="([^"]+)"', home, re.S).group(1)

    cvh = (SITE / L["cv_page"]).read_text()
    cv = re.search(r'<section class="cv-content">(.*?)</section>', cvh, re.S).group(1)
    cv = re.sub(r"<a [^>]*>(.*?)</a>", r"\1", cv, flags=re.S)
    bio = re.search(r'<div class="bio-text">(.*?)</div>', cvh, re.S).group(1)
    bio = re.sub(r"<p>(?:(?!</p>).)*dossier-artiste.*?</p>", "", bio, flags=re.S)

    parts = [f"""
<section class="cover">
  <img class="cover-img" src="{hero}" alt="">
  <h1>Stéphanie Pommeret</h1>
  <p class="job">{L['job']}</p>
  <p class="doc">{L['doc']}</p>
  <p class="site">stephaniepommeret.com</p>
</section>
<section class="page intro">
  <blockquote>{text_of(quote.group(1)) if quote else ''}</blockquote>
  <p class="author">{author.group(1) if author else ''}</p>
</section>"""]
    for p in projects:
        paras = "".join("<p>" + html.escape(t).replace("\n", "<br>") + "</p>" for t in p["paras"])
        img = f'<img src="{p["img"]}" alt="{html.escape(p["alt"])}">' if p["img"] else ""
        parts.append(f"""
<section class="page project{' long' if sum(len(t) + 60 * t.count(chr(10)) for t in p['paras']) > 1300 else ''}">
  <p class="kind">{p['kind']}</p>
  <h2>{html.escape(p['title'])}</h2>
  {f'<div class="pimg">{img}</div>' if img else ''}
  <div class="ptext">{paras}</div>
  <p class="more">{L['more']} : <a href="{p['href']}">{p['href'].replace('https://', '')}</a></p>
</section>""")
    parts.append(f"""
<section class="page cv">
  <h2 class="cvtitle">{L['cv']}</h2>
  {cv}
</section>
<section class="page contact">
  <h2>{L['contact']}</h2>
  <p>Stéphanie Pommeret</p>
  <p>stephaniepommeret@hotmail.fr</p>
  <p><a href="{URL}">stephaniepommeret.com</a></p>
  <p>Instagram : @stephaniepommeret</p>
</section>""")

    css = (ROOT / "_scripts" / "dossier_artiste.css").read_text()
    # Chemins absolus du site (/images/...) rendus relatifs à _site pour l'impression locale,
    # et images réduites en JPEG pour garder un PDF léger (à envoyer par e-mail).
    body = "".join(parts)
    small = SITE / "_dossier_img"
    small.mkdir(exist_ok=True)

    def shrink(m):
        src = m.group(1)
        dst = small / (src.strip("/").replace("/", "_").rsplit(".", 1)[0] + ".jpg")
        if not dst.exists():
            im = ImageOps.exif_transpose(Image.open(SITE / src.lstrip("/"))).convert("RGB")
            im.thumbnail((1500, 1500), Image.LANCZOS)
            im.save(dst, quality=80, optimize=True, progressive=True)
        return f'src="{dst.relative_to(SITE)}"'

    body = re.sub(r'src="(/images/[^"]+)"', shrink, body)
    body = re.sub(r'src="/(?!/)', 'src="', body)
    parts = [body]
    doc = f"""<!doctype html><html lang="{lang}"><head><meta charset="utf-8">
<base href="{SITE.as_uri()}/">
<title>Stéphanie Pommeret — {L['doc']}</title><style>{css}</style></head>
<body>{''.join(parts)}</body></html>"""

    tmp = SITE / f"_dossier_{lang}.html"
    tmp.write_text(doc)
    OUT.mkdir(exist_ok=True)
    pdf = OUT / L["file"]
    with tempfile.TemporaryDirectory() as prof:
        subprocess.run(["google-chrome", "--headless=new", "--disable-gpu", f"--user-data-dir={prof}",
                        "--no-pdf-header-footer", "--virtual-time-budget=20000",
                        f"--print-to-pdf={pdf}", tmp.as_uri()],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
    tmp.unlink()
    shutil.rmtree(SITE / "_dossier_img", ignore_errors=True) if lang == "en" else None
    (SITE / "documents").mkdir(exist_ok=True)
    shutil.copy(pdf, SITE / "documents" / L["file"])
    print(pdf, pdf.stat().st_size // 1024, "Ko")


if __name__ == "__main__":
    # Les chemins /images/... et /assets/... doivent se résoudre depuis _site : base href.
    for lang in ("fr", "en"):
        build(lang)
