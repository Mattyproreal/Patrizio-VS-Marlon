(() => {
  const canvas = document.getElementById("gameCanvas");
  const ctx = canvas.getContext("2d");

  const BASE_W = 800;
  const BASE_H = 600;

  let width = window.innerWidth || BASE_W;
  let height = window.innerHeight || BASE_H;
  canvas.width = width;
  canvas.height = height;

  const STORAGE_KEY_USERS = "patrizio_vs_marlon_utenti_v2";
  const memoriaFallback = {};
  let localStorageDisponibile = true;

  function leggiStorage(chiave) {
    try {
      if (window.localStorage) {
        const val = window.localStorage.getItem(chiave);
        localStorageDisponibile = true;
        return val;
      }
    } catch (_) {
      localStorageDisponibile = false;
    }
    return Object.prototype.hasOwnProperty.call(memoriaFallback, chiave) ? memoriaFallback[chiave] : null;
  }

  function scriviStorage(chiave, valore) {
    memoriaFallback[chiave] = valore;
    try {
      if (window.localStorage) {
        window.localStorage.setItem(chiave, valore);
        localStorageDisponibile = true;
      }
    } catch (_) {
      localStorageDisponibile = false;
    }
  }

  function normalizzaNomeUtente(nome) {
    if (typeof nome !== "string") return "";
    return nome.trim().replace(/\s+/g, " ").slice(0, 18);
  }

  function chiaveNomeUtente(nome) {
    return normalizzaNomeUtente(nome).toLowerCase();
  }

  function validaIntero(val, minimo, defVal) {
    const n = Number(val);
    if (!Number.isFinite(n)) return defVal;
    return Math.max(minimo, Math.floor(n));
  }

  // --- DATABASE UTENTI & CLASSIFICA ---
  let utentiDb = {};
  let utenteAttivo = null;
  let isGuest = false;

  function salvaUtenti() {
    const payload = {};
    for (const chiave of Object.keys(utentiDb)) {
      const u = utentiDb[chiave];
      payload[chiave] = {
        nome: u.nome,
        password: u.password || "",
        record_score: validaIntero(u.record_score, 0, 0),
        record_wave: validaIntero(u.record_wave, 1, 1),
      };
    }
    scriviStorage(STORAGE_KEY_USERS, JSON.stringify(payload));
  }

  function caricaUtenti() {
    const caricati = {};
    try {
      const raw = leggiStorage(STORAGE_KEY_USERS);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed && typeof parsed === "object") {
          for (const [k, info] of Object.entries(parsed)) {
            if (!info || typeof info !== "object") continue;
            const nome = normalizzaNomeUtente(info.nome || k);
            if (!nome) continue;
            const chiave = chiaveNomeUtente(nome);
            caricati[chiave] = {
              nome,
              password: String(info.password || ""),
              record_score: validaIntero(info.record_score, 0, 0),
              record_wave: validaIntero(info.record_wave, 1, 1),
            };
          }
        }
      }
    } catch (_) {}
    return caricati;
  }

  utentiDb = caricaUtenti();
  salvaUtenti();

  function ottieniClassificaOrdinata() {
    return Object.values(utentiDb).sort((a, b) => {
      if (b.record_score !== a.record_score) return b.record_score - a.record_score;
      if (b.record_wave !== a.record_wave) return b.record_wave - a.record_wave;
      return a.nome.toLowerCase().localeCompare(b.nome.toLowerCase());
    });
  }

  // --- STATI SCHERMATE ---
  let inSchermataLogin = true;
  let modalitaAuth = "login"; // "login" | "register"
  let campoLoginAttivo = "username"; // "username" | "password"
  let loginUsernameInput = "";
  let loginPasswordInput = "";
  let messaggioLogin = "";
  let messaggioLoginErrore = false;

  let inMenuIniziale = false;
  let mostraSchermataRecord = false;

  let editUtenteBassoAttivo = false;
  let inputUtenteBasso = "";
  let messaggioUtenteBasso = "";
  let messaggioUtenteBassoErrore = false;

  let gameOver = false;
  let inPausa = false;
  let pausaInizioMs = 0;

  function impostaMessaggioLogin(testo, errore = false) {
    messaggioLogin = testo;
    messaggioLoginErrore = errore;
  }

  function impostaMessaggioUtenteBasso(testo, errore = false) {
    messaggioUtenteBasso = testo;
    messaggioUtenteBassoErrore = errore;
  }

  function entraNelMenuConUtente(nomeUtente, guest = false) {
    utenteAttivo = nomeUtente;
    isGuest = guest;
    editUtenteBassoAttivo = false;
    inputUtenteBasso = guest ? "" : nomeUtente || "";
    messaggioUtenteBasso = "";
    mostraSchermataRecord = false;
    inSchermataLogin = false;
    inMenuIniziale = true;
    salvaUtenti();
  }

  function effettuaLogout() {
    utenteAttivo = null;
    isGuest = false;
    editUtenteBassoAttivo = false;
    mostraSchermataRecord = false;
    inMenuIniziale = false;
    inSchermataLogin = true;
    campoLoginAttivo = "username";
    loginUsernameInput = "";
    loginPasswordInput = "";
    impostaMessaggioLogin("Logout effettuato.", false);
  }

  function effettuaLogin() {
    modalitaAuth = "login";
    const nomePulito = normalizzaNomeUtente(loginUsernameInput);
    const passwordRaw = loginPasswordInput;

    if (!nomePulito) {
      impostaMessaggioLogin("Inserisci nome utente!", true);
      return false;
    }
    if (!passwordRaw) {
      impostaMessaggioLogin("Inserisci password!", true);
      return false;
    }

    const chiave = chiaveNomeUtente(nomePulito);
    if (!(chiave in utentiDb)) {
      impostaMessaggioLogin("Utente non trovato!", true);
      return false;
    }

    const voce = utentiDb[chiave];
    if (passwordRaw !== (voce.password || "")) {
      impostaMessaggioLogin("Password errata!", true);
      return false;
    }

    impostaMessaggioLogin("", false);
    entraNelMenuConUtente(voce.nome, false);
    return true;
  }

  function effettuaRegistrazione() {
    modalitaAuth = "register";
    const nomePulito = normalizzaNomeUtente(loginUsernameInput);
    const passwordRaw = loginPasswordInput;

    if (!nomePulito) {
      impostaMessaggioLogin("Inserisci un nome utente!", true);
      return false;
    }
    if (passwordRaw.length < 3) {
      impostaMessaggioLogin("Password min. 3 caratteri!", true);
      return false;
    }

    const chiave = chiaveNomeUtente(nomePulito);
    if (chiave in utentiDb) {
      impostaMessaggioLogin("Nome utente già esistente!", true);
      return false;
    }

    utentiDb[chiave] = {
      nome: nomePulito,
      password: passwordRaw,
      record_score: 0,
      record_wave: 1,
    };
    salvaUtenti();
    impostaMessaggioLogin("", false);
    entraNelMenuConUtente(nomePulito, false);
    return true;
  }

  function entraComeGuest() {
    impostaMessaggioLogin("", false);
    entraNelMenuConUtente("Mandingo", true);
  }

  function confermaCambioNomeBassoDestra() {
    if (isGuest || !utenteAttivo) {
      impostaMessaggioUtenteBasso("Solo utenti registrati", true);
      return false;
    }
    const nuovoNome = normalizzaNomeUtente(inputUtenteBasso);
    if (!nuovoNome) {
      inputUtenteBasso = utenteAttivo;
      impostaMessaggioUtenteBasso("Nome vuoto non valido", true);
      return false;
    }

    const chiaveAttuale = chiaveNomeUtente(utenteAttivo);
    const chiaveNuova = chiaveNomeUtente(nuovoNome);

    if (chiaveNuova === chiaveAttuale) {
      utentiDb[chiaveAttuale].nome = nuovoNome;
      utenteAttivo = nuovoNome;
      inputUtenteBasso = nuovoNome;
      salvaUtenti();
      impostaMessaggioUtenteBasso(`Nome confermato: ${nuovoNome}`, false);
      return true;
    }

    if (chiaveNuova in utentiDb) {
      inputUtenteBasso = utenteAttivo;
      impostaMessaggioUtenteBasso("Nome utente già esistente!", true);
      return false;
    }

    const vecchiaInfo = utentiDb[chiaveAttuale];
    delete utentiDb[chiaveAttuale];
    utentiDb[chiaveNuova] = {
      nome: nuovoNome,
      password: vecchiaInfo.password || "",
      record_score: validaIntero(vecchiaInfo.record_score, 0, 0),
      record_wave: validaIntero(vecchiaInfo.record_wave, 1, 1),
    };
    utenteAttivo = nuovoNome;
    inputUtenteBasso = nuovoNome;
    salvaUtenti();
    impostaMessaggioUtenteBasso(`Rinominato in ${nuovoNome}`, false);
    return true;
  }

  function ottieniRecordUtenteAttivo() {
    if (isGuest || !utenteAttivo) return [null, null];
    const info = utentiDb[chiaveNomeUtente(utenteAttivo)];
    if (!info) return [0, 1];
    return [info.record_score, info.record_wave];
  }

  function aggiornaRecordSeNecessario() {
    if (isGuest || !utenteAttivo) return;
    const chiave = chiaveNomeUtente(utenteAttivo);
    if (!(chiave in utentiDb)) return;
    const info = utentiDb[chiave];
    let aggiornato = false;
    if (score > info.record_score) {
      info.record_score = score;
      aggiornato = true;
    }
    if (ondata > info.record_wave) {
      info.record_wave = ondata;
      aggiornato = true;
    }
    if (aggiornato) {
      salvaUtenti();
    }
  }

  // --- AUDIO ---
  let musicaAttiva = true;
  let effettiAttivi = true;

  const musicaBg = new Audio("musica.mp3");
  musicaBg.loop = true;
  musicaBg.volume = 0.25;

  function caricaSfx(src, volume) {
    const a = new Audio(src);
    a.volume = volume;
    return a;
  }

  const sfxSparo = caricaSfx("dragon-studio-laser-sfx-570449.mp3", 0.15);
  const sfxEsplosione = caricaSfx("freesound_community-explosion-91872.mp3", 0.18);

  function sbloccaEApplicaMusica() {
    if (musicaAttiva) {
      musicaBg.play().catch(() => {});
    } else {
      musicaBg.pause();
    }
  }

  function riproduciSparo() {
    if (!effettiAttivi) return;
    try {
      const clone = sfxSparo.cloneNode(true);
      clone.volume = 0.15;
      clone.play().catch(() => {});
    } catch (_) {}
  }

  function riproduciEsplosione() {
    if (!effettiAttivi) return;
    try {
      const clone = sfxEsplosione.cloneNode(true);
      clone.volume = 0.18;
      clone.play().catch(() => {});
    } catch (_) {}
  }

  // --- RISORSE GRAFICHE + CALCOLO BOUNDING BOX VISIBILE ---
  function calcolaBoundingBoxVisibile(img) {
    const sw = img.naturalWidth;
    const sh = img.naturalHeight;
    if (!sw || !sh) return { sx: 0, sy: 0, sw: 1, sh: 1 };
    try {
      const tmp = document.createElement("canvas");
      tmp.width = sw;
      tmp.height = sh;
      const tctx = tmp.getContext("2d");
      tctx.drawImage(img, 0, 0);
      const data = tctx.getImageData(0, 0, sw, sh).data;

      let minX = sw;
      let minY = sh;
      let maxX = -1;
      let maxY = -1;

      for (let y = 0; y < sh; y++) {
        for (let x = 0; x < sw; x++) {
          const alpha = data[(y * sw + x) * 4 + 3];
          if (alpha > 24) {
            if (x < minX) minX = x;
            if (x > maxX) maxX = x;
            if (y < minY) minY = y;
            if (y > maxY) maxY = y;
          }
        }
      }

      if (maxX >= minX && maxY >= minY) {
        return {
          sx: minX,
          sy: minY,
          sw: Math.max(1, maxX - minX + 1),
          sh: Math.max(1, maxY - minY + 1),
        };
      }
    } catch (_) {}
    return { sx: 0, sy: 0, sw, sh };
  }

  function caricaImmagine(src) {
    const img = new Image();
    img.src = src;
    img.loaded = false;
    img.bbox = null;
    img.onload = () => {
      img.loaded = true;
      img.bbox = calcolaBoundingBoxVisibile(img);
    };
    return img;
  }

  const sfondoImg = caricaImmagine("360_F_1242581090_hM3YlxylRy5gjJi7QBanWrdsghrMf1zH.png");
  const logoImg = caricaImmagine("watermarked_img_804292928274287007.png");
  const playerImg = caricaImmagine("watermarked_img_3989806958114175382.png");
  const scudoImg = caricaImmagine("scudo.png");
  const nemicoImg = caricaImmagine("abate.png");

  // --- VARIABILI DI GIOCO ---
  let margineAlto = 88;
  let margineBasso = 82;
  let playerW = 126;
  let playerH = 126;
  let enemySize = 82;
  let bonusRadius = 20;

  const player = {
    x: 80,
    y: 300,
    w: 126,
    h: 126,
    speed: 6,
  };

  let proiettili = [];
  let bombeSparate = [];
  let asteroidi = [];
  let bonusList = [];
  let esplosioni = [];
  let particelle = [];
  let flashColpi = [];
  let punteggiFluttuanti = [];
  let scintilleLaser = [];

  const demoPlayer = { x: 110, y: 300, targetY: 300 };
  let demoProiettili = [];
  let demoAsteroidi = [];
  let demoParticelle = [];
  let demoFlash = [];
  let demoSpawnTimerMs = 0;
  let demoSparoTimerMs = 0;

  let score = 0;
  let ondata = 1;
  let sogliaProssimaOndata = 100;
  let spawnDelayMs = 800;
  let ultimoSpawnAsteroideMs = 0;
  let ultimoSpawnBonusMs = 0;
  let mostraAvvisoOndata = 120;

  const PAUSA_TRA_WAVE_MS = 3000;
  let intertempoWave = false;
  let fineIntertempoMs = 0;

  const DURATA_SCUDO = 10000;
  const DURATA_TRIPLO = 15000;
  const DURATA_BOMBE = 7000;
  const DURATA_SLOW = 7000;
  const FATTORE_SLOW = 0.45;
  const RAGGIO_ESPLOSIONE = 190;

  let scudoAttivo = false;
  let scudoFineMs = 0;
  let triploAttivo = false;
  let triploFineMs = 0;
  let bombeAttive = false;
  let bombeFineMs = 0;
  let slowAttivo = false;
  let slowFineMs = 0;

  // --- LAYOUT BOTTONI E RETTANGOLI ---
  let scalaUi = 1;
  let btnW = 330;
  let btnH = 38;
  let btnX = 235;

  let rectLoginUserBox = { x: 0, y: 0, w: 0, h: 0 };
  let rectLoginPassBox = { x: 0, y: 0, w: 0, h: 0 };
  let rectBtnLoginAccedi = { x: 0, y: 0, w: 0, h: 0 };
  let rectBtnLoginRegistrati = { x: 0, y: 0, w: 0, h: 0 };
  let rectBtnLoginGuest = { x: 0, y: 0, w: 0, h: 0 };
  let rectBtnLoginReset = { x: 0, y: 0, w: 0, h: 0 };

  let rectBtnGioca = { x: 0, y: 0, w: 0, h: 0 };
  let rectBtnMenuRecord = { x: 0, y: 0, w: 0, h: 0 };
  let rectBtnMenuMusica = { x: 0, y: 0, w: 0, h: 0 };
  let rectBtnMenuEffetti = { x: 0, y: 0, w: 0, h: 0 };
  let rectBtnMenuLogout = { x: 0, y: 0, w: 0, h: 0 };

  let rectBoxUtente = { x: 0, y: 0, w: 0, h: 0 };
  let rectBtnChiudiRecord = { x: 0, y: 0, w: 0, h: 0 };

  let rectBtnContinua = { x: 0, y: 0, w: 0, h: 0 };
  let rectBtnMusica = { x: 0, y: 0, w: 0, h: 0 };
  let rectBtnEffetti = { x: 0, y: 0, w: 0, h: 0 };
  let rectBtnMenu = { x: 0, y: 0, w: 0, h: 0 };

  let rectBtnGameoverMenu = { x: 0, y: 0, w: 0, h: 0 };

  function fsize(base) {
    return Math.max(12, Math.round(base * scalaUi));
  }

  function fontSpec(base, bold = true) {
    return `${bold ? "bold " : ""}${fsize(base)}px "Orbitron", "Eurostile", "Agency FB", "Consolas", "Courier New", monospace`;
  }

  function ricalcolaLayout() {
    const oldW = width;
    const oldH = height;
    width = window.innerWidth || BASE_W;
    height = window.innerHeight || BASE_H;
    canvas.width = width;
    canvas.height = height;

    scalaUi = Math.max(0.75, Math.min(1.85, Math.min(width / BASE_W, height / BASE_H)));

    // Margine laser più in alto per dare più spazio all'arena
    const logoH = Math.max(54, Math.round(78 * scalaUi));
    margineAlto = Math.max(6, Math.round(6 * scalaUi)) + logoH + Math.max(6, Math.round(6 * scalaUi));
    margineBasso = Math.max(62, Math.round(82 * scalaUi));

    // Dimensioni aumentate in modo misurato per personaggio, nemici e bonus
    playerW = Math.max(84, Math.round(126 * scalaUi));
    playerH = Math.max(84, Math.round(126 * scalaUi));
    player.w = playerW;
    player.h = playerH;

    enemySize = Math.max(56, Math.round(82 * scalaUi));
    bonusRadius = Math.max(17, Math.round(20 * scalaUi));

    btnW = Math.max(240, Math.round(330 * scalaUi));
    btnH = Math.max(32, Math.round(38 * scalaUi));
    btnX = Math.round((width - btnW) / 2);
    const gapSp = Math.max(6, Math.round(8 * scalaUi));
    const mezzoW = Math.floor((btnW - gapSp) / 2);

    const boxInH = Math.max(32, Math.round(36 * scalaUi));
    const yUser = Math.max(Math.round(height * 0.35), Math.round(height * 0.36));
    const yPass = yUser + boxInH + Math.max(22, Math.round(26 * scalaUi));
    const yAz = yPass + boxInH + Math.max(14, Math.round(16 * scalaUi));
    const ySec = yAz + btnH + Math.max(8, Math.round(10 * scalaUi));

    rectLoginUserBox = { x: btnX, y: yUser, w: btnW, h: boxInH };
    rectLoginPassBox = { x: btnX, y: yPass, w: btnW, h: boxInH };
    rectBtnLoginAccedi = { x: btnX, y: yAz, w: mezzoW, h: btnH };
    rectBtnLoginRegistrati = { x: btnX + btnW - mezzoW, y: yAz, w: mezzoW, h: btnH };
    rectBtnLoginGuest = { x: btnX, y: ySec, w: mezzoW, h: btnH };
    rectBtnLoginReset = { x: btnX + btnW - mezzoW, y: ySec, w: mezzoW, h: btnH };

    const giocaH = Math.max(38, Math.round(44 * scalaUi));
    const gapMenu = Math.max(6, Math.round(7 * scalaUi));
    const totMenuH = giocaH + 4 * (btnH + gapMenu);
    const yGioca = Math.max(
      Math.round(height * 0.35),
      Math.min(height - totMenuH - Math.round(68 * scalaUi), Math.round(height * 0.37))
    );
    rectBtnGioca = { x: btnX, y: yGioca, w: btnW, h: giocaH };
    rectBtnMenuRecord = { x: btnX, y: rectBtnGioca.y + giocaH + gapMenu, w: btnW, h: btnH };
    rectBtnMenuMusica = { x: btnX, y: rectBtnMenuRecord.y + btnH + gapMenu, w: btnW, h: btnH };
    rectBtnMenuEffetti = { x: btnX, y: rectBtnMenuMusica.y + btnH + gapMenu, w: btnW, h: btnH };
    rectBtnMenuLogout = { x: btnX, y: rectBtnMenuEffetti.y + btnH + gapMenu, w: btnW, h: btnH };

    const boxW = Math.max(185, Math.round(230 * scalaUi));
    const boxH = Math.max(30, Math.round(36 * scalaUi));
    const padBordo = Math.max(12, Math.round(18 * scalaUi));
    rectBoxUtente = {
      x: width - boxW - padBordo,
      y: height - boxH - padBordo - Math.max(18, Math.round(20 * scalaUi)),
      w: boxW,
      h: boxH,
    };

    rectBtnChiudiRecord = {
      x: btnX,
      y: height - btnH - Math.max(18, Math.round(24 * scalaUi)),
      w: btnW,
      h: btnH,
    };

    const gapPausa = Math.max(6, Math.round(8 * scalaUi));
    const totPausaH = 4 * btnH + 3 * gapPausa;
    const yPausaStart = Math.max(
      Math.round(height * 0.50),
      Math.min(height - totPausaH - Math.round(18 * scalaUi), Math.round(height * 0.52))
    );
    rectBtnContinua = { x: btnX, y: yPausaStart, w: btnW, h: btnH };
    rectBtnMusica = { x: btnX, y: rectBtnContinua.y + btnH + gapPausa, w: btnW, h: btnH };
    rectBtnEffetti = { x: btnX, y: rectBtnMusica.y + btnH + gapPausa, w: btnW, h: btnH };
    rectBtnMenu = { x: btnX, y: rectBtnEffetti.y + btnH + gapPausa, w: btnW, h: btnH };

    rectBtnGameoverMenu = {
      x: btnX,
      y: Math.min(height - btnH - Math.round(24 * scalaUi), Math.round(height / 2 + 108 * scalaUi)),
      w: btnW,
      h: btnH,
    };

    if (oldW > 0 && oldH > 0 && (oldW !== width || oldH !== height)) {
      const rx = width / oldW;
      const ry = height / oldH;
      player.x = Math.max(0, Math.min(width - player.w, player.x * rx));
      player.y = Math.max(margineAlto, Math.min(height - margineBasso - player.h, player.y * ry));
      demoPlayer.x = Math.max(0, Math.min(width - player.w, demoPlayer.x * rx));
      demoPlayer.y = Math.max(margineAlto, Math.min(height - margineBasso - player.h, demoPlayer.y * ry));
      for (const ast of asteroidi) {
        ast.x *= rx;
        ast.y *= ry;
        ast.w = enemySize;
        ast.h = enemySize;
      }
      for (const ast of demoAsteroidi) {
        ast.x *= rx;
        ast.y *= ry;
        ast.w = enemySize;
        ast.h = enemySize;
      }
      for (const b of bonusList) {
        b.x *= rx;
        b.y *= ry;
        b.r = bonusRadius;
        b.w = bonusRadius * 2;
        b.h = bonusRadius * 2;
      }
    }
  }

  window.addEventListener("resize", ricalcolaLayout);

  function fattoreVelocitaLarghezza() {
    return Math.max(0.85, Math.min(2.4, width / BASE_W));
  }

  function pointInRect(px, py, r) {
    return px >= r.x && px <= r.x + r.w && py >= r.y && py <= r.y + r.h;
  }

  function rectsCollide(a, b) {
    return a.x < b.x + b.w && a.x + a.w > b.x && a.y < b.y + b.h && a.y + a.h > b.y;
  }

  function hitboxSprite(entita, img, tolleranzaX = 0.22, tolleranzaY = 0.18) {
    let drawRect = { x: entita.x, y: entita.y, w: entita.w, h: entita.h };

    if (img && img.loaded && img.naturalWidth > 0 && img.naturalHeight > 0) {
      const bb = img.bbox || { sx: 0, sy: 0, sw: img.naturalWidth, sh: img.naturalHeight };
      const scale = Math.min(entita.w / bb.sw, entita.h / bb.sh);
      const dw = Math.max(1, bb.sw * scale);
      const dh = Math.max(1, bb.sh * scale);
      const dx = entita.x + (entita.w - dw) / 2;
      const dy = entita.y + (entita.h - dh) / 2;
      drawRect = { x: dx, y: dy, w: dw, h: dh };
    }

    const padX = drawRect.w * tolleranzaX;
    const padY = drawRect.h * tolleranzaY;
    return {
      x: drawRect.x + padX,
      y: drawRect.y + padY,
      w: Math.max(12, drawRect.w - padX * 2),
      h: Math.max(12, drawRect.h - padY * 2),
    };
  }

  // --- GESTIONE GIOCO ---
  function resetGioco(nowMs = performance.now()) {
    aggiornaRecordSeNecessario();
    score = 0;
    ondata = 1;
    sogliaProssimaOndata = 100;
    spawnDelayMs = 800;
    gameOver = false;
    inPausa = false;
    intertempoWave = false;
    fineIntertempoMs = 0;
    mostraAvvisoOndata = 120;

    scudoAttivo = false;
    scudoFineMs = 0;
    triploAttivo = false;
    triploFineMs = 0;
    bombeAttive = false;
    bombeFineMs = 0;
    slowAttivo = false;
    slowFineMs = 0;

    proiettili = [];
    bombeSparate = [];
    asteroidi = [];
    bonusList = [];
    esplosioni = [];
    particelle = [];
    flashColpi = [];
    punteggiFluttuanti = [];
    scintilleLaser = [];

    player.w = playerW;
    player.h = playerH;
    const cx = Math.max(player.w / 2 + 12, width * 0.1);
    const cy = (margineAlto + (height - margineBasso)) / 2;
    player.x = cx - player.w / 2;
    player.y = cy - player.h / 2;

    ultimoSpawnAsteroideMs = nowMs;
    ultimoSpawnBonusMs = nowMs + 7500;
  }

  function avviaPartitaDaMenu(nowMs = performance.now()) {
    if (editUtenteBassoAttivo) {
      confermaCambioNomeBassoDestra();
      editUtenteBassoAttivo = false;
    }
    inMenuIniziale = false;
    demoProiettili = [];
    demoAsteroidi = [];
    demoParticelle = [];
    demoFlash = [];
    resetGioco(nowMs);
  }

  function tornaAlMenuPrincipale() {
    aggiornaRecordSeNecessario();
    inPausa = false;
    gameOver = false;
    mostraSchermataRecord = false;
    editUtenteBassoAttivo = false;
    demoProiettili = [];
    demoAsteroidi = [];
    demoParticelle = [];
    demoFlash = [];
    scintilleLaser = [];
    demoPlayer.x = Math.max(16, width * 0.14 - player.w / 2);
    demoPlayer.y = (margineAlto + (height - margineBasso)) / 2 - player.h / 2;
    inMenuIniziale = true;
  }

  function attivaPausa(nowMs) {
    if (!inPausa && !gameOver && !inMenuIniziale && !inSchermataLogin) {
      aggiornaRecordSeNecessario();
      inPausa = true;
      pausaInizioMs = nowMs;
    }
  }

  function disattivaPausa(nowMs) {
    if (inPausa) {
      const delta = Math.max(0, nowMs - pausaInizioMs);
      if (scudoAttivo) scudoFineMs += delta;
      if (triploAttivo) triploFineMs += delta;
      if (bombeAttive) bombeFineMs += delta;
      if (slowAttivo) slowFineMs += delta;
      if (intertempoWave) fineIntertempoMs += delta;
      ultimoSpawnAsteroideMs += delta;
      ultimoSpawnBonusMs += delta;
      inPausa = false;
    }
  }

  function aggiungiPopupPunteggio(x, y, punti, colore = "#00ffb4") {
    punteggiFluttuanti.push({
      x,
      y,
      testo: `+${punti}`,
      colore,
      vita: 36,
      maxVita: 36,
    });
  }

  function generaEffettiColpo(x, y, coloreBase = "#ffbe3c", numParticelle = 14, raggioFlash = 36) {
    flashColpi.push({
      x,
      y,
      raggio: raggioFlash,
      vita: 6,
      maxVita: 6,
    });
    const palette = [coloreBase, "#ffffdc", "#ff6e28"];
    for (let i = 0; i < numParticelle; i++) {
      const angolo = Math.random() * Math.PI * 2;
      const velocita = 1.8 + Math.random() * 4.4;
      const vita = 14 + Math.floor(Math.random() * 15);
      particelle.push({
        x,
        y,
        vx: Math.cos(angolo) * velocita,
        vy: Math.sin(angolo) * velocita,
        colore: palette[Math.floor(Math.random() * palette.length)],
        vita,
        maxVita: vita,
        raggio: 2 + Math.floor(Math.random() * 4),
      });
    }
  }

  function faiEsplodereBomba(cx, cy) {
    riproduciEsplosione();
    esplosioni.push({
      x: cx,
      y: cy,
      raggioMax: RAGGIO_ESPLOSIONE,
      alpha: 220,
      frame: 0,
    });
    generaEffettiColpo(cx, cy, "#ff8223", 24, 64);

    const nuoviAsteroidi = [];
    for (const ast of asteroidi) {
      const hb = hitboxSprite(ast, nemicoImg, 0.16, 0.16);
      const acx = hb.x + hb.w / 2;
      const acy = hb.y + hb.h / 2;
      const dist = Math.hypot(acx - cx, acy - cy);
      if (dist <= RAGGIO_ESPLOSIONE + Math.max(hb.w, hb.h) / 2) {
        score += 10;
        aggiornaRecordSeNecessario();
        generaEffettiColpo(acx, acy, "#ffa032", 10, 28);
        aggiungiPopupPunteggio(acx, hb.y, 10, "#ffbe32");
      } else {
        nuoviAsteroidi.push(ast);
      }
    }
    asteroidi = nuoviAsteroidi;
  }

  function spawnAsteroide() {
    const mezzo = enemySize / 2;
    const yMin = margineAlto + mezzo;
    const yMax = Math.max(yMin, height - margineBasso - mezzo);
    const yCentro = yMin + Math.random() * (yMax - yMin);

    const boostOndata = Math.min(3.5, (ondata - 1) * 0.45);
    const velMinBase = Math.min(6.0, 3.0 + Math.floor(boostOndata));
    const velMaxBase = Math.max(velMinBase, Math.min(9.0, 6.0 + boostOndata));

    const scalaW = fattoreVelocitaLarghezza();
    const velMin = Math.max(3, Math.round(velMinBase * scalaW));
    const velMax = Math.max(velMin, Math.round(velMaxBase * scalaW));
    const vel = velMin + Math.floor(Math.random() * (velMax - velMin + 1));

    asteroidi.push({
      x: width,
      y: yCentro - mezzo,
      w: enemySize,
      h: enemySize,
      vel,
    });
  }

  function spawnBonus() {
    const raggio = bonusRadius;
    const yMin = margineAlto + raggio + 4;
    const yMax = Math.max(yMin, height - margineBasso - raggio - 4);
    const yPos = yMin + Math.random() * (yMax - yMin);

    const r = Math.random() * 100;
    let tipo = "triplo";
    if (r < 35) tipo = "triplo";
    else if (r < 70) tipo = "scudo";
    else if (r < 90) tipo = "bomba";
    else tipo = "slow";

    bonusList.push({
      x: width,
      y: yPos - raggio,
      w: raggio * 2,
      h: raggio * 2,
      r: raggio,
      tipo,
      vx: 3 + Math.floor(Math.random() * 3),
    });
  }

  function sparaGiocatore() {
    const hbPlayer = hitboxSprite(player, playerImg, 0.22, 0.18);
    const xSparo = hbPlayer.x + hbPlayer.w;
    const ySparo = hbPlayer.y + hbPlayer.h / 2 - 3;

    if (bombeAttive) {
      bombeSparate.push({
        x: xSparo,
        y: hbPlayer.y + hbPlayer.h / 2 - 8,
        w: 16,
        h: 16,
        r: 8,
      });
    } else if (triploAttivo) {
      riproduciSparo();
      proiettili.push({ x: xSparo, y: ySparo, w: 15, h: 6, vy: 0 });
      proiettili.push({ x: xSparo, y: ySparo - 10, w: 15, h: 6, vy: -3 });
      proiettili.push({ x: xSparo, y: ySparo + 10, w: 15, h: 6, vy: 3 });
    } else {
      riproduciSparo();
      proiettili.push({ x: xSparo, y: ySparo, w: 15, h: 6, vy: 0 });
    }
  }

  // --- DISEGNO ELEMENTI ---
  function disegnaImmagineAdattata(img, rect, fallbackColor = "#00ffff") {
    if (img.loaded && img.naturalWidth > 0 && img.naturalHeight > 0) {
      const bb = img.bbox || { sx: 0, sy: 0, sw: img.naturalWidth, sh: img.naturalHeight };
      const scale = Math.min(rect.w / bb.sw, rect.h / bb.sh);
      const dw = Math.max(1, Math.round(bb.sw * scale));
      const dh = Math.max(1, Math.round(bb.sh * scale));
      const dx = Math.round(rect.x + (rect.w - dw) / 2);
      const dy = Math.round(rect.y + (rect.h - dh) / 2);
      ctx.drawImage(img, bb.sx, bb.sy, bb.sw, bb.sh, dx, dy, dw, dh);
    } else {
      ctx.fillStyle = fallbackColor;
      ctx.fillRect(rect.x, rect.y, rect.w, rect.h);
    }
  }

  function disegnaSfondo() {
    if (sfondoImg.loaded && sfondoImg.naturalWidth > 0) {
      ctx.drawImage(sfondoImg, 0, 0, width, height);
    } else {
      ctx.fillStyle = "#071326";
      ctx.fillRect(0, 0, width, height);
    }
  }

  function disegnaLogoSuperiore() {
    const logoH = Math.max(54, Math.round(78 * scalaUi));
    const logoW = Math.round(logoH * 1.45);
    const lx = Math.round((width - logoW) / 2);
    const ly = Math.max(6, Math.round(6 * scalaUi));

    if (logoImg.loaded && logoImg.naturalWidth > 0) {
      const bb = logoImg.bbox || { sx: 0, sy: 0, sw: logoImg.naturalWidth, sh: logoImg.naturalHeight };
      const scale = Math.min(logoW / bb.sw, logoH / bb.sh);
      const dw = bb.sw * scale;
      const dh = bb.sh * scale;
      ctx.drawImage(logoImg, bb.sx, bb.sy, bb.sw, bb.sh, (width - dw) / 2, ly, dw, dh);
    } else {
      ctx.fillStyle = "#00ffff";
      ctx.font = fontSpec(22);
      ctx.textAlign = "center";
      ctx.fillText("PATRIZIO VS MARLON", width / 2, ly + logoH / 2);
    }
    return { x: lx, y: ly, w: logoW, h: logoH, cy: ly + logoH / 2 };
  }

  function disegnaLineaLaserSuperiore(yLaser, nowMs, attivaAnim) {
    const pulsazione = 0.82 + 0.18 * Math.sin(nowMs * 0.012);

    ctx.save();
    ctx.globalAlpha = Math.max(0.12, Math.min(0.45, 0.28 * pulsazione));
    ctx.fillStyle = "rgb(0, 210, 255)";
    ctx.fillRect(0, yLaser - 7, width, 14);
    ctx.fillStyle = "rgb(0, 255, 255)";
    ctx.fillRect(0, yLaser - 3, width, 6);
    ctx.restore();

    ctx.strokeStyle = "rgb(0, 235, 255)";
    ctx.lineWidth = pulsazione > 0.9 ? 4 : 3;
    ctx.beginPath();
    ctx.moveTo(0, yLaser);
    ctx.lineTo(width, yLaser);
    ctx.stroke();

    ctx.strokeStyle = "rgb(195, 252, 255)";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(0, yLaser);
    ctx.lineTo(width, yLaser);
    ctx.stroke();

    const passoImpulso = 140;
    const offsetImpulso = Math.floor((nowMs * 0.36) % passoImpulso);
    for (let xImp = -passoImpulso + offsetImpulso; xImp <= width + passoImpulso; xImp += passoImpulso) {
      ctx.strokeStyle = "rgba(235, 255, 255, 0.82)";
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.moveTo(xImp - 22, yLaser);
      ctx.lineTo(xImp + 22, yLaser);
      ctx.stroke();

      ctx.fillStyle = "rgba(255, 255, 255, 0.92)";
      ctx.beginPath();
      ctx.arc(xImp, yLaser, 3, 0, Math.PI * 2);
      ctx.fill();
    }

    if (attivaAnim && Math.random() < 0.65) {
      const vitaSc = 10 + Math.floor(Math.random() * 13);
      scintilleLaser.push({
        x: Math.random() * width,
        offsetY: -2 + Math.random() * 4,
        vx: -2.2 + Math.random() * 4.4,
        vy: 0.6 + Math.random() * 2.2,
        vita: vitaSc,
        maxVita: vitaSc,
        raggio: 2 + Math.floor(Math.random() * 2),
      });
    }

    const nuove = [];
    for (const sc of scintilleLaser) {
      const alpha = Math.max(0, Math.min(1, sc.vita / sc.maxVita));
      ctx.fillStyle = `rgba(170, 250, 255, ${alpha * 0.92})`;
      ctx.beginPath();
      ctx.arc(sc.x, yLaser + sc.offsetY, sc.raggio, 0, Math.PI * 2);
      ctx.fill();
      if (attivaAnim) {
        sc.x += sc.vx;
        sc.offsetY += sc.vy;
        sc.vy *= 0.95;
        sc.vita -= 1;
      }
      if (sc.vita > 0) nuove.push(sc);
    }
    scintilleLaser = nuove;
  }

  function disegnaPallinaBonus(b) {
    const cx = b.x + b.r;
    const cy = b.y + b.r;
    const r = b.r;

    if (b.tipo === "scudo") {
      ctx.fillStyle = "rgba(140, 230, 255, 0.45)";
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = "rgba(220, 248, 255, 0.92)";
      ctx.lineWidth = 2;
      ctx.stroke();
    } else if (b.tipo === "triplo") {
      ctx.fillStyle = "rgb(255, 215, 0)";
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = "rgb(255, 245, 150)";
      ctx.lineWidth = 2;
      ctx.stroke();
      ctx.fillStyle = "rgb(30, 25, 0)";
      ctx.font = fontSpec(19);
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText("3", cx, cy + 1);
    } else if (b.tipo === "slow") {
      ctx.fillStyle = "rgb(110, 170, 255)";
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = "rgb(210, 235, 255)";
      ctx.lineWidth = 2;
      ctx.stroke();
      ctx.fillStyle = "rgb(15, 25, 55)";
      ctx.font = fontSpec(19);
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText("S", cx, cy + 1);
    } else if (b.tipo === "bomba") {
      ctx.fillStyle = "rgb(55, 50, 52)";
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = "rgb(255, 110, 30)";
      ctx.lineWidth = 2;
      ctx.stroke();
      ctx.fillStyle = "rgb(255, 70, 30)";
      ctx.beginPath();
      ctx.arc(cx, cy, 6, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  function disegnaBombaSparata(b) {
    const cx = b.x + b.r;
    const cy = b.y + b.r;
    ctx.fillStyle = "rgb(60, 55, 58)";
    ctx.beginPath();
    ctx.arc(cx, cy, b.r, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = "rgb(255, 120, 35)";
    ctx.lineWidth = 2;
    ctx.stroke();
    ctx.fillStyle = "rgb(255, 210, 80)";
    ctx.beginPath();
    ctx.arc(cx + b.r - 2, cy - b.r + 2, 3, 0, Math.PI * 2);
    ctx.fill();
  }

  function disegnaScudoSuGiocatore(rectP) {
    const hb = hitboxSprite(rectP, playerImg, 0.14, 0.14);
    const cx = hb.x + hb.w / 2;
    const cy = hb.y + hb.h / 2;
    const raggio = Math.max(hb.w, hb.h) / 2 + 10;

    ctx.strokeStyle = "rgba(120, 220, 255, 0.78)";
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.arc(cx, cy, raggio, 0, Math.PI * 2);
    ctx.stroke();

    ctx.strokeStyle = "rgba(180, 240, 255, 0.35)";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.arc(cx, cy, raggio - 4, 0, Math.PI * 2);
    ctx.stroke();
  }

  function disegnaEsplosioni(attivaAgg) {
    const nuove = [];
    for (const esp of esplosioni) {
      if (attivaAgg) esp.frame += 1;
      const prog = Math.min(1, esp.frame / 18);
      const raggioAtt = Math.max(12, esp.raggioMax * prog);
      const alpha = Math.max(0, (esp.alpha / 255) * (1 - prog));

      ctx.fillStyle = `rgba(255, 130, 30, ${alpha * 0.25})`;
      ctx.beginPath();
      ctx.arc(esp.x, esp.y, raggioAtt, 0, Math.PI * 2);
      ctx.fill();

      ctx.strokeStyle = `rgba(255, 90, 20, ${alpha})`;
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.arc(esp.x, esp.y, raggioAtt, 0, Math.PI * 2);
      ctx.stroke();

      if (raggioAtt > 24) {
        ctx.strokeStyle = `rgba(255, 230, 120, ${Math.min(1, alpha + 0.12)})`;
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(esp.x, esp.y, raggioAtt * 0.65, 0, Math.PI * 2);
        ctx.stroke();
      }

      if (esp.frame < 18) nuove.push(esp);
    }
    esplosioni = nuove;
  }

  function aggiornaEDisegnaEffetti(attivaAgg) {
    const nuoviFlash = [];
    for (const fl of flashColpi) {
      const prog = 1 - fl.vita / fl.maxVita;
      const raggio = Math.max(4, fl.raggio * (0.4 + 0.6 * prog));
      const alpha = Math.max(0, 0.82 * (fl.vita / fl.maxVita));
      ctx.fillStyle = `rgba(255, 250, 210, ${alpha})`;
      ctx.beginPath();
      ctx.arc(fl.x, fl.y, raggio, 0, Math.PI * 2);
      ctx.fill();
      if (attivaAgg) fl.vita -= 1;
      if (fl.vita > 0) nuoviFlash.push(fl);
    }
    flashColpi = nuoviFlash;

    const nuovePt = [];
    for (const pt of particelle) {
      const alpha = Math.max(0, Math.min(1, pt.vita / pt.maxVita));
      ctx.save();
      ctx.globalAlpha = alpha;
      ctx.fillStyle = pt.colore;
      ctx.beginPath();
      ctx.arc(pt.x, pt.y, pt.raggio, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
      if (attivaAgg) {
        pt.x += pt.vx;
        pt.y += pt.vy;
        pt.vx *= 0.94;
        pt.vy *= 0.94;
        pt.vita -= 1;
      }
      if (pt.vita > 0) nuovePt.push(pt);
    }
    particelle = nuovePt;

    const nuoviPopup = [];
    for (const pop of punteggiFluttuanti) {
      const alpha = Math.max(0, Math.min(1, pop.vita / pop.maxVita));
      ctx.save();
      ctx.globalAlpha = alpha;
      ctx.fillStyle = pop.colore;
      ctx.font = fontSpec(18);
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(pop.testo, pop.x, pop.y);
      ctx.restore();
      if (attivaAgg) {
        pop.y -= 1.15;
        pop.vita -= 1;
      }
      if (pop.vita > 0) nuoviPopup.push(pop);
    }
    punteggiFluttuanti = nuoviPopup;
  }

  function generaEffettiDemo(x, y) {
    demoFlash.push({ x, y, raggio: 34, vita: 6, maxVita: 6 });
    const palette = ["#ffbe3c", "#ffffdc", "#ff6e28"];
    for (let i = 0; i < 12; i++) {
      const angolo = Math.random() * Math.PI * 2;
      const velocita = 1.6 + Math.random() * 3.9;
      const vita = 12 + Math.floor(Math.random() * 13);
      demoParticelle.push({
        x,
        y,
        vx: Math.cos(angolo) * velocita,
        vy: Math.sin(angolo) * velocita,
        colore: palette[Math.floor(Math.random() * palette.length)],
        vita,
        maxVita: vita,
        raggio: 2 + Math.floor(Math.random() * 3),
      });
    }
  }

  function aggiornaEDisegnaSfondoDemo(nowMs) {
    const yMin = margineAlto + enemySize / 2;
    const yMax = Math.max(yMin, height - margineBasso - enemySize / 2);
    const scalaW = fattoreVelocitaLarghezza();

    if (nowMs >= demoSpawnTimerMs) {
      demoSpawnTimerMs = nowMs + 750;
      const yPos = yMin + Math.random() * (yMax - yMin);
      const velDemo = Math.max(3, Math.round((3.0 + Math.random() * 2.0) * scalaW));
      demoAsteroidi.push({
        x: width,
        y: yPos - enemySize / 2,
        w: enemySize,
        h: enemySize,
        vel: velDemo,
      });
    }

    if (demoAsteroidi.length > 0) {
      const piuVicino = demoAsteroidi.reduce((minA, a) => (a.x < minA.x ? a : minA), demoAsteroidi[0]);
      demoPlayer.targetY = piuVicino.y + piuVicino.h / 2 - player.h / 2;
    } else {
      demoPlayer.targetY = (yMin + yMax) / 2 - player.h / 2 + Math.sin(nowMs / 500) * 70;
    }

    const cyDemo = demoPlayer.y + player.h / 2;
    const targetCy = demoPlayer.targetY + player.h / 2;
    const diffY = targetCy - cyDemo;
    if (Math.abs(diffY) > 2) {
      demoPlayer.y += Math.max(-5, Math.min(5, diffY * 0.14));
    }
    demoPlayer.y = Math.max(yMin - player.h / 2, Math.min(yMax - player.h / 2, demoPlayer.y));

    if (nowMs >= demoSparoTimerMs) {
      demoSparoTimerMs = nowMs + 290;
      demoProiettili.push({
        x: demoPlayer.x + player.w,
        y: demoPlayer.y + player.h / 2 - 3,
        w: 15,
        h: 6,
      });
    }

    const velP = Math.max(11, Math.round(11 * scalaW));
    demoProiettili = demoProiettili.filter((p) => {
      p.x += velP;
      return p.x <= width;
    });

    const astOk = [];
    for (const ast of demoAsteroidi) {
      ast.x -= ast.vel;
      if (ast.x + ast.w < 0) continue;

      const hbAst = hitboxSprite(ast, nemicoImg, 0.16, 0.16);
      let colpito = false;
      const nuoviP = [];
      for (const p of demoProiettili) {
        if (!colpito && rectsCollide(hbAst, p)) {
          generaEffettiDemo(p.x + p.w / 2, p.y + p.h / 2);
          colpito = true;
        } else {
          nuoviP.push(p);
        }
      }
      demoProiettili = nuoviP;
      if (!colpito) astOk.push(ast);
    }
    demoAsteroidi = astOk;

    disegnaSfondo();
    disegnaImmagineAdattata(playerImg, { x: demoPlayer.x, y: demoPlayer.y, w: player.w, h: player.h });

    ctx.fillStyle = "rgb(0, 255, 255)";
    for (const p of demoProiettili) {
      ctx.fillRect(p.x, p.y, p.w, p.h);
    }

    for (const ast of demoAsteroidi) {
      disegnaImmagineAdattata(nemicoImg, ast, "#ff4444");
    }

    const nuoviFlash = [];
    for (const fl of demoFlash) {
      const prog = 1 - fl.vita / fl.maxVita;
      const raggio = Math.max(4, fl.raggio * (0.4 + 0.6 * prog));
      const alpha = Math.max(0, 0.82 * (fl.vita / fl.maxVita));
      ctx.fillStyle = `rgba(255, 250, 210, ${alpha})`;
      ctx.beginPath();
      ctx.arc(fl.x, fl.y, raggio, 0, Math.PI * 2);
      ctx.fill();
      fl.vita -= 1;
      if (fl.vita > 0) nuoviFlash.push(fl);
    }
    demoFlash = nuoviFlash;

    const nuovePt = [];
    for (const pt of demoParticelle) {
      const alpha = Math.max(0, Math.min(1, pt.vita / pt.maxVita));
      ctx.save();
      ctx.globalAlpha = alpha;
      ctx.fillStyle = pt.colore;
      ctx.beginPath();
      ctx.arc(pt.x, pt.y, pt.raggio, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
      pt.x += pt.vx;
      pt.y += pt.vy;
      pt.vx *= 0.94;
      pt.vy *= 0.94;
      pt.vita -= 1;
      if (pt.vita > 0) nuovePt.push(pt);
    }
    demoParticelle = nuovePt;
  }

  // --- UI & SCHERMATE ---
  function disegnaBottoneStile(rect, testo, attivo, mousePos, fontSizeBase = 22, evidenziato = false, coloreAccento = "#00ffff") {
    const hover = pointInRect(mousePos.x, mousePos.y, rect);
    let sfondo = hover ? "rgb(35, 65, 95)" : "rgb(18, 32, 52)";
    let bordo = hover ? coloreAccento : "rgb(90, 175, 210)";
    let spessore = 2;

    if (evidenziato) {
      sfondo = hover ? "rgb(45, 75, 110)" : "rgb(28, 52, 82)";
      bordo = coloreAccento;
      spessore = 3;
    }

    ctx.fillStyle = sfondo;
    ctx.strokeStyle = bordo;
    ctx.lineWidth = spessore;
    ctx.beginPath();
    ctx.roundRect(rect.x, rect.y, rect.w, rect.h, 8);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = attivo ? "#ffffff" : "rgb(175, 185, 195)";
    ctx.font = fontSpec(fontSizeBase);
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(testo, rect.x + rect.w / 2, rect.y + rect.h / 2 + 1);
  }

  function disegnaCorona(cx, cy, scala = 1.0) {
    const w = Math.max(14, Math.round(20 * scala));
    const h = Math.max(10, Math.round(13 * scala));
    const x0 = cx - w / 2;
    const y0 = cy - h / 2;
    const x1 = cx + w / 2;
    const y1 = cy + h / 2;
    const xm = cx;
    const ym = y0 + Math.max(3, Math.round(4 * scala));

    ctx.beginPath();
    ctx.moveTo(x0, y1);
    ctx.lineTo(x0, y0);
    ctx.lineTo(x0 + (xm - x0) / 2, ym);
    ctx.lineTo(xm, y0);
    ctx.lineTo(xm + (x1 - xm) / 2, ym);
    ctx.lineTo(x1, y0);
    ctx.lineTo(x1, y1);
    ctx.closePath();

    ctx.fillStyle = "rgb(255, 215, 0)";
    ctx.fill();
    ctx.strokeStyle = "rgb(255, 250, 170)";
    ctx.lineWidth = 2;
    ctx.stroke();
  }

  function disegnaCampoLogin(rect, label, valore, attivo, mousePos, nowMs, mascheraPassword = false, bordoAttivo = "#00ffff") {
    ctx.fillStyle = "rgb(255, 215, 0)";
    ctx.font = fontSpec(16);
    ctx.textAlign = "left";
    ctx.textBaseline = "bottom";
    ctx.fillText(label, rect.x, rect.y - 4);

    const hover = pointInRect(mousePos.x, mousePos.y, rect);
    ctx.fillStyle = attivo || hover ? "rgb(22, 42, 66)" : "rgb(14, 26, 44)";
    ctx.strokeStyle = attivo ? bordoAttivo : hover ? "rgb(120, 200, 230)" : "rgb(80, 145, 180)";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.roundRect(rect.x, rect.y, rect.w, rect.h, 8);
    ctx.fill();
    ctx.stroke();

    const mostrato = mascheraPassword ? "*".repeat(valore.length) : valore;
    const cursore = attivo && Math.floor(nowMs / 450) % 2 === 0 ? "_" : "";

    ctx.save();
    ctx.beginPath();
    ctx.rect(rect.x + 6, rect.y + 2, rect.w - 12, rect.h - 4);
    ctx.clip();
    ctx.fillStyle = "#ffffff";
    ctx.font = fontSpec(16);
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    ctx.fillText(mostrato + cursore, rect.x + 10, rect.y + rect.h / 2 + 1);
    ctx.restore();
  }

  function disegnaSchermataLogin(nowMs, mousePos) {
    aggiornaEDisegnaSfondoDemo(nowMs);
    ctx.fillStyle = "rgba(5, 12, 24, 0.61)";
    ctx.fillRect(0, 0, width, height);

    const logo = disegnaLogoSuperiore();

    const eLogin = modalitaAuth === "login";
    const coloreMod = eLogin ? "#00ffff" : "rgb(255, 200, 0)";
    ctx.fillStyle = coloreMod;
    ctx.font = fontSpec(24);
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(eLogin ? "MODALITA: ACCEDI" : "MODALITA: REGISTRATI", width / 2, logo.y + logo.h + 18);

    disegnaCampoLogin(
      rectLoginUserBox,
      "NOME UTENTE",
      loginUsernameInput,
      campoLoginAttivo === "username",
      mousePos,
      nowMs,
      false,
      coloreMod
    );
    disegnaCampoLogin(
      rectLoginPassBox,
      "PASSWORD",
      loginPasswordInput,
      campoLoginAttivo === "password",
      mousePos,
      nowMs,
      true,
      coloreMod
    );

    disegnaBottoneStile(rectBtnLoginAccedi, "Accedi", true, mousePos, 16, eLogin, "#00ffff");
    disegnaBottoneStile(rectBtnLoginRegistrati, "Registrati", true, mousePos, 16, !eLogin, "rgb(255, 200, 0)");
    disegnaBottoneStile(rectBtnLoginGuest, "Guest (Mandingo)", true, mousePos, 16);
    disegnaBottoneStile(rectBtnLoginReset, "Pulisci Campi", true, mousePos, 16);

    if (messaggioLogin) {
      ctx.fillStyle = messaggioLoginErrore ? "rgb(255, 75, 95)" : "rgb(0, 255, 180)";
      ctx.font = fontSpec(16);
      ctx.textAlign = "center";
      ctx.fillText(messaggioLogin, width / 2, rectBtnLoginGuest.y + rectBtnLoginGuest.h + 18);
    }

    if (!localStorageDisponibile) {
      ctx.fillStyle = "rgb(255, 200, 0)";
      ctx.font = fontSpec(13);
      ctx.textAlign = "center";
      ctx.fillText("Nota: salvataggio attivo in memoria di sessione", width / 2, height - 46);
    }

    ctx.fillStyle = "rgb(220, 240, 255)";
    ctx.font = fontSpec(18);
    ctx.textAlign = "center";
    ctx.fillText("Creato da Matteo Pulvirenti", width / 2, height - 22);
  }

  function disegnaSchermataRecord(mousePos) {
    ctx.fillStyle = "rgba(5, 12, 24, 0.84)";
    ctx.fillRect(0, 0, width, height);

    ctx.fillStyle = "rgb(255, 215, 0)";
    ctx.font = fontSpec(36);
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("CLASSIFICA RECORD UTENTI", width / 2, 42);

    const classifica = ottieniClassificaOrdinata();
    const yTop = 86;
    const yBottom = rectBtnChiudiRecord.y - 14;
    const areaH = Math.max(80, yBottom - yTop);
    const rigaH = 34;
    const maxRighe = Math.max(1, Math.floor(areaH / rigaH));

    if (classifica.length === 0) {
      ctx.fillStyle = "rgb(190, 215, 235)";
      ctx.font = fontSpec(24);
      ctx.fillText("Nessun record presente.", width / 2, yTop + areaH / 2);
    } else {
      ctx.font = fontSpec(16);
      for (let idx = 0; idx < Math.min(maxRighe, classifica.length); idx++) {
        const voce = classifica[idx];
        const yRiga = yTop + idx * rigaH + rigaH / 2;
        const eAttivo =
          !isGuest && utenteAttivo && chiaveNomeUtente(utenteAttivo) === chiaveNomeUtente(voce.nome);
        ctx.fillStyle = eAttivo ? "rgb(0, 255, 200)" : "rgb(240, 248, 255)";
        const scoreStr = String(voce.record_score).padStart(4, "0");
        const testoRiga = `${idx + 1}. ${voce.nome}  —  SCORE: ${scoreStr}  |  MAX WAVE: ${voce.record_wave}`;
        ctx.fillText(testoRiga, width / 2, yRiga);
        if (idx === 0) {
          const misura = ctx.measureText(testoRiga).width;
          disegnaCorona(width / 2 + misura / 2 + 18, yRiga, 1.0);
        }
      }
    }

    disegnaBottoneStile(rectBtnChiudiRecord, "Indietro", true, mousePos, 22);
  }

  function disegnaBoxNomeUtenteBassoDestra(nowMs, mousePos) {
    const etichetta = editUtenteBassoAttivo
      ? "UTENTE (INVIO)"
      : isGuest
      ? "UTENTE"
      : "UTENTE (CLICCA)";
    ctx.fillStyle = "rgb(255, 215, 0)";
    ctx.font = fontSpec(16);
    ctx.textAlign = "left";
    ctx.textBaseline = "bottom";
    ctx.fillText(etichetta, rectBoxUtente.x, rectBoxUtente.y - 4);

    const hover = pointInRect(mousePos.x, mousePos.y, rectBoxUtente);
    ctx.fillStyle = editUtenteBassoAttivo || (hover && !isGuest) ? "rgb(22, 42, 66)" : "rgb(14, 26, 44)";
    ctx.strokeStyle = editUtenteBassoAttivo
      ? "#00ffff"
      : hover && !isGuest
      ? "rgb(120, 200, 230)"
      : "rgb(80, 145, 180)";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.roundRect(rectBoxUtente.x, rectBoxUtente.y, rectBoxUtente.w, rectBoxUtente.h, 8);
    ctx.fill();
    ctx.stroke();

    let mostrato = utenteAttivo || "Mandingo";
    if (editUtenteBassoAttivo && !isGuest) {
      const cursore = Math.floor(nowMs / 450) % 2 === 0 ? "_" : "";
      mostrato = inputUtenteBasso + cursore;
    }

    ctx.save();
    ctx.beginPath();
    ctx.rect(rectBoxUtente.x + 6, rectBoxUtente.y + 2, rectBoxUtente.w - 12, rectBoxUtente.h - 4);
    ctx.clip();
    ctx.fillStyle = "#ffffff";
    ctx.font = fontSpec(16);
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    ctx.fillText(mostrato, rectBoxUtente.x + 10, rectBoxUtente.y + rectBoxUtente.h / 2 + 1);
    ctx.restore();

    if (messaggioUtenteBasso) {
      ctx.fillStyle = messaggioUtenteBassoErrore ? "rgb(255, 75, 95)" : "rgb(0, 255, 180)";
      ctx.font = fontSpec(16);
      ctx.textAlign = "left";
      ctx.textBaseline = "top";
      ctx.fillText(messaggioUtenteBasso, rectBoxUtente.x, rectBoxUtente.y + rectBoxUtente.h + 4);
    }
  }

  function disegnaSchermataIniziale(nowMs, mousePos) {
    aggiornaEDisegnaSfondoDemo(nowMs);
    ctx.fillStyle = "rgba(5, 12, 24, 0.51)";
    ctx.fillRect(0, 0, width, height);

    if (mostraSchermataRecord) {
      disegnaSchermataRecord(mousePos);
      return;
    }

    const logo = disegnaLogoSuperiore();

    const [recS, recW] = ottieniRecordUtenteAttivo();
    const etichUtente = utenteAttivo || "Mandingo";
    const recStr =
      recS === null
        ? `UTENTE: ${etichUtente} (GUEST)   |   RECORD: ---`
        : `UTENTE: ${etichUtente}   |   RECORD: ${String(recS).padStart(4, "0")}   |   MAX WAVE: ${recW}`;

    ctx.fillStyle = "rgb(255, 215, 0)";
    ctx.font = fontSpec(16);
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(recStr, width / 2, logo.y + logo.h + 16);

    const statoMusica = musicaAttiva ? "ON" : "OFF";
    const statoEffetti = effettiAttivi ? "ON" : "OFF";

    disegnaBottoneStile(rectBtnGioca, "Gioca", true, mousePos, 28);
    disegnaBottoneStile(rectBtnMenuRecord, "Record", true, mousePos, 22);
    disegnaBottoneStile(rectBtnMenuMusica, `Musica: ${statoMusica}`, musicaAttiva, mousePos, 22);
    disegnaBottoneStile(rectBtnMenuEffetti, `Effetti sonori: ${statoEffetti}`, effettiAttivi, mousePos, 22);
    disegnaBottoneStile(rectBtnMenuLogout, "Logout", true, mousePos, 22);

    disegnaBoxNomeUtenteBassoDestra(nowMs, mousePos);

    ctx.fillStyle = "rgb(220, 240, 255)";
    ctx.font = fontSpec(18);
    ctx.textAlign = "center";
    ctx.fillText("Creato da Matteo Pulvirenti", width / 2, height - 22);
  }

  function disegnaSchermataPausa(nowMs, mousePos) {
    ctx.fillStyle = "rgba(5, 12, 24, 0.76)";
    ctx.fillRect(0, 0, width, height);

    const logo = disegnaLogoSuperiore();

    const [recS, recW] = ottieniRecordUtenteAttivo();
    const scoreStr = String(score).padStart(4, "0");
    const recStr =
      recS === null
        ? `${utenteAttivo || "Mandingo"} (GUEST) — RECORD: ---`
        : `${utenteAttivo} — RECORD: ${String(recS).padStart(4, "0")} | MAX WAVE: ${recW}`;

    const centroInfoY = (logo.y + logo.h + rectBtnContinua.y) / 2;

    ctx.fillStyle = "rgb(255, 200, 0)";
    ctx.font = fontSpec(24);
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(`WAVE: ${ondata}   |   SCORE: ${scoreStr}`, width / 2, centroInfoY - 26);

    ctx.fillStyle = "rgb(255, 215, 0)";
    ctx.font = fontSpec(16);
    ctx.fillText(recStr, width / 2, centroInfoY);

    const alphaPausa = Math.max(0, Math.min(1, 0.5 + 0.5 * Math.sin(nowMs * 0.006)));
    ctx.save();
    ctx.globalAlpha = alphaPausa;
    ctx.fillStyle = "#00ffff";
    ctx.font = fontSpec(20);
    ctx.fillText("PAUSA", width / 2, centroInfoY + 28);
    ctx.restore();

    const statoMusica = musicaAttiva ? "ON" : "OFF";
    const statoEffetti = effettiAttivi ? "ON" : "OFF";

    disegnaBottoneStile(rectBtnContinua, "Continua", true, mousePos, 22);
    disegnaBottoneStile(rectBtnMusica, `Musica: ${statoMusica}`, musicaAttiva, mousePos, 22);
    disegnaBottoneStile(rectBtnEffetti, `Effetti sonori: ${statoEffetti}`, effettiAttivi, mousePos, 22);
    disegnaBottoneStile(rectBtnMenu, "Menù Principale", true, mousePos, 22);
  }

  // --- INPUT ---
  const tastiPremuti = new Set();
  let mousePos = { x: width / 2, y: height / 2 };

  canvas.addEventListener("mousemove", (e) => {
    const rect = canvas.getBoundingClientRect();
    mousePos = { x: e.clientX - rect.left, y: e.clientY - rect.top };
  });

  canvas.addEventListener("mousedown", (e) => {
    if (e.button !== 0) return;
    sbloccaEApplicaMusica();
    const rect = canvas.getBoundingClientRect();
    const clickPos = { x: e.clientX - rect.left, y: e.clientY - rect.top };
    const nowMs = performance.now();

    if (inSchermataLogin) {
      if (pointInRect(clickPos.x, clickPos.y, rectLoginUserBox)) {
        campoLoginAttivo = "username";
      } else if (pointInRect(clickPos.x, clickPos.y, rectLoginPassBox)) {
        campoLoginAttivo = "password";
      } else if (pointInRect(clickPos.x, clickPos.y, rectBtnLoginAccedi)) {
        effettuaLogin();
      } else if (pointInRect(clickPos.x, clickPos.y, rectBtnLoginRegistrati)) {
        effettuaRegistrazione();
      } else if (pointInRect(clickPos.x, clickPos.y, rectBtnLoginGuest)) {
        entraComeGuest();
      } else if (pointInRect(clickPos.x, clickPos.y, rectBtnLoginReset)) {
        loginUsernameInput = "";
        loginPasswordInput = "";
        impostaMessaggioLogin("", false);
      }
      return;
    }

    if (inMenuIniziale) {
      if (mostraSchermataRecord) {
        if (pointInRect(clickPos.x, clickPos.y, rectBtnChiudiRecord)) {
          mostraSchermataRecord = false;
        }
        return;
      }

      if (pointInRect(clickPos.x, clickPos.y, rectBoxUtente)) {
        if (isGuest) {
          impostaMessaggioUtenteBasso("Guest non modificabile", true);
        } else {
          editUtenteBassoAttivo = true;
          inputUtenteBasso = utenteAttivo || "";
          impostaMessaggioUtenteBasso("", false);
        }
        return;
      } else if (editUtenteBassoAttivo) {
        confermaCambioNomeBassoDestra();
        editUtenteBassoAttivo = false;
      }

      if (pointInRect(clickPos.x, clickPos.y, rectBtnGioca)) {
        avviaPartitaDaMenu(nowMs);
      } else if (pointInRect(clickPos.x, clickPos.y, rectBtnMenuRecord)) {
        aggiornaRecordSeNecessario();
        mostraSchermataRecord = true;
      } else if (pointInRect(clickPos.x, clickPos.y, rectBtnMenuMusica)) {
        musicaAttiva = !musicaAttiva;
        sbloccaEApplicaMusica();
      } else if (pointInRect(clickPos.x, clickPos.y, rectBtnMenuEffetti)) {
        effettiAttivi = !effettiAttivi;
      } else if (pointInRect(clickPos.x, clickPos.y, rectBtnMenuLogout)) {
        effettuaLogout();
      }
      return;
    }

    if (inPausa) {
      if (pointInRect(clickPos.x, clickPos.y, rectBtnContinua)) {
        disattivaPausa(nowMs);
      } else if (pointInRect(clickPos.x, clickPos.y, rectBtnMusica)) {
        musicaAttiva = !musicaAttiva;
        sbloccaEApplicaMusica();
      } else if (pointInRect(clickPos.x, clickPos.y, rectBtnEffetti)) {
        effettiAttivi = !effettiAttivi;
      } else if (pointInRect(clickPos.x, clickPos.y, rectBtnMenu)) {
        tornaAlMenuPrincipale();
      }
      return;
    }

    if (gameOver) {
      if (pointInRect(clickPos.x, clickPos.y, rectBtnGameoverMenu)) {
        tornaAlMenuPrincipale();
      }
    }
  });

  window.addEventListener("keydown", (e) => {
    sbloccaEApplicaMusica();
    const nowMs = performance.now();

    if (["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Space", "Tab"].includes(e.code)) {
      e.preventDefault();
    }

    if (inSchermataLogin) {
      if (e.code === "Tab") {
        campoLoginAttivo = campoLoginAttivo === "username" ? "password" : "username";
      } else if (e.code === "Enter") {
        if (modalitaAuth === "register") effettuaRegistrazione();
        else effettuaLogin();
      } else if (e.code === "Backspace") {
        if (campoLoginAttivo === "username") loginUsernameInput = loginUsernameInput.slice(0, -1);
        else loginPasswordInput = loginPasswordInput.slice(0, -1);
      } else if (e.key && e.key.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey) {
        if (campoLoginAttivo === "username" && loginUsernameInput.length < 18) {
          loginUsernameInput += e.key;
        } else if (campoLoginAttivo === "password" && loginPasswordInput.length < 32) {
          loginPasswordInput += e.key;
        }
      }
      return;
    }

    if (inMenuIniziale) {
      if (mostraSchermataRecord) {
        if (e.code === "Enter" || e.code === "Space" || e.code === "Escape") {
          mostraSchermataRecord = false;
        }
        return;
      }

      if (editUtenteBassoAttivo) {
        if (e.code === "Enter") {
          confermaCambioNomeBassoDestra();
          editUtenteBassoAttivo = false;
        } else if (e.code === "Escape") {
          editUtenteBassoAttivo = false;
          inputUtenteBasso = utenteAttivo || "";
        } else if (e.code === "Backspace") {
          inputUtenteBasso = inputUtenteBasso.slice(0, -1);
        } else if (e.key && e.key.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey) {
          if (inputUtenteBasso.length < 18) inputUtenteBasso += e.key;
        }
        return;
      }

      if (e.code === "Enter" || e.code === "Space") {
        avviaPartitaDaMenu(nowMs);
      }
      return;
    }

    if (e.code === "KeyP" && !gameOver) {
      if (inPausa) disattivaPausa(nowMs);
      else attivaPausa(nowMs);
      return;
    }

    if (gameOver) {
      if (e.code === "KeyR") resetGioco(nowMs);
      else if (e.code === "KeyM" || e.code === "Escape") tornaAlMenuPrincipale();
      return;
    }

    if (!inPausa && !e.repeat && e.code === "Space") {
      sparaGiocatore();
    }

    tastiPremuti.add(e.code);
  });

  window.addEventListener("keyup", (e) => {
    tastiPremuti.delete(e.code);
  });

  // --- LOOP PRINCIPALE ---
  ricalcolaLayout();

  function loop(nowMs) {
    if (inSchermataLogin) {
      disegnaSchermataLogin(nowMs, mousePos);
      requestAnimationFrame(loop);
      return;
    }

    if (inMenuIniziale) {
      disegnaSchermataIniziale(nowMs, mousePos);
      requestAnimationFrame(loop);
      return;
    }

    if (!gameOver && !inPausa) {
      if (scudoAttivo && nowMs >= scudoFineMs) scudoAttivo = false;
      if (triploAttivo && nowMs >= triploFineMs) triploAttivo = false;
      if (bombeAttive && nowMs >= bombeFineMs) bombeAttive = false;
      if (slowAttivo && nowMs >= slowFineMs) slowAttivo = false;

      const moltNemici = slowAttivo ? FATTORE_SLOW : 1.0;

      if (!intertempoWave && score >= sogliaProssimaOndata) {
        intertempoWave = true;
        fineIntertempoMs = nowMs + PAUSA_TRA_WAVE_MS;
      }

      if (intertempoWave && nowMs >= fineIntertempoMs) {
        intertempoWave = false;
        ondata += 1;
        aggiornaRecordSeNecessario();
        mostraAvvisoOndata = 120;
        const durataWave = Math.min(220, 100 + (ondata - 1) * 20);
        sogliaProssimaOndata += durataWave;
        spawnDelayMs = Math.max(360, 800 - (ondata - 1) * 55);
        ultimoSpawnAsteroideMs = nowMs;
      }

      if (!intertempoWave) {
        if (nowMs - ultimoSpawnAsteroideMs >= spawnDelayMs) {
          ultimoSpawnAsteroideMs = nowMs;
          spawnAsteroide();
        }
        if (nowMs - ultimoSpawnBonusMs >= 7500) {
          ultimoSpawnBonusMs = nowMs;
          if (bonusList.length < 2) spawnBonus();
        }
      }

      if ((tastiPremuti.has("ArrowLeft") || tastiPremuti.has("KeyA")) && player.x > 0) {
        player.x -= player.speed;
      }
      if ((tastiPremuti.has("ArrowRight") || tastiPremuti.has("KeyD")) && player.x + player.w < width) {
        player.x += player.speed;
      }
      if ((tastiPremuti.has("ArrowUp") || tastiPremuti.has("KeyW")) && player.y > margineAlto) {
        player.y -= player.speed;
      }
      if (
        (tastiPremuti.has("ArrowDown") || tastiPremuti.has("KeyS")) &&
        player.y + player.h < height - margineBasso
      ) {
        player.y += player.speed;
      }

      proiettili = proiettili.filter((p) => {
        p.x += 10;
        p.y += p.vy;
        return p.x <= width && p.y >= margineAlto && p.y + p.h <= height - margineBasso;
      });

      const bombeRimaste = [];
      for (const b of bombeSparate) {
        b.x += 9;
        const colpito = asteroidi.some((ast) => rectsCollide(b, hitboxSprite(ast, nemicoImg, 0.16, 0.16)));
        if (colpito) {
          faiEsplodereBomba(b.x + b.w / 2, b.y + b.h / 2);
        } else if (b.x + b.w >= width) {
          faiEsplodereBomba(width - 4, b.y + b.h / 2);
        } else if (b.y < margineAlto || b.y + b.h > height - margineBasso) {
          faiEsplodereBomba(b.x + b.w / 2, b.y + b.h / 2);
        } else {
          bombeRimaste.push(b);
        }
      }
      bombeSparate = bombeRimaste;

      const hitboxPlayer = hitboxSprite(player, playerImg, 0.24, 0.20);

      const bonusRimasti = [];
      for (const b of bonusList) {
        b.x -= Math.max(1, Math.round(b.vx * moltNemici));
        if (b.x + b.w < 0) continue;
        if (rectsCollide(b, hitboxPlayer)) {
          if (b.tipo === "scudo") {
            scudoAttivo = true;
            scudoFineMs = nowMs + DURATA_SCUDO;
          } else if (b.tipo === "triplo") {
            triploAttivo = true;
            triploFineMs = nowMs + DURATA_TRIPLO;
          } else if (b.tipo === "slow") {
            slowAttivo = true;
            slowFineMs = nowMs + DURATA_SLOW;
          } else if (b.tipo === "bomba") {
            bombeAttive = true;
            bombeFineMs = nowMs + DURATA_BOMBE;
          }
        } else {
          bonusRimasti.push(b);
        }
      }
      bonusList = bonusRimasti;

      const astRimasti = [];
      for (const ast of asteroidi) {
        ast.x -= Math.max(1, Math.round(ast.vel * moltNemici));
        if (ast.y < margineAlto) ast.y = margineAlto;
        if (ast.y + ast.h > height - margineBasso) ast.y = height - margineBasso - ast.h;

        const hbAst = hitboxSprite(ast, nemicoImg, 0.18, 0.18);

        if (hbAst.x + hbAst.w < 0) {
          score += 1;
          aggiornaRecordSeNecessario();
          aggiungiPopupPunteggio(28, hbAst.y + hbAst.h / 2, 1, "rgb(180, 220, 255)");
          continue;
        }

        if (rectsCollide(hbAst, hitboxPlayer)) {
          if (scudoAttivo) {
            scudoAttivo = false;
            scudoFineMs = 0;
            generaEffettiColpo(hbAst.x + hbAst.w / 2, hbAst.y + hbAst.h / 2, "rgb(130, 225, 255)", 16, 42);
            continue;
          } else {
            aggiornaRecordSeNecessario();
            gameOver = true;
            astRimasti.push(ast);
            continue;
          }
        }

        let colpito = false;
        const nuoviP = [];
        for (const p of proiettili) {
          if (!colpito && rectsCollide(hbAst, p)) {
            score += 10;
            aggiornaRecordSeNecessario();
            generaEffettiColpo(p.x + p.w / 2, p.y + p.h / 2);
            aggiungiPopupPunteggio(hbAst.x + hbAst.w / 2, hbAst.y, 10);
            colpito = true;
          } else {
            nuoviP.push(p);
          }
        }
        proiettili = nuoviP;
        if (!colpito) astRimasti.push(ast);
      }
      asteroidi = astRimasti;
    }

    // --- DISEGNO PRINCIPALE ---
    disegnaSfondo();

    if (slowAttivo && !gameOver) {
      ctx.fillStyle = "rgba(70, 140, 255, 0.10)";
      ctx.fillRect(0, 0, width, height);
    }

    const attivoAnim = !gameOver && !inPausa;
    disegnaLineaLaserSuperiore(margineAlto, nowMs, attivoAnim);
    const logo = disegnaLogoSuperiore();

    const [recS, recW] = ottieniRecordUtenteAttivo();
    const etichUtente = utenteAttivo || "Mandingo";
    const bestStr =
      recS === null
        ? `${etichUtente} | BEST: ---`
        : `${etichUtente} | BEST: ${String(recS).padStart(4, "0")} | W${recW}`;

    ctx.fillStyle = "#00ffff";
    ctx.font = fontSpec(24);
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    const scoreTxt = `SCORE: ${String(score).padStart(4, "0")}`;
    ctx.fillText(scoreTxt, 20, logo.cy);
    const scoreW = ctx.measureText(scoreTxt).width;

    ctx.fillStyle = "rgb(255, 215, 0)";
    ctx.font = fontSpec(16);
    ctx.fillText(bestStr, 20 + scoreW + 12, logo.cy);

    ctx.fillStyle = "rgb(255, 200, 0)";
    ctx.font = fontSpec(24);
    ctx.textAlign = "right";
    ctx.fillText(`WAVE: ${ondata}`, width - 20, logo.cy);

    if (!gameOver) {
      disegnaEsplosioni(attivoAnim);

      for (const b of bonusList) {
        disegnaPallinaBonus(b);
      }

      const imgPlayer = scudoAttivo && scudoImg.loaded ? scudoImg : playerImg;
      disegnaImmagineAdattata(imgPlayer, player);
      if (scudoAttivo) disegnaScudoSuGiocatore(player);

      ctx.fillStyle = "#00ffff";
      for (const p of proiettili) {
        ctx.fillRect(p.x, p.y, p.w, p.h);
      }

      for (const b of bombeSparate) {
        disegnaBombaSparata(b);
      }

      for (const ast of asteroidi) {
        disegnaImmagineAdattata(nemicoImg, ast, "#ff4444");
      }

      aggiornaEDisegnaEffetti(attivoAnim);

      if (!inPausa) {
        let yTimer = margineAlto + 8;
        ctx.font = fontSpec(16);
        ctx.textAlign = "left";
        ctx.textBaseline = "top";

        if (scudoAttivo) {
          const sec = Math.max(0, (scudoFineMs - nowMs) / 1000).toFixed(1);
          ctx.fillStyle = "rgb(150, 240, 255)";
          ctx.fillText(`SCUDO: ${sec}s`, 16, yTimer);
          yTimer += 22;
        }
        if (triploAttivo) {
          const sec = Math.max(0, (triploFineMs - nowMs) / 1000).toFixed(1);
          ctx.fillStyle = "rgb(255, 215, 0)";
          ctx.fillText(`TRIPLO SPARO [3]: ${sec}s`, 16, yTimer);
          yTimer += 22;
        }
        if (slowAttivo) {
          const sec = Math.max(0, (slowFineMs - nowMs) / 1000).toFixed(1);
          ctx.fillStyle = "rgb(130, 195, 255)";
          ctx.fillText(`SLOW-MO [S]: ${sec}s`, 16, yTimer);
          yTimer += 22;
        }
        if (bombeAttive) {
          const sec = Math.max(0, (bombeFineMs - nowMs) / 1000).toFixed(1);
          ctx.fillStyle = "rgb(255, 120, 40)";
          ctx.fillText(`BOMBE: ${sec}s`, 16, yTimer);
        }

        ctx.textAlign = "center";
        if (intertempoWave) {
          const secAtt = Math.max(0, (fineIntertempoMs - nowMs) / 1000).toFixed(1);
          ctx.fillStyle = "rgb(255, 200, 0)";
          ctx.font = fontSpec(36);
          ctx.fillText(`// PROSSIMA WAVE IN ${secAtt}s //`, width / 2, margineAlto + 12);
        } else if (mostraAvvisoOndata > 0) {
          ctx.fillStyle = "rgb(0, 255, 180)";
          ctx.font = fontSpec(36);
          ctx.fillText(`// WAVE ${ondata} //`, width / 2, margineAlto + 12);
          mostraAvvisoOndata -= 1;
        }
      } else {
        disegnaSchermataPausa(nowMs, mousePos);
      }
    } else {
      aggiornaEDisegnaEffetti(false);
      const goRecStr =
        recS === null
          ? `${etichUtente} (GUEST) — RECORD: ---`
          : `${etichUtente} — RECORD SCORE: ${String(recS).padStart(4, "0")} | MAX WAVE: ${recW}`;

      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillStyle = "rgb(255, 50, 80)";
      ctx.font = fontSpec(44);
      ctx.fillText("MARLON TI HA PRESO - GAME OVER", width / 2, height / 2 - 76);

      ctx.fillStyle = "#00ffff";
      ctx.font = fontSpec(24);
      ctx.fillText(`PUNTEGGIO FINALE: ${score} | ONDATA: ${ondata}`, width / 2, height / 2 - 18);

      ctx.fillStyle = "rgb(255, 215, 0)";
      ctx.font = fontSpec(16);
      ctx.fillText(goRecStr, width / 2, height / 2 + 16);

      ctx.fillStyle = "rgb(200, 200, 200)";
      ctx.font = fontSpec(22);
      ctx.fillText("[ PREMI R PER RIAVVIARE IL SISTEMA ]", width / 2, height / 2 + 56);

      disegnaBottoneStile(rectBtnGameoverMenu, "Menù Principale", true, mousePos, 22);
    }

    requestAnimationFrame(loop);
  }

  requestAnimationFrame(loop);
})();