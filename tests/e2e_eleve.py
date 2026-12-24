#!/usr/bin/env python3
"""Test de bout en bout ÉcoleMax — comme un vrai élève, dans un vrai navigateur.

Prérequis : pip install playwright pillow ; python -m playwright install chromium
Lancement : python3 tests/e2e_eleve.py   (PLAYWRIGHT_BROWSERS_PATH=/tmp/pw si besoin)
"""
import json
import random
import re
import sys
import time

from playwright.sync_api import sync_playwright

BASE = "https://ecolemax.onrender.com"
PSEUDO = "eleve" + str(random.randint(100000, 999999))
MDP = "Test2026x"
IMAGE = "/tmp/e2e/exercice.jpg"  # image d'exercice générée si absente
RESULTATS = []


def etape(nom, ok, detail=""):
    RESULTATS.append((nom, bool(ok), str(detail)[:160]))
    print(("✅" if ok else "❌"), nom, "—", str(detail)[:160], flush=True)


from PIL import Image, ImageDraw, ImageFont
import os as _os
if not _os.path.isfile(IMAGE):
    _im = Image.new("RGB", (900, 320), "white")
    _d = ImageDraw.Draw(_im)
    try:
        _f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34)
    except Exception:
        _f = None
    _d.text((40, 60), "Exercice de mathematiques", fill="black", font=_f)
    _d.text((40, 130), "Resous l'equation : 3x + 5 = 20", fill="black", font=_f)
    _d.text((40, 200), "Trouve la valeur de x.", fill="black", font=_f)
    _os.makedirs(_os.path.dirname(IMAGE), exist_ok=True)
    _im.save(IMAGE, "JPEG", quality=90)


with sync_playwright() as p:
    navigateur = p.chromium.launch()
    ctx = navigateur.new_context(viewport={"width": 420, "height": 900},
                                 locale="fr-FR",
                                 user_agent="Mozilla/5.0 (Linux; Android 13; Pixel 6) AppleWebKit/537.36 "
                                            "(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36")
    page = ctx.new_page()
    erreurs_js = []
    page.on("pageerror", lambda e: erreurs_js.append(str(e)[:200]))

    # ─── 1. Page d'accueil ───────────────────────────────────────────────
    page.goto(BASE, wait_until="domcontentloaded", timeout=120000)
    titre = page.title()
    etape("1. Accueil : page chargée", "ÉcoleMax" in titre, titre)

    # ─── 2. Inscription depuis la modale du site ─────────────────────────
    page.get_by_role("button", name=re.compile("S'inscrire", re.I)).first.click(timeout=30000)
    page.wait_for_selector("#rPseudo", timeout=20000)
    page.fill("#rPseudo", PSEUDO)
    page.fill("#rMdp", MDP)
    page.select_option("#rNiveau", "3ème")
    page.get_by_role("button", name=re.compile("Créer mon compte", re.I)).click(timeout=30000)
    page.wait_for_url("**/app.html", timeout=60000)
    page.wait_for_selector("#appMain", state="visible", timeout=60000)
    page.wait_for_timeout(1500)
    etape("2. Inscription site → espace élève", "/app.html" in page.url, PSEUDO)

    connecte = page.evaluate("(() => { try { return JSON.parse(localStorage.getItem('em_user')||'null'); } catch(e){ return null; } })()")
    etape("3. Élève connecté dans l'application", bool(connecte), json.dumps(connecte))

    # ─── 3. Déconnexion puis connexion (pseudo en MAJUSCULES) ────────────
    page.evaluate("(() => { try { logout(); } catch(e){} })()")
    page.wait_for_timeout(800)
    page.evaluate("(() => { try { showLogin(); } catch(e){} })()")
    page.wait_for_selector("#lPseudo", state="visible", timeout=20000)
    page.fill("#lPseudo", "  " + PSEUDO.upper() + "  ")
    page.fill("#lMdp", MDP)
    page.get_by_role("button", name=re.compile("Se connecter", re.I)).click(timeout=30000)
    page.wait_for_selector("#appMain", state="visible", timeout=60000)
    page.wait_for_timeout(1500)
    connecte2 = page.evaluate("(() => { try { return JSON.parse(localStorage.getItem('em_user')||'null'); } catch(e){ return null; } })()")
    etape("4. Déconnexion + reconnexion (pseudo en majuscules)", bool(connecte2), json.dumps(connecte2))

    # ─── 4. Photo d'exercice → IA ────────────────────────────────────────
    pret = page.evaluate("(() => { try { goToTab('photo'); return true; } catch(e) { return String(e); } })()")
    page.wait_for_timeout(800)
    page.set_input_files("#galleryInput", IMAGE, timeout=30000)
    page.wait_for_selector("#photoPreview.show", timeout=20000)
    page.fill("#photoQuestion", "Résous cet exercice et explique étape par étape.")
    t0 = time.time()
    page.click("#photoBtn", timeout=20000)
    page.wait_for_function(
        "(() => { const r = document.getElementById('photoResult'); const a = document.getElementById('photoAlert');"
        " return (r && r.innerText.trim().length > 40) || (a && a.innerText.trim().length > 5); })()",
        timeout=120000)
    duree = time.time() - t0
    texte_ia = page.inner_text("#photoResult")
    alerte = page.inner_text("#photoAlert")
    ok_ia = ("x" in texte_ia.lower()) and (("5" in texte_ia) or ("15" in texte_ia))
    etape("5. IA photo sur l'app (image envoyée, réponse reçue)", ok_ia,
          "%.1fs | alerte=%r | %s" % (duree, alerte, texte_ia[:120].replace("\n", " ")))
    btn_etat = page.evaluate("(() => { const b = document.getElementById('photoBtn'); return b ? (b.disabled + '|' + b.innerText) : ''; })()")
    etape("5b. Bouton photo réactivé après réponse", btn_etat.startswith("false"), btn_etat)

    # ─── 5. Questions IA texte + quiz (parcours élève) ───────────────────
    page.evaluate("(() => { try { goToTab('chat'); } catch(e){} })()")
    page.wait_for_timeout(500)
    page.fill("#chatInput", "Combien font 7 x 8 ?")
    page.evaluate("(() => { try { askIA(); } catch(e){} })()")
    page.wait_for_function(
        "(() => { const m = document.getElementById('chatMsgs'); return m && /56/.test(m.innerText); })()",
        timeout=60000)
    etape("6. Professeur IA (chat) répond", True, "7 x 8 = 56")

    page.evaluate("(() => { try { goToTab('exercises'); } catch(e){} })()")
    page.wait_for_timeout(2500)
    nb_ex = page.evaluate("(() => document.querySelectorAll('#exList .card, #exList > div').length)()")
    etape("7. Bibliothèque d'exercices chargée", nb_ex > 0, "%s éléments" % nb_ex)

    # ─── 6. Tableau de bord admin avec ecolemax2026 ──────────────────────
    page2 = ctx.new_page()
    page2.goto(BASE + "/dashboard", wait_until="domcontentloaded", timeout=120000)
    page2.wait_for_selector("#pw", timeout=30000)
    page2.fill("#pw", "ecolemax2026")
    page2.click("#loginBtn", timeout=20000)
    page2.wait_for_selector("#app", state="visible", timeout=45000)
    page2.wait_for_timeout(3000)
    stats = page2.evaluate("""(() => {
        const t = (id) => { const e = document.getElementById(id); return e ? e.innerText.trim() : null; };
        return { users: t('k-users') || t('s-users'), site: t('k-site'), app: t('k-app'),
                 apercu: (document.querySelector('#v-apercu') ? document.querySelector('#v-apercu').innerText.slice(0,200) : null) };
    })()""")
    etape("8. Dashboard admin : connexion avec ecolemax2026", page2.is_visible("#app"), json.dumps(stats, ensure_ascii=False)[:200])

    # l'élève créé apparaît-il dans la liste des inscrits ?
    page2.wait_for_timeout(1500)
    trouve = page2.evaluate("""(pseudo) => document.body.innerText.toUpperCase().includes(pseudo.toUpperCase())""", PSEUDO)
    etape("9. L'élève inscrit apparaît dans le dashboard", trouve, PSEUDO)

    if erreurs_js:
        print("⚠️ erreurs JS :", erreurs_js[:3])
    page.screenshot(path="/tmp/e2e/capture_app.png", full_page=False)
    page2.screenshot(path="/tmp/e2e/capture_dashboard.png", full_page=False)
    navigateur.close()

ok = sum(1 for _n, o, _d in RESULTATS if o)
print("\nBILAN : %d/%d étapes OK" % (ok, len(RESULTATS)))
sys.exit(0 if ok == len(RESULTATS) else 1)
