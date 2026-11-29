"""Finalize the Twosales site for go-live.

Usage:
    python _tools/finalize.py --domain twosalesconsulting.com --email info@twosalesconsulting.com

What it does (idempotent, safe to re-run):
- replaces the placeholder e-mail address everywhere
- sets the hosting provider in the privacy policy (IONOS)
- adds canonical + Open Graph tags to every page
- writes robots.txt, sitemap.xml and .well-known/security.txt
- removes TODO comments
- builds dist/ (the exact files to upload) and dist.zip
"""
import argparse
import datetime as dt
import re
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLACEHOLDER_EMAIL = "info@twosalesconsulting.com"
PAGES = ["index.html", "about.html", "approach.html", "services.html", "how-we-work.html",
         "contact.html", "legal-notice.html", "privacy-policy.html"]
PUBLIC_PAGES = PAGES[:6] + ["legal-notice.html", "privacy-policy.html"]
UPLOAD = PAGES + ["404.html", ".htaccess", "robots.txt", "sitemap.xml", "favicon.svg", "favicon.ico",
                  "favicon-32.png", "apple-touch-icon.png", "icon-512.png", "assets", ".well-known"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--domain", required=True, help="e.g. twosalesconsulting.com (without www / https)")
    ap.add_argument("--email", required=True)
    ap.add_argument("--host", default="IONOS", help="hosting provider name for the privacy policy")
    a = ap.parse_args()
    domain = a.domain.lower().removeprefix("https://").removeprefix("http://").removeprefix("www.").strip("/")
    base = f"https://{domain}"
    old_email = PLACEHOLDER_EMAIL

    # remember a previously finalized e-mail so re-runs can switch addresses
    marker = ROOT / "_tools" / ".finalized"
    if marker.exists():
        prev = dict(line.split("=", 1) for line in marker.read_text().splitlines() if "=" in line)
        old_email = prev.get("email", old_email)

    for name in PAGES + ["404.html"]:
        p = ROOT / name
        s = p.read_text(encoding="utf-8")
        s = s.replace(old_email, a.email)
        s = re.sub(r"\n?[ \t]*<!-- TODO:.*?-->", "", s)
        s = s.replace("[hosting provider]", a.host)
        # canonical + Open Graph (replace previous block if present)
        s = re.sub(r"  <!-- seo -->.*?<!-- /seo -->\n", "", s, flags=re.S)
        if name != "404.html":
            path = "/" if name == "index.html" else f"/{name}"
            title = re.search(r"<title>(.*?)</title>", s).group(1)
            desc_m = re.search(r'<meta name="description" content="(.*?)">', s)
            desc = desc_m.group(1) if desc_m else ""
            seo = (f'  <!-- seo -->\n'
                   f'  <link rel="canonical" href="{base}{path}">\n'
                   f'  <meta property="og:type" content="website">\n'
                   f'  <meta property="og:site_name" content="Twosales Consulting LLC">\n'
                   f'  <meta property="og:title" content="{title}">\n'
                   f'  <meta property="og:description" content="{desc}">\n'
                   f'  <meta property="og:url" content="{base}{path}">\n'
                   f'  <meta property="og:image" content="{base}/icon-512.png">\n'
                   f'  <!-- /seo -->\n')
            s = s.replace('  <link rel="stylesheet" href="assets/styles.css">\n',
                          seo + '  <link rel="stylesheet" href="assets/styles.css">\n', 1)
        p.write_text(s, encoding="utf-8")

    today = dt.date.today()
    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {base}/sitemap.xml\n", encoding="utf-8")
    urls = "\n".join(
        f"  <url><loc>{base}{'/' if n == 'index.html' else '/' + n}</loc><lastmod>{today}</lastmod></url>"
        for n in PUBLIC_PAGES)
    (ROOT / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}\n</urlset>\n',
        encoding="utf-8")
    wk = ROOT / ".well-known"
    wk.mkdir(exist_ok=True)
    expires = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=365)).strftime("%Y-%m-%dT00:00:00Z")
    (wk / "security.txt").write_text(
        f"Contact: mailto:{a.email}\nExpires: {expires}\nPreferred-Languages: en\nCanonical: {base}/.well-known/security.txt\n",
        encoding="utf-8")
    marker.write_text(f"domain={domain}\nemail={a.email}\n")

    # dist/ = exactly what goes on the server
    dist = ROOT / "dist"
    if dist.exists():
        shutil.rmtree(dist)
    dist.mkdir()
    for item in UPLOAD:
        src = ROOT / item
        if src.is_dir():
            shutil.copytree(src, dist / item)
        else:
            shutil.copy2(src, dist / item)
    zpath = ROOT / "dist.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(dist.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(dist).as_posix())

    left = [n for n in PAGES if PLACEHOLDER_EMAIL in (ROOT / n).read_text(encoding="utf-8") and a.email != PLACEHOLDER_EMAIL]
    print(f"Finalized for {base} / {a.email}")
    print(f"dist/: {sum(1 for f in dist.rglob('*') if f.is_file())} files, dist.zip: {zpath.stat().st_size} bytes")
    print("Placeholder e-mail still present in:", left or "none")


if __name__ == "__main__":
    main()
