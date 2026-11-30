/* ==========================================================================
   Mvrius — interactions & motion design (aucune dépendance)
   ========================================================================== */
(() => {
  'use strict';
  window.MV = true;

  const root = document.documentElement;
  // Animations réduites : choix du visiteur (bouton en bas de page), sinon réglage de l'appareil
  // (déjà posé par le script d'en-tête sur la plupart des pages)
  const MOTION_KEY = 'mv-motion';
  let motionChoice = null;
  try { motionChoice = localStorage.getItem(MOTION_KEY); } catch (e) { /* stockage indisponible */ }
  if (motionChoice === 'reduce' || (motionChoice !== 'full' && matchMedia('(prefers-reduced-motion: reduce)').matches)) root.classList.add('reduced');
  const reduced = root.classList.contains('reduced');
  const finePointer = matchMedia('(hover: hover) and (pointer: fine)').matches;
  const wide = matchMedia('(min-width: 961px)');

  /* ---------- Mode allégé (ordinateurs modestes) ---------- */
  // Quand la page manque de fluidité, les effets décoratifs les plus coûteux sont coupés (classe « lite »,
  // voir style.css). La mesure est faite une fois, après l'intro, et son résultat est gardé une semaine.
  const LITE_KEY = 'mv-lite';
  let liteMemo = null;
  try { liteMemo = JSON.parse(localStorage.getItem(LITE_KEY) || 'null'); } catch (e) { /* stockage indisponible */ }
  if (!liteMemo || typeof liteMemo.t !== 'number' || Date.now() - liteMemo.t > 7 * 864e5) liteMemo = null;
  if (liteMemo?.lite || (navigator.deviceMemory || 8) <= 2 || (navigator.hardwareConcurrency || 8) <= 2) root.classList.add('lite');
  const lite = () => root.classList.contains('lite');

  const $ = (s, c = document) => c.querySelector(s);
  const $$ = (s, c = document) => [...c.querySelectorAll(s)];
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const lerp = (a, b, t) => a + (b - a) * t;
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const SPACES = /([ \t\n\r]+)/; // l'espace insécable reste collé au mot
  const PUNCT = /^[  ]?[.,;:!?…)»]+$/;

  /* ---------- Découpage des titres en mots ---------- */
  function splitWords(el) {
    let i = 0;
    const walk = node => {
      [...node.childNodes].forEach(child => {
        if (child.nodeType === Node.TEXT_NODE) {
          const frag = document.createDocumentFragment();
          child.textContent.split(SPACES).forEach(part => {
            if (!part) return;
            if (SPACES.test(part) && !part.trim()) { frag.append(part); return; }
            const w = document.createElement('span');
            const inner = document.createElement('span');
            w.className = 'w';
            inner.textContent = part;
            inner.style.setProperty('--i', i++);
            w.append(inner);
            frag.append(w);
          });
          child.replaceWith(frag);
        } else if (child.nodeType === Node.ELEMENT_NODE && child.tagName !== 'BR') {
          walk(child);
        }
      });
    };
    walk(el);
    // Évite qu'une ponctuation se retrouve seule en début de ligne
    $$('.w', el).forEach(w => {
      if (!PUNCT.test(w.textContent)) return;
      const prev = w.previousSibling;
      if (!prev || prev.nodeType !== Node.ELEMENT_NODE) return;
      const nw = document.createElement('span');
      nw.className = 'nw';
      prev.before(nw);
      nw.append(prev, w);
    });
    el.classList.add('is-split');
  }
  $$('[data-split]').forEach(splitWords);

  /* ---------- Intro ---------- */
  // Position de défilement (le navigateur ne la restaure pas, voir <head>) : on repart du haut
  // à chaque rechargement, et on retrouve sa position avec le bouton Retour.
  if (root.dataset.nav) {
    const scrollKey = `mv-scroll-${location.pathname}`;
    const jump = top => scrollTo({ top, left: 0, behavior: 'instant' });
    if (root.dataset.nav === 'reload') {
      jump(0);
      addEventListener('load', () => jump(0), { once: true });
    } else if (root.dataset.nav === 'back_forward') {
      let saved = null;
      try { saved = sessionStorage.getItem(scrollKey); } catch (e) { /* stockage indisponible */ }
      if (saved !== null) addEventListener('load', () => jump(+saved), { once: true });
    }
    addEventListener('pagehide', () => {
      try { sessionStorage.setItem(scrollKey, String(Math.round(scrollY))); } catch (e) { /* stockage indisponible */ }
    });
  }
  const loader = $('.loader');
  const startIntro = () => {
    root.classList.add('is-ready');
    document.dispatchEvent(new Event('mv:ready'));
    setTimeout(measureSmoothness, 400);
  };

  // Le mode allégé est retenu une semaine ; un ordinateur fluide est re-mesuré à chaque visite.
  function rememberLite() {
    try { localStorage.setItem(LITE_KEY, JSON.stringify({ lite: true, t: Date.now() })); } catch (e) { /* stockage indisponible */ }
  }

  // Fluidité mesurée pendant 2,5 s, au moment où l'intro s'anime : si plus d'une image sur quatre
  // met plus de 34 ms (moins de 30 images par seconde), on passe en mode allégé.
  function measureSmoothness() {
    if (liteMemo || lite() || reduced || document.hidden) return;
    const frames = [];
    let last = 0;
    const start = performance.now();
    const tick = t => {
      if (document.hidden) return; // onglet masqué : mesure faussée, on réessaiera à la prochaine visite
      if (last) frames.push(t - last);
      last = t;
      if (t - start < 2500) { requestAnimationFrame(tick); return; }
      if (frames.length < 20) return;
      if (frames.filter(d => d > 34).length / frames.length > .25) {
        rememberLite();
        enableLite();
      }
    };
    requestAnimationFrame(tick);
  }

  // Pendant l'utilisation (défilement, souris), la boucle d'animation note la durée de ses images :
  // si plus d'une sur cinq dépasse 34 ms, on passe aussi en mode allégé.
  const usage = { prev: 0, n: 0, slow: 0 };
  function noteFrame(t) {
    if (lite() || reduced) return;
    // Seulement les images qui se suivent (la boucle était active), pas la reprise après un repos
    if (usage.prev && t - usage.prev < 250) {
      usage.n++;
      if (t - usage.prev > 34) usage.slow++;
      if (usage.n >= 120) {
        if (usage.slow / usage.n > .2) {
          rememberLite();
          enableLite();
        }
        usage.n = usage.slow = 0;
      }
    }
    usage.prev = t;
  }

  if (loader && getComputedStyle(loader).display !== 'none') {
    // La barre et le titre sont animés en CSS : ils restent fluides même pendant le chargement.
    // L'intro se termine au plus tôt à MIN ms après l'ouverture de la page, une fois les polices prêtes.
    const tips = $$('.loader__tips li');
    const tipEl = $('.js-loader-tip');
    if (tips.length && tipEl) tipEl.textContent = tips[Math.floor(Math.random() * tips.length)].textContent;
    const MIN = tips.length ? 1900 : 1300;
    Promise.all([
      wait(Math.max(0, MIN - performance.now())),
      Promise.race([document.fonts ? document.fonts.ready : Promise.resolve(), wait(1200)]),
    ]).then(() => {
      loader.classList.add('is-done');
      setTimeout(startIntro, 250);
      setTimeout(() => loader.remove(), 1100);
    });
  } else {
    if (loader) loader.remove();
    requestAnimationFrame(() => requestAnimationFrame(startIntro));
  }

  /* ---------- Apparitions au scroll ---------- */
  $$('[data-stagger]').forEach(group => {
    $$(':scope > [data-reveal]', group).forEach((el, i) => el.style.setProperty('--d', i * 90));
  });
  $$('.footer__word span').forEach((s, i) => s.style.setProperty('--d', i * 70));

  const revealTargets = $$('[data-reveal], [data-split], .footer__word');
  if (reduced || !('IntersectionObserver' in window)) {
    revealTargets.forEach(el => el.classList.add('is-in'));
  } else {
    const show = (entries, obs) => entries.forEach(e => {
      if (!e.isIntersecting) return;
      e.target.classList.add('is-in');
      obs.unobserve(e.target);
    });
    const io = new IntersectionObserver(show, { rootMargin: '0px 0px -12% 0px', threshold: 0 }); // fiable même pour les blocs très hauts
    // Tout en bas de la page, la marge empêcherait l'apparition : on observe sans marge
    const ioEnd = new IntersectionObserver(show, { threshold: 0 });
    const endY = document.documentElement.scrollHeight - innerHeight * .15;
    revealTargets.forEach(el => (el.getBoundingClientRect().bottom + scrollY > endY ? ioEnd : io).observe(el));
  }
  // Une fois apparu, on retire le délai pour que les survols restent vifs
  document.addEventListener('transitionend', e => {
    if (e.propertyName === 'transform' && e.target.matches?.('[data-reveal].is-in')) e.target.classList.add('revealed');
  });

  const pad2 = n => String(n).padStart(2, '0');
  // Textes de l'interface selon la langue de la page (<html lang>)
  const LANG = root.lang === 'en' ? 'en' : 'fr';
  const T = {
    fr: {
      locale: 'fr-FR', typing: "est en train d'écrire…", today: "Aujourd'hui à",
      reviewsPause: 'Mettre en pause le défilement des avis', reviewsPlay: 'Reprendre le défilement des avis',
      copied: 'Adresse copiée !', linkCopied: 'Lien copié !', sending: 'Envoi en cours…',
      invalid: 'Merci de compléter les champs en rouge.', failed: "L'envoi n'a pas fonctionné. Écrivez-moi directement à",
      menuOpen: 'Ouvrir le menu', menuClose: 'Fermer le menu',
      motionOff: 'Réduire les animations', motionOn: 'Activer les animations',
      diagDone: 'Résultat', colon: '\u00a0: ',
      diagShare: score => ({
        text: `J'ai obtenu ${score}/100 au diagnostic express de mon serveur Discord. Et le vôtre\u00a0?`,
        url: `https://mvriuus.fr/diagnostic/${score}/`,
      }),
      shareCopied: 'Copié ! Collez-le sur Discord',
      diagMessage: (score, weak) => `Bonjour, j'ai fait le diagnostic express : ${score}/100.`
        + (weak.length ? ` Points à améliorer : ${weak.join(', ')}.` : '') + ' J\'aimerais en discuter avec vous.',
      // Plan d'action envoyé par e-mail : étapes par question (même ordre que le diagnostic)
      plan: {
        steps: [
          ["Réduisez votre règlement à 8 à 10 règles courtes, une idée par règle.",
            "Affichez-le dans le premier salon visible et faites-le accepter dès l'arrivée (écran d'accueil ou rôle à valider).",
            "Indiquez les sanctions prévues, pour que tout le staff applique les mêmes règles."],
          ["Listez vos rôles et supprimez les doublons : un rôle = un usage.",
            "Retirez « Administrateur » à tous les rôles sauf le vôtre, et donnez à chaque rôle du staff uniquement ce dont il a besoin.",
            "Vérifiez @everyone : pas de mention de tout le serveur, pas d'invitations à volonté, pas de webhooks."],
          ["Regroupez vos salons en 4 à 6 catégories claires (Accueil, Infos, Discussion, Vocaux, Staff).",
            "Supprimez ou archivez les salons sans message depuis un mois.",
            "Testez avec un compte neuf : un nouveau doit trouver où parler en quelques secondes."],
          ["Gardez un bot par besoin : accueil, modération et sécurité, tickets.",
            "Activez l'AutoMod de Discord : spam, mentions en masse et mots interdits.",
            "Mettez en place des tickets pour que les demandes n'arrivent plus en messages privés."],
          ["Recrutez 2 ou 3 modérateurs de confiance plutôt qu'une grande équipe.",
            "Écrivez une courte charte : quand intervenir, et quelle sanction pour quoi.",
            "Créez un salon staff et un journal des sanctions pour que toute l'équipe suive."],
          ["Fixez un rendez-vous régulier, même jour et même heure : soirée jeux, débat, concours.",
            "Annoncez-le quelques jours avant et rappelez-le le jour même.",
            "Demandez à vos membres ce qu'ils veulent avec un sondage."],
        ],
        links: ['reglement-serveur-discord', 'securiser-serveur-discord', 'structurer-salons-discord',
          'tickets-support-discord', 'recruter-equipe-moderation', 'organiser-evenement-discord'],
        growth: ['Croissance', ["Nouez des partenariats avec des serveurs proches du vôtre, de taille comparable.",
          "Créez un lien d'invitation par source (réseaux, partenaires, annuaires) pour mesurer ce qui marche.",
          "Sondez vos membres chaque trimestre pour faire évoluer le serveur avec eux."], 'attirer-membres-serveur-discord'],
        base: 'https://mvriuus.fr/conseils/',
        subject: score => `Diagnostic express : plan d'action demandé (${score}/100)`,
        head: (score, title) => `Votre plan d'action Discord : ${score}/100 (${title})`,
        intro: n => n ? 'Voici vos priorités, de la plus urgente à la moins urgente.' : 'Votre serveur a de bonnes bases. Voici comment aller plus loin.',
        read: 'À lire',
        outro: "Besoin d'aide pour tout mettre en place ? Demandez un devis, je réponds sous 48 h : https://mvriuus.fr/contact/",
        sign: 'Marius (Mvrius)',
        done: 'Plan envoyé ! Regardez dans votre boîte mail (et dans les spams, au cas où).',
        invalid: 'Indiquez une adresse e-mail valide.',
      },
    },
    en: {
      locale: 'en-US', typing: 'is typing…', today: 'Today at',
      reviewsPause: 'Pause the reviews', reviewsPlay: 'Resume the reviews',
      copied: 'Address copied!', linkCopied: 'Link copied!', sending: 'Sending…',
      invalid: 'Please fill in the fields in red.', failed: "Sending didn't work. Email me directly at",
      menuOpen: 'Open menu', menuClose: 'Close menu',
      motionOff: 'Reduce motion', motionOn: 'Turn animations on',
      diagDone: 'Result', colon: ': ',
      diagShare: score => ({
        text: `My Discord server scored ${score}/100 on the quick check-up. What about yours?`,
        url: 'https://mvriuus.fr/en/diagnostic/',
      }),
      shareCopied: 'Copied! Paste it on Discord',
      diagMessage: (score, weak) => `Hi, I took the quick check-up: ${score}/100.`
        + (weak.length ? ` Areas to improve: ${weak.join(', ')}.` : '') + ' I would like to discuss it with you.',
      plan: {
        steps: [
          ['Cut your rules down to 8 to 10 short rules, one idea per rule.',
            'Show them in the first visible channel and have them accepted on arrival (welcome screen or a role to confirm).',
            'State the planned sanctions, so the whole staff applies the same rules.'],
          ['List your roles and remove duplicates: one role = one purpose.',
            'Remove “Administrator” from every role except yours, and give each staff role only what it needs.',
            'Check @everyone: no pinging the whole server, no unlimited invites, no webhooks.'],
          ['Group your channels into 4 to 6 clear categories (Welcome, Info, Chat, Voice, Staff).',
            'Delete or archive channels with no message for a month.',
            'Test with a fresh account: a newcomer should find where to talk within seconds.'],
          ['Keep one bot per need: welcome, moderation and security, tickets.',
            "Turn on Discord's AutoMod: spam, mass mentions and banned words.",
            'Set up tickets so requests stop arriving as private messages.'],
          ['Recruit 2 or 3 trusted moderators rather than a big team.',
            'Write a short charter: when to step in, and which sanction for what.',
            'Create a staff channel and a sanctions log so the whole team stays in sync.'],
          ['Set a regular date, same day and same time: game night, debate, contest.',
            'Announce it a few days before and remind people on the day.',
            'Ask your members what they want with a poll.'],
        ],
        links: ['reglement-serveur-discord', 'securiser-serveur-discord', 'structurer-salons-discord',
          'tickets-support-discord', 'recruter-equipe-moderation', 'organiser-evenement-discord'],
        growth: ['Growth', ['Build partnerships with servers close to yours, of a similar size.',
          'Create one invite link per source (socials, partners, directories) to measure what works.',
          'Survey your members every quarter to grow the server with them.'], 'attirer-membres-serveur-discord'],
        base: 'https://mvriuus.fr/en/conseils/',
        subject: score => `Diagnostic express : plan d'action demandé (${score}/100, EN)`,
        head: (score, title) => `Your Discord action plan: ${score}/100 (${title})`,
        intro: n => n ? 'Here are your priorities, from most to least urgent.' : 'Your server has solid foundations. Here is how to go further.',
        read: 'Read',
        outro: 'Need help putting it all in place? Request a quote, I reply within 48 hours: https://mvriuus.fr/en/contact/',
        sign: 'Marius (Mvrius)',
        done: 'Plan sent! Check your inbox (and your spam folder, just in case).',
        invalid: 'Please enter a valid email address.',
      },
    },
  }[LANG];
  const numberFormat = new Intl.NumberFormat(T.locale);
  const fmt = n => numberFormat.format(n);

  /* ---------- Compteurs Discord en direct ---------- */
  function animateNumber(el, to) {
    if (reduced) { el.textContent = fmt(to); return; }
    const t0 = performance.now();
    const step = t => {
      const p = clamp((t - t0) / 1400, 0, 1);
      el.textContent = fmt(Math.round(to * (1 - Math.pow(1 - p, 3))));
      if (p < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }
  function whenVisible(el, fn) {
    if (!('IntersectionObserver' in window)) return fn();
    const io = new IntersectionObserver(([e]) => {
      if (!e.isIntersecting) return;
      io.disconnect();
      fn();
    }, { rootMargin: '0px 0px -20% 0px' });
    io.observe(el);
  }
  // Les chiffres viennent de l'invitation publique de chaque serveur, demandée à Discord depuis le
  // navigateur et gardée 10 min. Si Discord ne répond pas (limite d'appels, bloqueur, VPN…), le site
  // se sert du relevé fait toutes les heures par GitHub (tools/discord_counts.py), puis de la
  // dernière valeur vue par le visiteur.
  const store = {
    get: key => { try { return JSON.parse(localStorage.getItem(key) || 'null'); } catch (e) { return null; } },
    set: (key, value) => { try { localStorage.setItem(key, JSON.stringify(value)); } catch (e) { /* stockage indisponible */ } },
  };
  const SNAPSHOT = 'https://raw.githubusercontent.com/mariusboost63-stack/mvrius-site/data/discord.json';
  let snapshot = null;
  const getSnapshot = () => (snapshot = snapshot || fetch(SNAPSHOT, { cache: 'no-cache' })
    .then(r => (r.ok ? r.json() : null)).then(d => (d && d.servers) || {}).catch(() => ({})));
  let discordDown = false;
  let inviteQueue = Promise.resolve();
  function fetchInvite(code) {
    const key = `mv-invite-${code}`;
    const cached = store.get(key);
    if (cached && Date.now() - cached.t < 10 * 60 * 1000) return Promise.resolve(cached);
    // Une requête à la fois : Discord refuse les appels trop rapprochés
    const request = async () => {
      if (discordDown) throw new Error('Discord indisponible');
      for (let attempt = 0; attempt < 2; attempt++) {
        const timeout = window.AbortSignal && AbortSignal.timeout ? AbortSignal.timeout(4000) : undefined;
        const res = await fetch(`https://discord.com/api/v10/invites/${code}?with_counts=true`, { signal: timeout });
        if (res.status === 429 && !attempt) {
          const { retry_after: retry = 1 } = await res.json().catch(() => ({}));
          await wait(Math.min(retry, 3) * 1000);
          continue;
        }
        if (!res.ok) throw new Error(res.status);
        const d = await res.json();
        const data = { t: Date.now(), members: d.approximate_member_count, online: d.approximate_presence_count };
        store.set(key, data);
        return data;
      }
      throw new Error('Discord indisponible');
    };
    const result = inviteQueue.then(request).catch(async err => {
      // Discord injoignable ou limité depuis ce navigateur : inutile d'insister pour les serveurs
      // suivants (seule une invitation introuvable ne concerne que ce serveur)
      if (!['400', '404'].includes(err.message)) discordDown = true;
      const snap = (await getSnapshot())[code];
      if (snap && snap.members) return { members: snap.members, online: snap.online || 0 };
      if (cached) return { ...cached, online: 0 }; // dernière valeur connue, sans « en ligne »
      throw new Error('Aucun chiffre disponible');
    });
    inviteQueue = result.catch(() => {});
    return result;
  }
  const invites = $$('[data-invite]').map(row => {
    const code = row.dataset.invite;
    return fetchInvite(code).then(({ members: total, online }) => {
      if (!total) return 0;
      const count = $('.prow__count', row);
      const live = $('.prow__live', row);
      if (count && live) whenVisible(row, () => {
        count.hidden = false;
        live.hidden = !online;
        animateNumber($('[data-members]', row), total);
        if (online) animateNumber($('[data-online]', row), online);
      });
      // Rangée des communautés de l'accueil : « rôle · N membres »
      const proof = $('.proof__count', row);
      if (proof) whenVisible(row, () => {
        proof.hidden = false;
        animateNumber($('[data-members]', proof), total);
      });
      // Carte d'aperçu au survol
      const card = $(`.pcard[data-code="${code}"] .pcard__count`);
      if (card) { $('b', card).textContent = fmt(total); card.hidden = false; }
      document.dispatchEvent(new CustomEvent('mv:counts', { detail: { code, members: total, online } }));
      return total;
    }).catch(() => 0); // Discord injoignable : on garde les valeurs affichées
  });

  // Somme des membres de toutes les communautés (sous la présentation et dans « À propos »)
  const totalEls = $$('.js-total');
  if (totalEls.length && invites.length) {
    Promise.all(invites).then(values => {
      const sum = values.reduce((a, b) => a + b, 0);
      if (!sum) return;
      totalEls.forEach(el => {
        el.closest('[hidden]')?.removeAttribute('hidden');
        const start = () => animateNumber(el, sum);
        if (!el.closest('.hero')) whenVisible(el, start);
        else if (root.classList.contains('is-ready')) start(); else setTimeout(start, 1600);
      });
    });
  }

  /* ---------- Projets : autres communautés sur demande ---------- */
  const plistMore = $('.js-plist-more');
  plistMore?.addEventListener('click', () => {
    const extra = $$('.plist__item--more');
    extra.forEach((el, i) => { el.style.setProperty('--d', i * 90); el.classList.add('is-shown'); });
    plistMore.closest('.plist__foot').remove();
    $('.prow', extra[0])?.focus({ preventScroll: true });
  });

  /* ---------- Projets : aperçu qui suit la souris ---------- */
  const preview = $('.js-ppreview');
  const pv = { x: 0, y: 0, s: 0, target: 0 };
  if (preview && finePointer && !reduced) {
    root.classList.add('has-preview');
    const strip = $('.ppreview__strip', preview);
    $$('.prow').forEach(row => {
      row.addEventListener('pointerenter', e => {
        if (lite()) return;
        if (pv.s < .05) { pv.x = e.clientX; pv.y = e.clientY; }
        pv.target = 1;
        strip.style.transform = `translateY(${-row.dataset.preview * 100}%)`;
        wake();
      });
      row.addEventListener('pointerleave', () => { pv.target = 0; wake(); });
    });
  }

  /* ---------- Formulaires (devis, candidature) ---------- */
  $$('.js-quote').forEach(form => {
    const status = $('.quote__status', form);
    const label = $('.quote__label', form);
    const labelText = label.textContent;
    const mailto = data => 'mailto:contact@mvriuus.fr?subject=' + encodeURIComponent(form.dataset.mailSubject || 'mvriuus.fr')
      + '&body=' + encodeURIComponent(Object.entries(data).filter(([k]) => !k.startsWith('_')).map(([k, v]) => `${k} : ${v}`).join('\n'));
    form.addEventListener('submit', async e => {
      e.preventDefault();
      status.textContent = '';
      if (!form.checkValidity()) {
        form.classList.add('was-validated');
        status.textContent = T.invalid;
        $(':invalid:not(fieldset)', form)?.focus();
        return;
      }
      if (form.elements._honey.value) return;
      const data = Object.fromEntries(new FormData(form));
      form.classList.add('is-sending');
      label.textContent = T.sending;
      try {
        const res = await fetch('https://formsubmit.co/ajax/contact@mvriuus.fr', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
          body: JSON.stringify(data),
        });
        const json = await res.json().catch(() => ({}));
        if (!res.ok || String(json.success) !== 'true') throw new Error(json.message || res.status);
        form.classList.add('is-done');
        $('.quote__done', form).hidden = false;
        form.scrollIntoView({ behavior: reduced ? 'auto' : 'smooth', block: 'center' });
      } catch (err) {
        status.innerHTML = `${T.failed} <a href="${mailto(data)}">contact@mvriuus.fr</a>.`;
      } finally {
        form.classList.remove('is-sending');
        label.textContent = labelText;
      }
    });
  });

  /* ---------- Modèles à copier (Conseils) ---------- */
  // Chaque <pre class="js-tpl-raw" data-name="…"> est un modèle (texte brut, seule source) : les puces
  // de choix en sont tirées, l'aperçu façon Discord aussi. Le nom tapé remplace les repères listés dans
  // data-placeholder (séparés par |) dans l'aperçu, la copie et le fichier ; les autres [repères] restent surlignés.
  $$('.js-tpl').forEach(tpl => {
    const raws = $$('.js-tpl-raw', tpl);
    const sources = raws.map(r => r.textContent.trim());
    const preview = $('.js-tpl-preview', tpl);
    const name = $('.js-tpl-name', tpl);
    const count = $('.js-tpl-count', tpl);
    const variants = $('.js-tpl-variants', tpl);
    const copyLabel = $('.js-tpl-copy-label', tpl);
    const copyText = copyLabel.textContent;
    const phs = (tpl.dataset.placeholder || '').split('|').filter(Boolean);
    let cur = 0;
    let view = 'preview';
    const esc = s => s.replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
    const text = () => {
      const v = name.value.trim();
      return v ? phs.reduce((s, ph) => s.split(ph).join(v), sources[cur]) : sources[cur];
    };
    const inline = s => esc(s)
      .replace(/\[([^\]\n]+)\](?!\()/g, '<mark>[$1]</mark>')
      .replace(/\*\*(.+?)\*\*/g, '<b>$1</b>')
      .replace(/\|\|(.+?)\|\|/g, '<span class="tpl__spoiler">$1</span>')
      .replace(/\[([^\]]+)\]\((https:\/\/[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
      .replace(/(^|[\s(])([#@])([\p{L}\d-]+)/gu, '$1<span class="tpl__chan">$2$3</span>');
    const line = l => {
      if (!l.trim()) return '<div class="tpl__gap"></div>';
      let m;
      if ((m = l.match(/^(#{1,3}) (.*)$/))) return `<p class="tpl__h${m[1].length}">${inline(m[2])}</p>`;
      if ((m = l.match(/^-# (.*)$/))) return `<p class="tpl__sub">${inline(m[1])}</p>`;
      if ((m = l.match(/^> (.*)$/))) return `<p class="tpl__quote">${inline(m[1])}</p>`;
      if ((m = l.match(/^[-*] (.*)$/))) return `<p class="tpl__li">${inline(m[1])}</p>`;
      if ((m = l.match(/^(\d+)\. (.*)$/))) return `<p class="tpl__li tpl__li--num" data-n="${m[1]}.">${inline(m[2])}</p>`;
      return `<p>${inline(l)}</p>`;
    };
    const render = () => {
      const t = text();
      preview.innerHTML = t.split('\n').map(line).join('');
      raws[cur].textContent = t;
      const n = [...t].length;
      count.textContent = (n > 2000 ? tpl.dataset.over : tpl.dataset.count).replace('{n}', fmt(n));
      count.classList.toggle('is-over', n > 2000);
    };
    const show = () => {
      $$('.tpl__tab', tpl).forEach(b => {
        const on = b.dataset.view === view;
        b.classList.toggle('is-active', on);
        b.setAttribute('aria-selected', on);
      });
      preview.hidden = view !== 'preview';
      raws.forEach((r, i) => { r.hidden = view !== 'raw' || i !== cur; });
    };
    const pick = i => {
      raws[cur].textContent = sources[cur];
      cur = i;
      $$('.tpl__variant', tpl).forEach((b, j) => { b.classList.toggle('is-active', j === i); b.setAttribute('aria-pressed', j === i); });
      render();
      show();
    };
    if (variants && raws.length > 1) {
      raws.forEach((r, i) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = 'tpl__variant';
        b.textContent = r.dataset.name;
        b.addEventListener('click', () => pick(i));
        variants.append(b);
      });
    } else if (variants) variants.hidden = true;
    $$('.tpl__tab', tpl).forEach(b => b.addEventListener('click', () => { view = b.dataset.view; show(); }));
    name.addEventListener('input', render);
    let t;
    $('.js-tpl-copy', tpl).addEventListener('click', async () => {
      try { await navigator.clipboard.writeText(text()); } catch (e) { view = 'raw'; show(); getSelection().selectAllChildren(raws[cur]); return; }
      copyLabel.textContent = tpl.dataset.copied;
      clearTimeout(t);
      t = setTimeout(() => { copyLabel.textContent = copyText; }, 2600);
    });
    $('.js-tpl-download', tpl).addEventListener('click', () => {
      const a = document.createElement('a');
      a.href = URL.createObjectURL(new Blob([text() + '\n'], { type: 'text/plain;charset=utf-8' }));
      a.download = `${raws[cur].dataset.file || tpl.dataset.file}.txt`;
      document.body.append(a);
      a.click();
      a.parentNode.removeChild(a);
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    });
    $$('.tpl__bar, .tpl__foot', tpl).forEach(el => { el.hidden = false; });
    // Pas de nom à remplacer dans ces modèles (annonces d'événement…) : le champ ne sert à rien
    if (!sources.some(s => phs.some(ph => s.includes(ph)))) name.closest('.field').hidden = true;
    tpl.classList.add('is-ready');
    pick(0);
  });

  /* ---------- Test « Quel bot Arvenis ? » (article des bots) ---------- */
  // Chaque réponse donne des points aux bots (data-pts="manage:3,warden:1") ; le premier est recommandé,
  // le deuxième aussi s'il a au moins 2 points. Photo et étiquettes reprises des fiches de l'article.
  const bq = $('.js-bquiz');
  if (bq) {
    const qs = $$('.bquiz__q', bq);
    const result = $('.js-bquiz-result', bq);
    const stepEl = $('.js-bquiz-step', bq);
    const bar = $('.js-bquiz-bar', bq);
    const back = $('.js-bquiz-back', bq);
    const picks = new Array(qs.length).fill('');
    const ORDER = ['manage', 'warden', 'echo', 'hiboursier']; // départage des égalités
    const go = n => {
      qs.forEach((q, i) => q.classList.toggle('is-active', i === n));
      result.hidden = n < qs.length;
      stepEl.textContent = n < qs.length ? bq.dataset.step.replace('{n}', n + 1).replace('{t}', qs.length) : bq.dataset.done;
      bar.style.width = `${(n / qs.length) * 100}%`;
      back.hidden = n === 0;
      back.onclick = () => go(n - 1);
      if (n < qs.length && bq.contains(document.activeElement)) $('.diag__a', qs[n]).focus({ preventScroll: true });
    };
    const showResult = () => {
      const score = {};
      picks.join(',').split(',').filter(Boolean).forEach(x => {
        const [k, v] = x.split(':');
        score[k] = (score[k] || 0) + +v;
      });
      const ranked = ORDER.filter(k => score[k] > 0).sort((a, b) => score[b] - score[a]);
      const chosen = ranked.slice(0, 1).concat(ranked.slice(1, 2).filter(k => score[k] >= 2));
      if (!chosen.length) chosen.push('manage');
      const list = $('.js-bquiz-picks', bq);
      list.innerHTML = '';
      chosen.forEach((k, i) => {
        const card = $(`.bot-card[data-bot="${k}"]`);
        const av = card && $('.js-bot-avatar', card);
        const a = document.createElement('a');
        a.className = 'bquiz__pick' + (i ? '' : ' is-main');
        a.href = card && card.id ? `#${card.id}` : '#';
        const img = document.createElement('img');
        img.src = av ? av.currentSrc || av.src : '';
        img.alt = '';
        img.width = img.height = 56;
        img.onerror = () => { if (av && av.dataset.fallback) img.src = av.dataset.fallback; };
        const body = document.createElement('span');
        body.className = 'bquiz__body';
        const label = document.createElement('small');
        label.textContent = i ? bq.dataset.extra : bq.dataset.main;
        const name = document.createElement('b');
        name.textContent = card ? $('h2', card).firstChild.textContent.trim() : k;
        const why = document.createElement('span');
        why.className = 'bquiz__why';
        why.textContent = $(`.js-bquiz-bots [data-bot="${k}"]`, bq).textContent;
        const see = document.createElement('span');
        see.className = 'bquiz__see';
        see.textContent = bq.dataset.see;
        body.append(label, name, why, see);
        a.append(img, body);
        list.append(a);
      });
      go(qs.length);
    };
    qs.forEach((q, i) => {
      $$('.diag__a', q).forEach(btn => btn.addEventListener('click', () => {
        picks[i] = btn.dataset.pts;
        $$('.diag__a', q).forEach(b => b.classList.toggle('is-picked', b === btn));
        setTimeout(() => (i < qs.length - 1 ? go(i + 1) : showResult()), reduced ? 0 : 220);
      }));
    });
    $('.js-bquiz-restart', bq).addEventListener('click', () => {
      picks.fill('');
      $$('.diag__a', bq).forEach(b => b.classList.remove('is-picked'));
      go(0);
    });
  }

  /* ---------- Calculateur d'activité (Conseils) ---------- */
  // Messages par jour pour 100 membres, ajusté à la taille (les grands serveurs ont naturellement
  // une moyenne plus basse), puis 4 niveaux. Textes et conseils de chaque niveau : .js-calc-data.
  const calc = $('.js-calc');
  if (calc) {
    const field = n => $(`input[name="${n}"]`, calc);
    const nf = new Intl.NumberFormat(T.locale, { maximumFractionDigits: 1 });
    const pf = new Intl.NumberFormat(T.locale, { style: 'percent', maximumFractionDigits: 1 });
    const levels = $$('.js-calc-data > div', calc);
    const act = $('.js-calc-data [data-active]', calc);
    const typoFr = s => (LANG === 'fr' ? s.replace(/ ([:;?!])/g, ' $1') : s);
    const update = () => {
      const members = Math.floor(+field('members').value);
      const messages = +field('messages').value;
      const ok = members >= 1 && field('messages').value.trim() !== '' && messages >= 0;
      $('.js-calc-out', calc).hidden = !ok;
      $('.js-calc-empty', calc).hidden = ok;
      if (!ok) return;
      const ratio = (messages / members) * 100;
      const adjusted = ratio / (members < 1000 ? 1 : members < 10000 ? 0.6 : 0.35);
      const level = adjusted < 2 ? 0 : adjusted < 8 ? 1 : adjusted < 25 ? 2 : 3;
      $('.js-calc-ratio', calc).textContent = nf.format(ratio);
      $$('.calc__meter span', calc).forEach((s, i) => s.classList.toggle('is-on', i === level));
      $('.js-calc-verdict', calc).textContent = typoFr(levels[level].dataset.verdict);
      const tips = $('.js-calc-tips', calc);
      tips.innerHTML = levels[level].innerHTML;
      const activeEl = $('.js-calc-active', calc);
      const writers = Math.min(members, Math.floor(+field('writers').value || 0));
      activeEl.hidden = writers < 1;
      if (writers >= 1) {
        const share = writers / members;
        activeEl.textContent = typoFr(act.dataset.active.replace('{p}', pf.format(share)).replace('{m}', nf.format(messages / writers)));
        if (share < 0.05) {
          const p = document.createElement('p');
          p.textContent = act.dataset.lurkers;
          tips.prepend(p);
        }
      }
    };
    $$('input', calc).forEach(i => i.addEventListener('input', update));
    update();
  }

  /* ---------- Avant / après (page Services) ---------- */
  // Le curseur (input range, accessible au clavier) règle --pos : la partie « après » est découpée à partir de là.
  $$('.js-ba').forEach(ba => {
    const frame = $('.js-ba-frame', ba);
    const range = $('.js-ba-range', ba);
    const set = v => frame.style.setProperty('--pos', `${v}%`);
    let touched = false;
    range.addEventListener('input', () => { touched = true; set(range.value); });
    set(range.value);
    // Un petit aller-retour à la première apparition montre que le curseur se déplace
    if (reduced || !('IntersectionObserver' in window)) return;
    const io = new IntersectionObserver(([e]) => {
      if (!e.isIntersecting) return;
      io.disconnect();
      let t0 = 0;
      const step = now => {
        if (touched) return;
        t0 = t0 || now;
        const k = Math.min(1, (now - t0) / 2200);
        const v = 50 + Math.sin(k * Math.PI * 2) * 26 * (1 - k * 0.6) * (k < 1 ? 1 : 0);
        range.value = v;
        set(v);
        if (k < 1) requestAnimationFrame(step);
      };
      setTimeout(() => requestAnimationFrame(step), 600);
    }, { threshold: 0.5 });
    io.observe(frame);
  });

  /* ---------- Copier l'adresse e-mail ---------- */
  $$('.js-copy').forEach(btn => {
    const status = $('.copy__status', btn);
    let t;
    btn.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(btn.dataset.copy);
        status.textContent = T.copied;
      } catch (e) {
        window.location.href = 'mailto:' + btn.dataset.copy;
        return;
      }
      btn.classList.add('is-copied');
      clearTimeout(t);
      t = setTimeout(() => { btn.classList.remove('is-copied'); status.textContent = ''; }, 2200);
    });
  });

  /* ---------- Articles : partage ---------- */
  const shareBtn = $('.js-share');
  if (shareBtn && navigator.share) {
    shareBtn.hidden = false;
    shareBtn.addEventListener('click', () => {
      navigator.share({ title: shareBtn.dataset.title, url: shareBtn.dataset.url }).catch(() => {});
    });
  }
  $$('.js-share-copy').forEach(btn => {
    const label = $('.js-share-label', btn);
    const text = label.textContent;
    let t;
    btn.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(btn.dataset.url);
      } catch (e) {
        window.prompt(text, btn.dataset.url);
        return;
      }
      label.textContent = T.linkCopied;
      btn.classList.add('is-copied');
      clearTimeout(t);
      t = setTimeout(() => { btn.classList.remove('is-copied'); label.textContent = text; }, 2200);
    });
  });

  /* ---------- Articles : sommaire (partie en cours de lecture) ---------- */
  const toc = $('.js-toc');
  if (toc && 'IntersectionObserver' in window) {
    const tocLinks = $$('a', toc);
    const heads = tocLinks.map(a => document.getElementById(decodeURIComponent(a.hash.slice(1))));
    const setToc = i => tocLinks.forEach((a, k) => a.classList.toggle('is-active', k === i));
    // Partie en cours : le dernier intertitre passé au-dessus du tiers haut de l'écran.
    // Recalculé seulement quand un intertitre franchit cette ligne.
    const io = new IntersectionObserver(() => {
      const line = innerHeight * .34;
      let current = -1;
      heads.forEach((h, i) => { if (h && h.getBoundingClientRect().top < line) current = i; });
      setToc(current);
    }, { rootMargin: '0px 0px -66% 0px' });
    heads.forEach(h => h && io.observe(h));
  }

  /* ---------- Bots Arvenis : photos et bannières à jour ---------- */
  const botCards = $$('[data-bot]');
  if (botCards.length) {
    fetch('https://api.arvenis.fr/profiles')
      .then(r => (r.ok ? r.json() : null))
      .then(data => {
        if (!data || !data.bots) return;
        botCards.forEach(card => {
          const bot = data.bots[card.dataset.bot];
          if (!bot) return;
          const base = url => (url || '').split('?')[0];
          const av = $('.js-bot-avatar', card);
          if (av && bot.avatar && base(av.src) !== base(bot.avatar)) {
            av.onerror = () => { av.onerror = null; av.src = av.dataset.fallback; };
            av.src = base(bot.avatar) + '?size=128';
          }
          const banner = $('.js-bot-banner', card);
          if (banner && bot.banner && base(banner.src) !== base(bot.banner)) banner.src = bot.banner;
        });
      })
      .catch(() => {});
  }

  /* ---------- Avis : salon Discord, un avis à la fois ---------- */
  const dchan = $('.js-dchan');
  if (dchan) {
    const msgs = $$('.dmsg', dchan);
    const tabs = $$('[role="tab"]', dchan);
    const typing = $('.dchan__typing', dchan);
    const typingName = $('.js-dtyping', dchan);
    const num = $('.js-dchan-num', dchan);
    const pauseBtn = $('.js-dchan-pause', dchan);
    let current = -1;
    let run = 0;
    // Temps de lecture de chaque avis : environ 4 mots par seconde, entre 6 et 18 s
    tabs.forEach((tab, i) => {
      const words = $('.dmsg__text', msgs[i]).textContent.trim().split(/\s+/).length;
      tab.style.setProperty('--dur', `${clamp(3 + words / 4, 6, 18).toFixed(1)}s`);
    });
    // L'avis arrive après « … est en train d'écrire », comme sur Discord
    const show = async (i, focus = false) => {
      i = (i + msgs.length) % msgs.length;
      if (i === current) return;
      const first = current < 0;
      current = i;
      const id = ++run;
      tabs.forEach((tab, j) => {
        tab.setAttribute('aria-selected', String(j === i));
        tab.tabIndex = j === i ? 0 : -1;
      });
      if (focus) tabs[i].focus();
      num.textContent = i + 1;
      msgs.forEach(m => m.classList.remove('is-in'));
      if (!reduced) {
        dchan.classList.add('is-typing');
        typingName.textContent = `${msgs[i].dataset.name} ${T.typing}`;
        typing.classList.add('is-on');
        await wait(first ? 900 : 650);
        if (id !== run) return;
        typing.classList.remove('is-on');
      }
      dchan.classList.remove('is-typing');
      msgs[i].classList.add('is-in');
    };
    const setPaused = paused => {
      dchan.classList.toggle('is-paused', paused);
      pauseBtn.setAttribute('aria-label', paused ? T.reviewsPlay : T.reviewsPause);
    };
    // Choisir un avis met le défilement en pause (le bouton le relance)
    const choose = (i, focus) => { setPaused(true); show(i, focus); };

    // Défilement automatique : la barre de l'avis affiché sert de minuteur. Elle s'arrête
    // au survol, quand le salon a le focus ou quand il sort de l'écran.
    whenVisible(dchan, () => {
      show(0);
      if (!reduced) dchan.classList.add('is-live');
    });
    dchan.addEventListener('animationend', e => { if (e.animationName === 'dchan-progress') show(current + 1); });
    if (finePointer) {
      dchan.addEventListener('mouseenter', () => dchan.classList.add('is-hold'));
      dchan.addEventListener('mouseleave', () => dchan.classList.remove('is-hold'));
    }
    // (au clavier seulement, et pas sur le bouton pause, qui doit pouvoir relancer)
    dchan.addEventListener('focusin', e => {
      if (e.target !== pauseBtn && e.target.matches(':focus-visible')) dchan.classList.add('is-hold');
    });
    dchan.addEventListener('focusout', e => { if (!dchan.contains(e.relatedTarget)) dchan.classList.remove('is-hold'); });
    if ('IntersectionObserver' in window) {
      new IntersectionObserver(([e]) => dchan.classList.toggle('is-off', !e.isIntersecting)).observe(dchan);
    }

    pauseBtn.addEventListener('click', () => {
      const paused = !dchan.classList.contains('is-paused');
      setPaused(paused);
      if (!paused) dchan.classList.remove('is-hold');
    });
    $('.js-dchan-prev', dchan).addEventListener('click', () => choose(current - 1));
    $('.js-dchan-next', dchan).addEventListener('click', () => choose(current + 1));
    tabs.forEach((tab, i) => tab.addEventListener('click', () => choose(i)));
    // Clavier : flèches, Début et Fin dans la liste des clients
    $('[role="tablist"]', dchan).addEventListener('keydown', e => {
      const to = { ArrowRight: current + 1, ArrowDown: current + 1, ArrowLeft: current - 1, ArrowUp: current - 1, Home: 0, End: msgs.length - 1 }[e.key];
      if (to === undefined) return;
      e.preventDefault();
      choose(to, true);
    });
    // Mobile : glisser le doigt sur l'avis pour passer au suivant ou au précédent
    const stage = $('.dchan__stage', dchan);
    let startX = null;
    let startY = 0;
    stage.addEventListener('pointerdown', e => { if (e.pointerType !== 'mouse') { startX = e.clientX; startY = e.clientY; } });
    stage.addEventListener('pointercancel', () => { startX = null; });
    stage.addEventListener('pointerup', e => {
      if (startX === null) return;
      const dx = e.clientX - startX;
      const dy = e.clientY - startY;
      startX = null;
      if (Math.abs(dx) > 45 && Math.abs(dx) > Math.abs(dy) * 1.5) choose(current + (dx < 0 ? 1 : -1));
    });
  }

  /* ---------- Diagnostic express ---------- */
  const DIAG_KEY = 'mv-diag'; // résultat gardé le temps d'aller sur la page Contact
  const diag = $('.js-diag');
  if (diag) {
    const qs = $$('.diag__q', diag);
    const result = $('.js-diag-result', diag);
    const panels = [...qs, result];
    const stepEl = $('.js-diag-step', diag);
    const bar = $('.js-diag-bar', diag);
    const back = $('.js-diag-back', diag);
    const ring = $('.js-diag-ring', diag);
    const answers = new Array(qs.length).fill(0);
    let cur = 0;
    let summary = null;

    const go = (n, dir = 1) => {
      const from = panels[cur];
      const to = panels[n];
      from.style.setProperty('--from', `${-40 * dir}px`);
      from.classList.remove('is-active');
      to.hidden = false;
      to.style.setProperty('--from', `${40 * dir}px`);
      void to.offsetWidth; // point de départ de l'animation
      to.classList.add('is-active');
      cur = n;
      const done = n === qs.length;
      stepEl.textContent = done ? T.diagDone : `Question ${n + 1} / ${qs.length}`;
      bar.style.width = `${(done ? 1 : n / qs.length) * 100}%`;
      back.hidden = n === 0 || done;
      if (!done && diag.contains(document.activeElement)) $('.diag__a', to).focus({ preventScroll: true });
    };

    const showResult = () => {
      const score = Math.round(answers.reduce((a, b) => a + b, 0) / (qs.length * 2) * 100);
      const verdict = $$('.diag__verdicts li', diag).find(li => score >= +li.dataset.min);
      $('.js-diag-title', diag).textContent = verdict.dataset.title;
      $('.js-diag-text', diag).textContent = verdict.dataset.text;
      // Les 3 points les plus faibles deviennent des conseils
      const weak = qs.map((q, i) => ({ q, s: answers[i] })).filter(x => x.s < 2).sort((a, b) => a.s - b.s).slice(0, 3);
      const list = $('.js-diag-tips', diag);
      list.innerHTML = '';
      const items = weak.length ? weak.map(x => [x.q.dataset.label, x.q.dataset.tip]) : [[null, $('.diag__perfect', diag).textContent]];
      items.forEach(([label, tip]) => {
        const li = document.createElement('li');
        if (label) {
          const b = document.createElement('b');
          b.textContent = label + T.colon;
          li.append(b);
        }
        li.append(tip);
        list.append(li);
      });
      go(qs.length);
      ring.style.stroke = score >= 80 ? 'var(--text)' : score >= 50 ? '#a6a6a6' : '#6e6e6e';
      requestAnimationFrame(() => { ring.style.strokeDashoffset = 327 * (1 - score / 100); });
      animateNumber($('.js-diag-score', diag), score);
      // Le plan par e-mail reprend tous les points faibles, du plus urgent au moins urgent
      const todo = answers.map((s, i) => ({ s, i })).filter(x => x.s < 2).sort((a, b) => a.s - b.s).map(x => x.i);
      summary = { score, weak: weak.map(x => x.q.dataset.label), todo, title: verdict.dataset.title };
      resetMail();
    };

    // « Recevez votre plan d'action par e-mail » : FormSubmit m'envoie la demande (score, points faibles)
    // et répond au visiteur avec le plan (_autoresponse, envoyé à l'adresse du champ « email »)
    const mail = $('.js-diag-mail', diag);
    const mailStatus = mail && $('.js-diag-mail-status', mail);
    const mailLabel = mail && $('.js-diag-mail-label', mail);
    const mailText = mailLabel && mailLabel.textContent;
    function resetMail() {
      if (!mail) return;
      mail.classList.remove('is-done', 'was-validated');
      mailStatus.textContent = '';
    }
    const planText = s => {
      const P = T.plan;
      const items = s.todo.length
        ? s.todo.map(i => [qs[i].dataset.label, P.steps[i], P.links[i]])
        : [P.growth];
      return [
        P.head(s.score, s.title), '', P.intro(s.todo.length), '',
        ...items.flatMap(([label, steps, slug], n) => [
          `${n + 1}. ${label}`, ...steps.map(x => `- ${x}`), `${P.read} : ${P.base}${slug}/`, '',
        ]),
        P.outro, '', P.sign,
      ].join('\n').replace(/ : /g, LANG === 'fr' ? ' : ' : ': ');
    };
    if (mail) {
      mail.addEventListener('submit', async e => {
        e.preventDefault();
        if (!summary || mail.classList.contains('is-sending')) return;
        mailStatus.textContent = '';
        const input = mail.elements.email;
        input.value = input.value.trim();
        if (!mail.checkValidity()) {
          mail.classList.add('was-validated');
          mailStatus.textContent = T.plan.invalid;
          input.focus();
          return;
        }
        if (mail.elements._honey.value) return;
        const data = {
          email: input.value,
          _subject: T.plan.subject(summary.score),
          _template: 'table',
          _captcha: 'false',
          _autoresponse: planText(summary),
          Source: 'Diagnostic express',
          Score: `${summary.score}/100`,
          'À améliorer': summary.weak.length ? summary.todo.map(i => qs[i].dataset.label).join(', ') : 'Rien, serveur au top',
        };
        mail.classList.add('is-sending');
        mailLabel.textContent = T.sending;
        try {
          const res = await fetch('https://formsubmit.co/ajax/contact@mvriuus.fr', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
            body: JSON.stringify(data),
          });
          const json = await res.json().catch(() => ({}));
          if (!res.ok || String(json.success) !== 'true') throw new Error(json.message || res.status);
          mail.classList.add('is-done');
          mailStatus.textContent = T.plan.done;
        } catch (err) {
          const body = encodeURIComponent(planText(summary));
          mailStatus.innerHTML = `${T.failed} <a href="mailto:contact@mvriuus.fr?subject=${encodeURIComponent(data._subject)}&body=${body}">contact@mvriuus.fr</a>.`;
        } finally {
          mail.classList.remove('is-sending');
          mailLabel.textContent = mailText;
        }
      });
    }

    qs.forEach((q, i) => {
      $$('.diag__a', q).forEach(btn => btn.addEventListener('click', () => {
        answers[i] = +btn.dataset.score;
        $$('.diag__a', q).forEach(b => b.classList.toggle('is-picked', b === btn));
        setTimeout(() => (i < qs.length - 1 ? go(i + 1) : showResult()), reduced ? 0 : 280);
      }));
    });
    // Raccourcis clavier A / B / C
    diag.addEventListener('keydown', e => {
      const idx = 'abc'.indexOf(e.key.toLowerCase());
      if (idx < 0 || cur >= qs.length || e.target.matches('input, textarea')) return;
      $$('.diag__a', qs[cur])[idx]?.click();
    });
    back.addEventListener('click', () => go(cur - 1, -1));
    $('.js-diag-restart', diag).addEventListener('click', () => {
      answers.fill(0);
      $$('.diag__a', diag).forEach(b => b.classList.remove('is-picked'));
      ring.style.strokeDashoffset = 327;
      summary = null;
      resetMail();
      go(0, -1);
    });

    // « Partager mon score » : lien vers une page dont l'aperçu (Discord, X…) affiche le score
    const shareBtn = $('.js-diag-share', diag);
    const shareLabel = $('.js-diag-share-label', diag);
    const shareText = shareLabel.textContent;
    let shareT;
    shareBtn.addEventListener('click', async () => {
      if (!summary) return;
      const { text, url } = T.diagShare(summary.score);
      if (navigator.share) {
        try { await navigator.share({ text, url }); return; } catch (e) { if (e.name === 'AbortError') return; }
      }
      try {
        await navigator.clipboard.writeText(`${text} ${url}`);
      } catch (e) {
        window.prompt(shareText, url);
        return;
      }
      shareLabel.textContent = T.shareCopied;
      shareBtn.classList.add('is-copied');
      clearTimeout(shareT);
      shareT = setTimeout(() => { shareLabel.textContent = shareText; shareBtn.classList.remove('is-copied'); }, 2600);
    });

    // « Améliorer mon serveur » : le résultat est gardé pour pré-remplir le devis de la page Contact
    $('.js-diag-cta', diag).addEventListener('click', () => {
      if (!summary) return;
      try { sessionStorage.setItem(DIAG_KEY, JSON.stringify(summary)); } catch (e) { /* stockage indisponible */ }
    });
  }

  /* ---------- Devis pré-rempli avec le résultat du diagnostic ---------- */
  const quoteForm = $('#contact .js-quote');
  if (quoteForm) {
    let summary = null;
    try { summary = JSON.parse(sessionStorage.getItem(DIAG_KEY) || 'null'); sessionStorage.removeItem(DIAG_KEY); } catch (e) { /* stockage indisponible */ }
    if (summary && typeof summary.score === 'number' && Array.isArray(summary.weak)) {
      const form = quoteForm;
      let hidden = form.elements.Diagnostic;
      if (!hidden) {
        hidden = document.createElement('input');
        hidden.type = 'hidden';
        hidden.name = 'Diagnostic';
        form.prepend(hidden);
      }
      hidden.value = `${summary.score}/100` + (summary.weak.length ? ` — à améliorer : ${summary.weak.join(', ')}` : '');
      if (!$('input[name="Projet"]:checked', form)) {
        const value = summary.score < 50 ? 'Restructuration' : 'Gestion & modération';
        const chip = $$('input[name="Projet"]', form).find(r => r.value === value);
        if (chip) chip.checked = true;
      }
      const msg = form.elements.Message;
      if (msg && !msg.value.trim()) msg.value = T.diagMessage(summary.score, summary.weak);
    }
  }

  /* ---------- Anatomie d'un serveur (page Services) ---------- */
  // La note qui passe au milieu de l'écran allume ses salons dans le serveur, qui reste affiché à côté
  const anatomy = $('.js-anatomy');
  if (anatomy && 'IntersectionObserver' in window) {
    const steps = $$('.anatomy__step', anatomy);
    const chans = $$('.anatomy__ch', anatomy);
    const light = n => {
      anatomy.classList.add('is-live');
      steps.forEach(st => st.classList.toggle('is-current', st.dataset.step === n));
      chans.forEach(ch => ch.classList.toggle('is-lit', ch.dataset.step === n));
    };
    const io = new IntersectionObserver(entries => entries.forEach(e => { if (e.isIntersecting) light(e.target.dataset.step); }),
      { rootMargin: '-45% 0px -45% 0px' });
    steps.forEach(st => {
      io.observe(st);
      st.addEventListener('pointerenter', () => light(st.dataset.step));
    });
  }

  /* ---------- Statut Discord (heure de Paris) ---------- */
  const statusEls = $$('.js-status');
  if (statusEls.length) {
    const LABELS = {
      fr: { online: 'En ligne', idle: 'Inactif', offline: 'Hors ligne' },
      en: { online: 'Online', idle: 'Idle', offline: 'Offline' },
    }[LANG];
    const parisHour = new Intl.DateTimeFormat('fr-FR', { timeZone: 'Europe/Paris', hour: 'numeric', hourCycle: 'h23' });
    const update = () => {
      const h = +parisHour.formatToParts(new Date()).find(part => part.type === 'hour').value;
      // En ligne de 8 h à 19 h, inactif de 19 h à 1 h, hors ligne de 1 h à 8 h
      const state = h >= 8 && h < 19 ? 'online' : h >= 19 || h < 1 ? 'idle' : 'offline';
      statusEls.forEach(el => {
        el.hidden = false;
        el.dataset.state = state;
        el.title = LABELS[state];
      });
    };
    update();
    setInterval(update, 60 * 1000);
  }

  /* ---------- Annonce de recrutement ---------- */
  const reacts = $$('.js-react');
  if (reacts.length) {
    whenVisible(reacts[0].closest('.recruit'), () => {
      reacts.forEach((el, i) => setTimeout(() => animateNumber(el, +el.dataset.to), reduced ? 0 : 600 + i * 250));
    });
  }

  /* ---------- Bouton flottant (mobile) ---------- */
  const fab = $('.js-fab');
  // Caché tant que la présentation (ou l'en-tête de la page) est à l'écran, et sur le formulaire de contact
  const fabWatch = [$('.hero') || $('main header'), $('#contact')].filter(Boolean);
  if (fab && fabWatch.length && 'IntersectionObserver' in window) {
    const seen = new Map();
    const update = () => {
      const show = fabWatch.every(el => !seen.get(el));
      fab.classList.toggle('is-visible', show);
      fab.toggleAttribute('inert', !show);
    };
    const io = new IntersectionObserver(entries => {
      entries.forEach(e => seen.set(e.target, e.isIntersecting));
      update();
    });
    fabWatch.forEach(el => io.observe(el));
  }

  /* ---------- FAQ ---------- */
  const faqItems = $$('.faq__item');
  faqItems.forEach(item => {
    const btn = $('.faq__q', item);
    btn.addEventListener('click', () => {
      const open = !item.classList.contains('is-open');
      // Une seule réponse ouverte à la fois
      faqItems.forEach(other => {
        other.classList.toggle('is-open', other === item && open);
        $('.faq__q', other).setAttribute('aria-expanded', String(other === item && open));
      });
    });
  });

  // Questions supplémentaires affichées sur demande
  const faqMore = $('.js-faq-more');
  faqMore?.addEventListener('click', () => {
    const extra = $$('.faq__item--more');
    extra.forEach((el, i) => { el.style.setProperty('--d', i * 70); el.classList.add('is-shown'); });
    faqMore.remove();
    $('.faq__q', extra[0])?.focus({ preventScroll: true });
  });

  /* ---------- Bandeau défilant ---------- */
  // Animé par le navigateur (Web Animations) : il reste fluide même quand la page est occupée.
  // Le défilement de la page ne fait que changer sa vitesse et son sens (boucle plus bas).
  const marquee = $('.js-marquee');
  const marqueeWrap = marquee?.closest('.marquee-wrap');
  let mqAnim = null;
  let mqRate = 1;
  let mqDir = 1;
  let buildMarquee = () => {};
  if (marquee && !reduced && marquee.animate) {
    const n = marquee.children.length;
    marquee.innerHTML += marquee.innerHTML;
    buildMarquee = () => {
      const period = marquee.children[n].offsetLeft - marquee.children[0].offsetLeft;
      if (!period) return;
      const duration = period / 33 * 1000; // 33 px par seconde au repos
      const progress = mqAnim ? (mqAnim.currentTime % mqAnim.effect.getTiming().duration) / mqAnim.effect.getTiming().duration : 0;
      mqAnim?.cancel();
      mqAnim = marquee.animate([{ transform: 'translate3d(0, 0, 0)' }, { transform: `translate3d(${-period}px, 0, 0)` }], { duration, iterations: Infinity });
      // Très loin dans la boucle : le bandeau peut repartir en arrière (défilement vers le haut) sans jamais s'arrêter
      mqAnim.currentTime = duration * (1000 + progress);
      mqAnim.playbackRate = mqRate;
      if (marqueeWrap?.classList.contains('is-off')) mqAnim.pause();
    };
    buildMarquee();
  }

  /* ---------- Navigation ---------- */
  const nav = $('#nav');
  const navLinks = $$('.nav__links a');
  const indicator = $('.nav__indicator');
  const navSections = navLinks.map(a => { const h = a.getAttribute('href'); return h.startsWith('#') ? $(h) : null; });
  let activeLink = null;
  function setActive(link) {
    if (link === activeLink) return;
    activeLink = link;
    navLinks.forEach(a => a.classList.toggle('is-active', a === link));
    if (!indicator) return;
    if (!link) { indicator.style.opacity = 0; return; }
    indicator.style.opacity = 1;
    indicator.style.width = link.offsetWidth - 28 + 'px';
    indicator.style.transform = `translateX(${link.offsetLeft + 14}px)`;
  }

  const burger = $('.burger');
  const menu = $('#menu');
  const toggleMenu = open => {
    root.classList.toggle('menu-open', open);
    burger.setAttribute('aria-expanded', String(open));
    burger.setAttribute('aria-label', open ? T.menuClose : T.menuOpen);
    menu.setAttribute('aria-hidden', String(!open));
    if (open) nav.classList.remove('is-hidden');
  };
  // Les pages sans menu (page « Liens ») n'ont ni burger ni navigation
  if (burger && menu) {
    burger.addEventListener('click', () => toggleMenu(!root.classList.contains('menu-open')));
    $$('a', menu).forEach(a => a.addEventListener('click', () => toggleMenu(false)));
    addEventListener('keydown', e => { if (e.key === 'Escape') toggleMenu(false); });
  }

  /* ---------- Effets au pointeur ---------- */
  // Les mouvements de la souris sont seulement notés ici : la boucle d'animation (plus bas) applique
  // les changements une fois par image, et se met au repos dès que tout est immobile.
  const hero = $('.hero');
  const mock = $('.mock');
  const chips = $$('.chip');
  const spot = $('.hero__spot');
  const ptr = { x: -200, y: -200, hx: 0, hy: 0, cx: 0, cy: 0, heroX: null, heroY: null };
  let spotlightNext = null;

  if (finePointer && !reduced) {
    addEventListener('pointermove', e => {
      ptr.x = e.clientX;
      ptr.y = e.clientY;
      if (pv.target || pv.s > .001) wake();
    }, { passive: true });

    hero?.addEventListener('pointermove', e => {
      if (lite()) return;
      ptr.heroX = e.clientX;
      ptr.heroY = e.clientY;
      wake();
    }, { passive: true });
    hero?.addEventListener('pointerleave', () => { ptr.hx = 0; ptr.hy = 0; wake(); });

    $$('.spotlight').forEach(el => el.addEventListener('pointermove', e => {
      if (lite()) return;
      spotlightNext = { el, x: e.clientX, y: e.clientY };
      wake();
    }, { passive: true }));

    $$('.magnetic').forEach(el => {
      el.addEventListener('pointermove', e => {
        const r = el.getBoundingClientRect();
        const x = e.clientX - r.left - r.width / 2;
        const y = e.clientY - r.top - r.height / 2;
        el.style.transform = `translate(${x * .22}px, ${y * .32}px)`;
      });
      el.addEventListener('pointerleave', () => { el.style.transform = ''; });
    });
  }

  // Passage en mode allégé en cours de visite : on remet les effets au pointeur au repos
  function enableLite() {
    root.classList.add('lite');
    mock?.style.removeProperty('transform');
    chips.forEach(c => { c.style.transform = ''; });
    pv.target = 0;
    pv.s = 0;
  }

  /* ---------- Maquette Discord animée ---------- */
  const chat = $('.js-chat');
  const members = $('.js-members');
  const membersRaw = $('.js-members-raw');
  const now = new Date();
  const hhmm = `${pad2(now.getHours())}:${pad2(now.getMinutes())}`;
  // Conversation du salon #discussion du Café Français
  const NEWCOMERS = [['Lina', 330], ['Yanis', 200], ['Chloé', 290], ['Rayan', 140]];
  const SEED = [
    { name: 'Inès', h: 280, text: 'Bonne soirée à tous ☕' },
    { name: 'Tom', h: 200, text: 'Qui est chaud pour un vocal ce soir ? 🎧', react: '🎧 4' },
  ];
  const SCRIPT = [
    n => ({ name: n[0], h: n[1], join: true, text: "Coucou, je viens d'arriver sur le serveur ! 🥐", react: '👋 9' }),
    n => ({ name: 'Hugo', h: 160, text: `Bienvenue <b>@${n[0]}</b> ! Installe-toi, le café est servi ☕` }),
    () => ({ me: true, name: 'Mvrius', tag: 'GÉRANT', text: 'Nouveau concours ce soir à 21h, tous les détails dans <b>#🎁 | concours</b> !' }),
    () => ({ name: 'Sarah', h: 20, text: 'Trop bien, je participe 🔥', react: '🔥 7' }),
    n => ({ name: n[0], h: n[1], text: "L'ambiance ici est vraiment top 🥰", react: '❤️ 12' }),
  ];

  function messageEl(m) {
    const el = document.createElement('div');
    el.className = 'msg';
    const av = m.me
      ? '<span class="msg__av msg__av--me">M</span>'
      : `<span class="msg__av" style="--h:${m.h}">${m.name[0]}</span>`;
    const tag = m.tag ? `<span class="msg__tag msg__tag--mod">${m.tag}</span>` : '';
    const react = m.react ? `<span class="msg__react">${m.react}</span>` : '';
    el.innerHTML = `${av}<div><p class="msg__name">${m.name}${tag}<time>${T.today} ${hhmm}</time></p><p class="msg__text">${m.text}</p>${react}</div>`;
    return el;
  }
  function trimChat() {
    while (chat.children.length > 6) chat.firstElementChild.remove();
  }

  let memberCount = +(membersRaw?.textContent || 0); // valeur écrite dans la page, puis chiffre en direct
  const showMembers = () => {
    if (!members) return;
    members.textContent = fmt(memberCount);
    membersRaw.textContent = memberCount;
  };
  document.addEventListener('mv:counts', e => {
    if (e.detail.code !== 'france') return;
    memberCount = e.detail.members;
    showMembers();
  });

  // Liste des salons : on arrive en haut du serveur, puis la liste descend jusqu'au salon actif
  const mockScroll = $('.js-mock-scroll');
  let mockScrolled = false;
  const fitMockList = () => {
    if (!mockScroll || !mockScrolled) return;
    const overflow = mockScroll.offsetHeight - mockScroll.parentElement.clientHeight;
    mockScroll.style.setProperty('--scroll', `${-Math.max(0, overflow)}px`);
  };
  if (mockScroll) {
    const scrollDown = () => setTimeout(() => { mockScrolled = true; fitMockList(); }, reduced ? 0 : 1500);
    if (root.classList.contains('is-ready')) scrollDown();
    else document.addEventListener('mv:ready', scrollDown, { once: true });
  }

  if (chat) {
    // La conversation a déjà commencé quand on arrive
    SEED.forEach(m => chat.append(messageEl(m)));
    if (reduced) {
      SCRIPT.slice(0, 3).forEach(f => chat.append(messageEl(f(NEWCOMERS[0]))));
    } else {
      let idx = 0;
      let heroVisible = true;
      new IntersectionObserver(([e]) => { heroVisible = e.isIntersecting; }).observe(hero);
      const next = async () => {
        if (!heroVisible || document.hidden) { setTimeout(next, 800); return; }
        // Un nouvel arrivant différent à chaque tour de la conversation
        const newcomer = NEWCOMERS[Math.floor(idx / SCRIPT.length) % NEWCOMERS.length];
        const m = SCRIPT[idx % SCRIPT.length](newcomer);
        idx++;
        const typing = document.createElement('div');
        typing.className = 'typing';
        typing.innerHTML = `<i><span></span><span></span><span></span></i>${m.name} ${T.typing}`;
        chat.append(typing);
        trimChat();
        await wait(1300);
        typing.remove();
        chat.append(messageEl(m));
        trimChat();
        // Chaque nouvel arrivant fait grimper le compteur de membres
        if (m.join) {
          memberCount++;
          showMembers();
        }
        setTimeout(next, 2200);
      };
      setTimeout(next, loader ? 2400 : 1000);
    }
  }

  /* ---------- Boucle d'animation ---------- */
  // Une seule boucle pour tout ce qui suit le défilement ou la souris. Elle ne tourne que lorsqu'il y a
  // quelque chose à animer, puis se met au repos : rien ne tourne quand la page est immobile.
  const progressBar = $('.progress span');
  const prose = $('.js-prose');
  // La position de défilement et la hauteur d'écran sont mises en cache : la boucle ne force
  // aucun calcul de mise en page tant que rien ne bouge.
  let scrollTop = scrollY;
  let vh = innerHeight;
  let raf = 0;
  function wake() { if (!raf) raf = requestAnimationFrame(frame); }
  addEventListener('scroll', () => { scrollTop = scrollY; wake(); }, { passive: true });

  // Ce qui est hors de l'écran est mis en pause (classe « is-off » : aurore, orbites, bandeau…)
  const onScreen = new Set([hero]);
  if ('IntersectionObserver' in window) {
    const vis = new IntersectionObserver(entries => entries.forEach(e => {
      onScreen[e.isIntersecting ? 'add' : 'delete'](e.target);
      e.target.classList.toggle('is-off', !e.isIntersecting);
      if (e.target === marqueeWrap && mqAnim) e.isIntersecting ? mqAnim.play() : mqAnim.pause();
    }));
    [hero, marqueeWrap, ...$$('main > section, main > header, .hero__bg, .recruit')].forEach(el => el && vis.observe(el));
  }
  let lastY = -1;
  let navY = scrollY;
  let vel = 0;
  let prevY = scrollY;
  let dirty = true;

  function onScroll(y, vh) {
    // Lectures
    // Sur un article, la barre suit la lecture du texte ; ailleurs, toute la page
    let progress;
    if (prose) {
      const r = prose.getBoundingClientRect();
      progress = clamp((vh * .7 - r.top) / r.height, 0, 1);
    } else {
      const docH = document.documentElement.scrollHeight - vh;
      progress = docH > 0 ? y / docH : 0;
    }
    const probe = vh * .4;
    let current = null;
    navSections.forEach((sec, i) => {
      if (!sec) return;
      const r = sec.getBoundingClientRect();
      if (r.top <= probe && r.bottom > probe) current = navLinks[i];
    });

    // Écritures
    if (progressBar) progressBar.style.transform = `scaleX(${progress})`;
    if (nav) {
      nav.classList.toggle('is-scrolled', y > 30);
      if (Math.abs(y - navY) > 8) {
        nav.classList.toggle('is-hidden', y > navY && y > 500 && !root.classList.contains('menu-open'));
        navY = y;
      }
    }
    setActive(current);
  }

  function frame(t) {
    raf = 0;
    noteFrame(t);
    let more = false;
    const y = scrollTop;

    // Lectures d'abord (positions), écritures ensuite : pas de calcul de mise en page forcé
    let heroRect = null;
    let spotlightRect = null;
    if (ptr.heroX !== null && hero) heroRect = hero.getBoundingClientRect();
    if (spotlightNext) spotlightRect = spotlightNext.el.getBoundingClientRect();

    if (y !== lastY || dirty) {
      onScroll(y, vh);
      lastY = y;
      dirty = false;
    }

    // Vitesse de défilement lissée : elle accélère le bandeau et inverse son sens
    vel = lerp(vel, y - prevY, .12);
    prevY = y;
    if (Math.abs(vel) > .02) more = true;
    else vel = 0;
    if (mqAnim) {
      if (Math.abs(vel) > .5) mqDir = vel > 0 ? 1 : -1;
      const rate = mqDir * (1 + Math.min(Math.abs(vel) * .35, 14) / .55);
      if (Math.abs(rate - mqRate) > .02) {
        mqRate = rate;
        if (mqAnim.updatePlaybackRate) mqAnim.updatePlaybackRate(rate);
        else mqAnim.playbackRate = rate;
      }
    }

    if (spotlightRect) {
      spotlightNext.el.style.setProperty('--mx', spotlightNext.x - spotlightRect.left + 'px');
      spotlightNext.el.style.setProperty('--my', spotlightNext.y - spotlightRect.top + 'px');
      spotlightNext = null;
    }

    if (heroRect) {
      ptr.hx = (ptr.heroX - heroRect.left) / heroRect.width - .5;
      ptr.hy = (ptr.heroY - heroRect.top) / heroRect.height - .5;
      // La lueur suit la souris : un petit calque déplacé, rien n'est repeint
      spot?.style.setProperty('transform', `translate3d(${ptr.heroX - heroRect.left - heroRect.width * .5}px, ${ptr.heroY - heroRect.top - heroRect.height * .4}px, 0)`);
      ptr.heroX = ptr.heroY = null;
    }

    if (!lite()) {
      if (preview && (pv.s > .001 || pv.target)) {
        const px = pv.x;
        pv.x = lerp(pv.x, ptr.x, .14);
        pv.y = lerp(pv.y, ptr.y, .14);
        pv.s = lerp(pv.s, pv.target, .14);
        const tilt = clamp((pv.x - px) * .9, -12, 12);
        const x = Math.min(pv.x + 32, innerWidth - 360);
        preview.style.opacity = pv.s;
        preview.style.transform = `translate3d(${x}px, ${pv.y - 110}px, 0) rotate(${tilt}deg) scale(${.6 + pv.s * .4})`;
        if (pv.target || pv.s > .001 || Math.abs(pv.x - ptr.x) > .5) more = true;
      }

      // Maquette Discord inclinée selon la souris (transformation directe : rien d'autre n'est recalculé)
      if (mock && finePointer && !reduced && wide.matches && onScreen.has(hero)) {
        const dx = ptr.hx - ptr.cx;
        const dy = ptr.hy - ptr.cy;
        if (Math.abs(dx) > .0005 || Math.abs(dy) > .0005) {
          ptr.cx += dx * .07;
          ptr.cy += dy * .07;
          mock.style.transform = `translate3d(${(ptr.cx * 18).toFixed(2)}px, ${(ptr.cy * 18).toFixed(2)}px, 0) rotateX(${(6 - ptr.cy * 12).toFixed(3)}deg) rotateY(${(-10 + ptr.cx * 16).toFixed(3)}deg)`;
          chips.forEach(c => {
            const d = +c.dataset.depth || 1;
            c.style.transform = `translate3d(${(ptr.cx * d * 46).toFixed(2)}px, ${(ptr.cy * d * 46).toFixed(2)}px, 0)`;
          });
          more = true;
        }
      }
    }

    if (more) wake();
  }

  /* ---------- Initialisation & redimensionnement ---------- */
  const relayout = () => { vh = innerHeight; scrollTop = scrollY; buildMarquee(); fitMockList(); activeLink = undefined; dirty = true; wake(); };
  let rT;
  addEventListener('resize', () => { clearTimeout(rT); rT = setTimeout(relayout, 150); });
  addEventListener('load', relayout);
  document.fonts?.ready.then(relayout);
  wide.addEventListener?.('change', () => {
    if (!wide.matches && mock) { mock.style.removeProperty('transform'); chips.forEach(c => { c.style.transform = ''; }); }
  });

  $$('.js-year').forEach(el => { el.textContent = new Date().getFullYear(); });

  // Bouton « Réduire / Activer les animations » du pied de page : choix gardé dans le navigateur
  $$('.js-motion').forEach(btn => {
    btn.textContent = reduced ? T.motionOn : T.motionOff;
    btn.addEventListener('click', () => {
      try { localStorage.setItem(MOTION_KEY, reduced ? 'full' : 'reduce'); } catch (e) { /* stockage indisponible */ }
      location.reload();
    });
  });
  wake();
})();
