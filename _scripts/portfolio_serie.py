#!/usr/bin/env python3
"""Portfolio PDF d'une série (fr et en), généré depuis la page construite dans _site.

Usage (après `jekyll build`) : python3 _scripts/portfolio_serie.py photos/habiterlaforet portfolio-habiter-la-foret
Produit documents/<nom>-stephanie-pommeret.pdf et ...-en.pdf : couverture, texte, une photo par page, contact.
Textes et images viennent de la page du site ; rien n'est écrit à la main ici.
"""
import html, pathlib, re, shutil, subprocess, sys, tempfile
from PIL import Image, ImageOps

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE, OUT, URL = ROOT / "_site", ROOT / "documents", "https://stephaniepommeret.com"
CSS = """
@font-face { font-family: 'Lato'; font-weight: 300; src: url(assets/fonts/lato-300.woff2); }
@font-face { font-family: 'Lato'; font-weight: 300; src: url(assets/fonts/lato-300-latin-ext.woff2); unicode-range: U+0100-024F, U+1E00-1EFF; }
@font-face { font-family: 'Playfair Display'; font-style: italic; src: url(assets/fonts/playfair-display-400-italic.woff2); }
@font-face { font-family: 'Playfair Display'; font-weight: 400; src: url(assets/fonts/titres-web-400.woff2); }
@page { size: A4; margin: 16mm 18mm; }
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: 'Lato', sans-serif; font-weight: 300; color: #222; font-size: 11pt; line-height: 1.6; }
a { color: inherit; text-decoration: none; }
h1, h2 { font-family: 'Playfair Display', serif; font-weight: 400; }
.page { break-before: page; height: 262mm; display: flex; flex-direction: column; justify-content: center; }
.cover { text-align: center; }
.cover img { width: 100%; max-height: 165mm; object-fit: contain; margin-bottom: 12mm; }
.cover h1 { font-size: 28pt; }
.cover .sub { margin-top: 3mm; font-family: 'Playfair Display', serif; font-style: italic; font-size: 13pt; color: #555; }
.cover .name { margin-top: 10mm; letter-spacing: 0.1em; text-transform: uppercase; font-size: 10pt; }
.text p + p { margin-top: 4mm; }
.text p { text-align: justify; hyphens: auto; }
.photo { align-items: center; }
.photo img { max-width: 100%; max-height: 250mm; object-fit: contain; }
.contact { text-align: center; }
.contact p + p { margin-top: 2mm; }
"""

def text_of(f):
    f = re.sub(r"<br\s*/?>", " ", f); f = re.sub(r"<[^>]+>", "", f)
    return re.sub(r"\s+", " ", html.unescape(f)).strip()

def build(page, name, lang):
    suffix = "-en" if lang == "en" else ""
    h = (SITE / (page + suffix + ".html")).read_text()
    title = text_of(re.search(r"<h1[^>]*>(.*?)</h1>", h, re.S).group(1))
    sub = re.search(r'class="[^"]*subtitle[^"]*"[^>]*>(.*?)</', h, re.S)
    body = re.search(r'<div class="project-content">(.*)</article>', h, re.S).group(1)
    paras = [text_of(p) for p in re.findall(r"<p[^>]*>(.*?)</p>", body, re.S) if ".pdf" not in p]
    paras = [p for p in paras if p]
    imgs = []
    for src in re.findall(r'<img[^>]*?src="(/images/[^"]+)"', h.split("<footer")[0]):
        src = re.sub(r"-(480|800)\.avif$", ".avif", src)
        if src not in imgs:
            imgs.append(src)
    small = SITE / "_portfolio_img"; small.mkdir(exist_ok=True)
    def jpg(src):
        dst = small / (pathlib.Path(src).stem + ".jpg")
        if not dst.exists():
            im = ImageOps.exif_transpose(Image.open(SITE / src.lstrip("/"))).convert("RGB")
            im.thumbnail((2000, 2000), Image.LANCZOS); im.save(dst, quality=85, optimize=True)
        return dst.relative_to(SITE)
    href = URL + "/" + page + suffix
    parts = [f'<section class="cover"><img src="{jpg(imgs[0])}" alt=""><h1>{html.escape(title)}</h1>'
             + (f'<p class="sub">{html.escape(text_of(sub.group(1)))}</p>' if sub else "")
             + '<p class="name">Stéphanie Pommeret</p></section>',
             '<section class="page text">' + "".join(f"<p>{html.escape(p)}</p>" for p in paras) + "</section>"]
    parts += [f'<section class="page photo"><img src="{jpg(s)}" alt=""></section>' for s in imgs[1:]]
    parts.append(f'<section class="page contact"><h2>Stéphanie Pommeret</h2><p><a href="{URL}">stephaniepommeret.com</a></p>'
                 f'<p>Instagram : @stephaniepommeret</p><p><a href="{href}">{href.replace("https://", "")}</a></p></section>')
    doc = (f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><base href="{SITE.as_uri()}/">'
           f'<title>{html.escape(title)} — Stéphanie Pommeret</title><style>{CSS}</style></head><body>{"".join(parts)}</body></html>')
    tmp = SITE / f"_portfolio_{lang}.html"; tmp.write_text(doc)
    OUT.mkdir(exist_ok=True)
    pdf = OUT / f"{name}-stephanie-pommeret{suffix}.pdf"
    with tempfile.TemporaryDirectory() as prof:
        subprocess.run(["google-chrome", "--headless=new", "--disable-gpu", f"--user-data-dir={prof}",
                        "--no-pdf-header-footer", "--virtual-time-budget=20000", f"--print-to-pdf={pdf}", tmp.as_uri()],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
    tmp.unlink()
    (SITE / "documents").mkdir(exist_ok=True); shutil.copy(pdf, SITE / "documents" / pdf.name)
    print(pdf, pdf.stat().st_size // 1024, "Ko")

if __name__ == "__main__":
    for lang in ("fr", "en"):
        build(sys.argv[1], sys.argv[2], lang)
    shutil.rmtree(SITE / "_portfolio_img", ignore_errors=True)
