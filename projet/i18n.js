/* ============================================================
   ÉcoleMax — Interface en 7 langues
   français · wolof · english · español · português · deutsch · العربية
   Le sélecteur s'ajoute tout seul (bouton flottant) : aucune
   modification du HTML n'est nécessaire. Les textes français
   d'origine sont mémorisés puis traduits à la volée.
   ============================================================ */
(function () {
  'use strict';

  var LANGS = {
    fr: { nom: 'Français', drapeau: '🇫🇷', dir: 'ltr' },
    wo: { nom: 'Wolof', drapeau: '🇸🇳', dir: 'ltr' },
    en: { nom: 'English', drapeau: '🇬🇧', dir: 'ltr' },
    es: { nom: 'Español', drapeau: '🇪🇸', dir: 'ltr' },
    pt: { nom: 'Português', drapeau: '🇵🇹', dir: 'ltr' },
    de: { nom: 'Deutsch', drapeau: '🇩🇪', dir: 'ltr' },
    ar: { nom: 'العربية', drapeau: '🇸🇦', dir: 'rtl' }
  };

  /* Clé = texte français affiché dans l'interface */
  var DICO = {
    /* --- navigation de l'application élève --- */
    'Accueil':      { wo: 'Kër', en: 'Home', es: 'Inicio', pt: 'Início', de: 'Start', ar: 'الرئيسية' },
    'IA':           { wo: 'IA', en: 'AI', es: 'IA', pt: 'IA', de: 'KI', ar: 'الذكاء' },
    'Quiz':         { wo: 'Quiz', en: 'Quiz', es: 'Cuestionario', pt: 'Questionário', de: 'Quiz', ar: 'اختبار' },
    'Trad':         { wo: 'Tekki', en: 'Translate', es: 'Traducir', pt: 'Traduzir', de: 'Übersetzen', ar: 'ترجمة' },
    'Exercices':    { wo: 'Njangale', en: 'Exercises', es: 'Ejercicios', pt: 'Exercícios', de: 'Übungen', ar: 'تدريبات' },
    'Profil':       { wo: 'Profil', en: 'Profile', es: 'Perfil', pt: 'Perfil', de: 'Profil', ar: 'الملف الشخصي' },

    /* --- accueil / menu --- */
    'Accès rapide': { wo: 'Jot ci gaaw', en: 'Quick access', es: 'Acceso rápido', pt: 'Acesso rápido', de: 'Schnellzugriff', ar: 'وصول سريع' },
    'Menu complet': { wo: 'Menu bu mat', en: 'Full menu', es: 'Menú completo', pt: 'Menu completo', de: 'Vollständiges Menü', ar: 'القائمة الكاملة' },
    'Tableau de bord': { wo: 'Faayda biir', en: 'Dashboard', es: 'Panel', pt: 'Painel', de: 'Übersicht', ar: 'لوحة التحكم' },
    'Professeur IA': { wo: 'Prof esu IA', en: 'AI Teacher', es: 'Profesor IA', pt: 'Professor IA', de: 'KI-Lehrer', ar: 'الأستاذ الذكي' },
    'Scanner':      { wo: 'Sakkan', en: 'Scanner', es: 'Escáner', pt: 'Escanear', de: 'Scanner', ar: 'ماسح ضوئي' },
    'Correcteur de texte': { wo: 'Sant texte', en: 'Text corrector', es: 'Corrector de texto', pt: 'Corretor de texto', de: 'Textkorrektur', ar: 'مدقق النصوص' },
    'Matières':     { wo: 'Matiiere', en: 'Subjects', es: 'Materias', pt: 'Matérias', de: 'Fächer', ar: 'المواد' },
    'Résultats':    { wo: 'Ndimbal', en: 'Results', es: 'Resultados', pt: 'Resultados', de: 'Ergebnisse', ar: 'النتائج' },
    'Historique':   { wo: 'Paster', en: 'History', es: 'Historial', pt: 'Histórico', de: 'Verlauf', ar: 'السجل' },
    'Abonnement':   { wo: 'Abonnement', en: 'Subscription', es: 'Suscripción', pt: 'Assinatura', de: 'Abonnement', ar: 'الاشتراك' },
    'Paramètres':   { wo: 'Parametar', en: 'Settings', es: 'Configuración', pt: 'Configurações', de: 'Einstellungen', ar: 'الإعدادات' },
    'Notifications': { wo: 'Xam-xam', en: 'Notifications', es: 'Notificaciones', pt: 'Notificações', de: 'Mitteilungen', ar: 'الإشعارات' },

    /* --- exercices / quiz / cours --- */
    "Bibliothèque d'exercices": { wo: 'Bibliyoteek njangale', en: 'Exercise library', es: 'Biblioteca de ejercicios', pt: 'Biblioteca de exercícios', de: 'Übungsbibliothek', ar: 'مكتبة التدريبات' },
    'Quiz Universel': { wo: 'Quiz bu mat', en: 'Universal quiz', es: 'Cuestionario universal', pt: 'Questionário universal', de: 'Universal-Quiz', ar: 'اختبار شامل' },
    'Traduction IA': { wo: 'Tekki IA', en: 'AI translation', es: 'Traducción IA', pt: 'Tradução IA', de: 'KI-Übersetzung', ar: 'ترجمة بالذكاء' },
    'Matières & Cours': { wo: 'Matiiere ak Kurs', en: 'Subjects & courses', es: 'Materias y cursos', pt: 'Matérias e cursos', de: 'Fächer & Kurse', ar: 'المواد والدروس' },
    'Résultats':    { wo: 'Ndimbal', en: 'Results', es: 'Resultados', pt: 'Resultados', de: 'Ergebnisse', ar: 'النتائج' },
    'Historique des corrections': { wo: 'Paster bu sant', en: 'Correction history', es: 'Historial de correcciones', pt: 'Histórico de correções', de: 'Korrekturverlauf', ar: 'سجل التصحيحات' },
    'Catégorie':    { wo: 'Xeet', en: 'Category', es: 'Categoría', pt: 'Categoria', de: 'Kategorie', ar: 'الفئة' },
    'Difficulté':   { wo: 'Jafe-jafe', en: 'Difficulty', es: 'Dificultad', pt: 'Dificuldade', de: 'Schwierigkeit', ar: 'الصعوبة' },
    'Ton score':    { wo: 'Sa dund', en: 'Your score', es: 'Tu puntaje', pt: 'Sua pontuação', de: 'Dein Ergebnis', ar: 'نتيجتك' },
    'Langue de traduction': { wo: 'Làkk bu tekki', en: 'Translation language', es: 'Idioma de traducción', pt: 'Idioma de tradução', de: 'Übersetzungssprache', ar: 'لغة الترجمة' },

    /* --- abonnement --- */
    'Changer de plan': { wo: 'Soppi abonnement', en: 'Change plan', es: 'Cambiar de plan', pt: 'Mudar de plano', de: 'Tarif wechseln', ar: 'تغيير الاشتراك' },
    'Choisis ton abonnement': { wo: 'Tànnal sa abonnement', en: 'Choose your subscription', es: 'Elige tu suscripción', pt: 'Escolha seu plano', de: 'Wähle dein Abonnement', ar: 'اختر اشتراكك' },
    'Valider le changement': { wo: 'Dindi soppi bi', en: 'Confirm change', es: 'Confirmar cambio', pt: 'Confirmar mudança', de: 'Änderung bestätigen', ar: 'تأكيد التغيير' },
    'Essai gratuit': { wo: 'Benn wu graat', en: 'Free trial', es: 'Prueba gratis', pt: 'Teste grátis', de: 'Kostenlos testen', ar: 'تجربة مجانية' },
    'Gratuit':      { wo: 'Graat', en: 'Free', es: 'Gratis', pt: 'Grátis', de: 'Kostenlos', ar: 'مجاني' },

    /* --- connexion / inscription --- */
    'Se connecter': { wo: 'Dugg', en: 'Log in', es: 'Iniciar sesión', pt: 'Entrar', de: 'Anmelden', ar: 'تسجيل الدخول' },
    "S'inscrire":   { wo: 'Seggtu', en: 'Sign up', es: 'Registrarse', pt: 'Cadastrar', de: 'Registrieren', ar: 'إنشاء حساب' },
    'Créer mon compte': { wo: 'Sos sama kont', en: 'Create my account', es: 'Crear mi cuenta', pt: 'Criar minha conta', de: 'Konto erstellen', ar: 'إنشاء حسابي' },
    'Pseudo':       { wo: 'Tur', en: 'Username', es: 'Usuario', pt: 'Usuário', de: 'Benutzername', ar: 'اسم المستخدم' },
    'Mot de passe': { wo: 'Mbind', en: 'Password', es: 'Contraseña', pt: 'Senha', de: 'Passwort', ar: 'كلمة المرور' },
    'Email (optionnel)': { wo: 'Email (bu wareef)', en: 'Email (optional)', es: 'Correo (opcional)', pt: 'E-mail (opcional)', de: 'E-Mail (optional)', ar: 'البريد (اختياري)' },
    'Niveau':       { wo: 'Njiitu', en: 'Level', es: 'Nivel', pt: 'Nível', de: 'Klasse', ar: 'المستوى' },
    'Mot de passe oublié ?': { wo: 'Fàtte nga mbind mi ?', en: 'Forgot password?', es: '¿Olvidaste tu contraseña?', pt: 'Esqueceu a senha?', de: 'Passwort vergessen?', ar: 'نسيت كلمة المرور؟' },

    /* --- actions --- */
    'Envoyer':      { wo: 'Saa', en: 'Send', es: 'Enviar', pt: 'Enviar', de: 'Senden', ar: 'إرسال' },
    'Corriger':     { wo: 'Sant', en: 'Correct', es: 'Corregir', pt: 'Corrigir', de: 'Korrigieren', ar: 'تصحيح' },
    'Rechercher':   { wo: 'Seet', en: 'Search', es: 'Buscar', pt: 'Buscar', de: 'Suchen', ar: 'بحث' },
    'Prendre une photo': { wo: 'Sakkan foto', en: 'Take a photo', es: 'Tomar una foto', pt: 'Tirar foto', de: 'Foto aufnehmen', ar: 'التقاط صورة' },
    'Se déconnecter': { wo: 'Génn', en: 'Log out', es: 'Cerrar sesión', pt: 'Sair', de: 'Abmelden', ar: 'تسجيل الخروج' },
    'Support':      { wo: 'Ndimbal', en: 'Support', es: 'Soporte', pt: 'Suporte', de: 'Hilfe', ar: 'الدعم' },

    /* --- site public --- */
    'Tarifs':       { wo: 'Tarif', en: 'Pricing', es: 'Precios', pt: 'Preços', de: 'Preise', ar: 'الأسعار' },
    'Fonctionnalités': { wo: 'Liggéey yi', en: 'Features', es: 'Funciones', pt: 'Recursos', de: 'Funktionen', ar: 'المميزات' },
    'Matières & Niveaux': { wo: 'Matiiere ak Njiitu', en: 'Subjects & levels', es: 'Materias y niveles', pt: 'Matérias e níveis', de: 'Fächer & Stufen', ar: 'المواد والمستويات' },
    'FAQ':          { wo: 'Laaj yu bari', en: 'FAQ', es: 'Preguntas frecuentes', pt: 'Perguntas frequentes', de: 'FAQ', ar: 'الأسئلة الشائعة' },
    'Contact':      { wo: 'Jokkoo', en: 'Contact', es: 'Contacto', pt: 'Contato', de: 'Kontakt', ar: 'اتصل بنا' },
    'Commencer gratuitement': { wo: 'Tambali ci graat', en: 'Start for free', es: 'Empezar gratis', pt: 'Começar grátis', de: 'Kostenlos starten', ar: 'ابدأ مجاناً' },
    'Connexion':    { wo: 'Dugg', en: 'Log in', es: 'Iniciar sesión', pt: 'Entrar', de: 'Anmelden', ar: 'تسجيل الدخول' },
    'Inscription':  { wo: 'Seggtu', en: 'Sign up', es: 'Registro', pt: 'Cadastro', de: 'Registrierung', ar: 'التسجيل' }
  };

  var SELECTEUR = '.nav button, .bottom-nav button, .section-title, .more-card .lb, .quick-card .lb, '
               + '.prof-card .lb, .btn, .plan-card .nm, label, h3, .card h3, .subtitle, .badge-plan';

  function normaliser(txt) {
    return String(txt || '')
      .replace(/[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}\u{FE0F}\u{200D}]/gu, '')
      .replace(/\s+/g, ' ')
      .trim();
  }

  function enveloppe(el, texte) {
    /* conserve l'émoji de tête (ex. « 🎓 ») et remplace le libellé */
    var brut = el.textContent || '';
    var m = brut.match(/^(\s*[^\p{L}\p{N}]*)/u);
    var prefixe = (m && m[1]) ? m[1] : '';
    el.textContent = prefixe + texte;
  }

  function appliquer(code) {
    var langue = LANGS[code] ? code : 'fr';
    document.documentElement.lang = langue;
    document.documentElement.dir = LANGS[langue].dir;
    var els = document.querySelectorAll(SELECTEUR);
    for (var i = 0; i < els.length; i++) {
      var el = els[i];
      if (el.children.length > 0) continue;            /* on ne touche qu'aux feuilles */
      if (!el.dataset.emFr) el.dataset.emFr = el.textContent;   /* mémorise le français */
      var source = normaliser(el.dataset.emFr);
      var trad = langue === 'fr' ? null : (DICO[source] && DICO[source][langue]);
      enveloppe(el, trad || el.dataset.emFr.trim());
    }
    /* quelques textes de formulaire (placeholder) */
    var ph = {
      fr: { 'Ton pseudo': 'Ton pseudo', '8+ caractères': '8+ caractères' },
      en: { 'Ton pseudo': 'Your username', '8+ caractères': '8+ characters' },
      es: { 'Ton pseudo': 'Tu usuario', '8+ caractères': '8+ caracteres' },
      pt: { 'Ton pseudo': 'Seu usuário', '8+ caractères': '8+ caracteres' },
      de: { 'Ton pseudo': 'Dein Benutzername', '8+ caractères': '8+ Zeichen' },
      ar: { 'Ton pseudo': 'اسم المستخدم', '8+ caractères': '٨ أحرف على الأقل' },
      wo: { 'Ton pseudo': 'Sa tur', '8+ caractères': '8+ araf' }
    }[langue] || {};
    document.querySelectorAll('input[placeholder]').forEach(function (inp) {
      if (!inp.dataset.emPh) inp.dataset.emPh = inp.placeholder;
      var t = ph[inp.dataset.emPh.trim()];
      inp.placeholder = t || inp.dataset.emPh;
    });
  }

  function drapeau() {
    try { return localStorage.getItem('ecolemax_lang') || 'fr'; } catch (e) { return 'fr'; }
  }

  function setLang(code) {
    if (!LANGS[code]) return;
    try { localStorage.setItem('ecolemax_lang', code); } catch (e) {}
    appliquer(code);
    majBouton(code);
  }

  function majBouton(code) {
    var b = document.getElementById('emLangBtn');
    if (b) b.innerHTML = LANGS[code].drapeau + ' <span style="font-size:11px;opacity:.75">' +
      code.toUpperCase() + '</span>';
    var s = document.getElementById('emLangSelect');
    if (s) s.value = code;
  }

  function construireSelecteur() {
    if (document.getElementById('emLangBox')) return;
    var box = document.createElement('div');
    box.id = 'emLangBox';
    box.style.cssText = 'position:fixed;right:10px;bottom:84px;z-index:99998;display:flex;'
      + 'align-items:center;gap:6px;background:#fff;border:1px solid #dfe5ee;border-radius:999px;'
      + 'padding:4px 8px;box-shadow:0 6px 20px rgba(15,23,42,.18);font:600 13px system-ui,sans-serif';
    var btn = document.createElement('span');
    btn.id = 'emLangBtn';
    btn.style.cssText = 'cursor:default';
    var sel = document.createElement('select');
    sel.id = 'emLangSelect';
    sel.setAttribute('aria-label', 'Langue / Language');
    sel.style.cssText = 'border:none;background:transparent;font:600 13px system-ui,sans-serif;'
      + 'color:#1e2a44;cursor:pointer;outline:none';
    Object.keys(LANGS).forEach(function (code) {
      var o = document.createElement('option');
      o.value = code;
      o.textContent = LANGS[code].drapeau + ' ' + LANGS[code].nom;
      sel.appendChild(o);
    });
    sel.addEventListener('change', function () { setLang(sel.value); });
    box.appendChild(btn);
    box.appendChild(sel);
    document.body.appendChild(box);
    majBouton(drapeau());
  }

  /* exposition globale (l'app et le site peuvent appeler setLang/appliquer) */
  window.EM_LANGS = LANGS;
  window.setLang = setLang;
  window.applyTranslations = appliquer;
  window.showLangPicker = function () {
    var s = document.getElementById('emLangSelect');
    if (s) s.focus();
  };

  function demarrer() {
    construireSelecteur();
    appliquer(drapeau());
    /* les écrans rendus dynamiquement (listes, cartes) sont retraduits */
    var obs = new MutationObserver(function () {
      var c = drapeau();
      if (c !== 'fr') appliquer(c);
    });
    try {
      obs.observe(document.body, { childList: true, subtree: true });
    } catch (e) {}
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', demarrer);
  } else {
    demarrer();
  }
})();
