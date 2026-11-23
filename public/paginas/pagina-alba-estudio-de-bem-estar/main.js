import * as THREE from "three";

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const reduzidoSO = matchMedia("(prefers-reduced-motion: reduce)").matches;
const guarda = {
  ler(k, d) { try { const v = localStorage.getItem(k); return v == null ? d : JSON.parse(v); } catch { return d; } },
  gravar(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* sem armazenamento */ } },
};

/* ---------- estado ---------- */
let movimento = guarda.ler("alba.mov", !reduzidoSO);
let cena = guarda.ler("alba.cena", 0);
$("#mov").checked = movimento;

/* ---------- cenas de cor ---------- */
const CENAS = ["Névoa verde", "Azul lunar", "Cobre ao amanhecer"];
function aplicaCena() { document.body.dataset.scene = String(cena); $("#cenaNome").textContent = CENAS[cena]; }
$("#cena").addEventListener("click", () => { cena = (cena + 1) % CENAS.length; guarda.gravar("alba.cena", cena); aplicaCena(); });
aplicaCena();
$("#mov").addEventListener("change", (e) => { movimento = e.target.checked; guarda.gravar("alba.mov", movimento); document.documentElement.dataset.mov = movimento ? "on" : "off"; });
document.documentElement.dataset.mov = movimento ? "on" : "off";

/* ---------- atmosfera (parallax do céu) ---------- */
(function atmosfera() {
  const el = $("#atm"); const s = { x: 0, y: 0, scroll: 0, t: 0 }; const o = { x: 0, y: 0, scroll: 0 };
  addEventListener("pointermove", (e) => { if (e.pointerType === "touch") return; o.x = (e.clientX / innerWidth) * 2 - 1; o.y = (e.clientY / innerHeight) * 2 - 1; }, { passive: true });
  document.documentElement.addEventListener("pointerleave", () => { o.x = 0; o.y = 0; });
  const rola = () => { o.scroll = Math.min(scrollY, 1400) / 1400; }; addEventListener("scroll", rola, { passive: true }); rola();
  let ant = null;
  (function f(t) {
    requestAnimationFrame(f); if (document.hidden) { ant = null; return; }
    const dt = ant === null ? 0 : Math.min((t - ant) / 1000, 0.05); ant = t;
    const on = movimento; if (on) s.t += dt;
    const k = -Math.expm1(-dt * 2.4);
    s.x += ((on ? o.x : 0) - s.x) * k; s.y += ((on ? o.y : 0) - s.y) * k; s.scroll += ((on ? o.scroll : 0) - s.scroll) * k;
    const u = on ? Math.sin(s.t * 0.09) * 12 : 0, d = on ? Math.cos(s.t * 0.07) * 7 : 0;
    el.style.setProperty("--sky-x", (s.x * -19 + u).toFixed(2) + "px");
    el.style.setProperty("--sky-y", (s.y * -13 + d - s.scroll * 32).toFixed(2) + "px");
    el.style.setProperty("--mist-x", (s.x * 28 - u * 1.7).toFixed(2) + "px");
    el.style.setProperty("--mist-y", (s.y * 18 - d + s.scroll * 24).toFixed(2) + "px");
    el.style.setProperty("--light-x", (56 + s.x * 14).toFixed(2) + "%");
    el.style.setProperty("--light-y", (38 + s.y * 15).toFixed(2) + "%");
  })(0);
})();

/* ---------- revelar ao rolar ---------- */
const io = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) { e.target.dataset.revealed = "true"; io.unobserve(e.target); } }), { threshold: 0.07 });
$$(".card,.rituais__cab,.pratica,.momentos,.divisor").forEach((el, i) => { el.dataset.reveal = "true"; el.style.setProperty("--d", (i % 3) * 70 + "ms"); io.observe(el); });

/* ---------- gráficos de exemplo ---------- */
$("#barras").innerHTML = Array.from({ length: 24 }, (_, i) => { const h = 34 + ((i * 37) % 53); const acc = [4, 9, 10, 15, 16, 20].includes(i); return `<i class="${acc ? "a" : ""}" style="height:${h}%"></i>`; }).join("");
(function spark() {
  const pts = [8, 12, 9, 22, 18, 30, 26, 34, 31, 40, 38, 47, 44, 52]; const W = 200, H = 60;
  $("#spark").setAttribute("d", pts.map((v, i) => `${i ? "L" : "M"}${(i / (pts.length - 1)) * W},${H - v}`).join(" "));
})();

/* ---------- ANEL 3D (geometria própria, receita de luz do original) ---------- */
const ACAB = [
  { nome: "Titânio", cor: "#c3c6ca", sw: "linear-gradient(135deg,#f4f5f6,#7b8087 55%,#d9dcdf)", pulso: "#d8ecff", rug: 0.2 },
  { nome: "Prata polida", cor: "#e4e6e9", sw: "linear-gradient(135deg,#ffffff,#9aa0a7 55%,#eef0f2)", pulso: "#e6f2ff", rug: 0.1 },
  { nome: "Champanhe", cor: "#d9b887", sw: "linear-gradient(135deg,#f7e3bd,#9a7545 55%,#ecd2a4)", pulso: "#ffe2b0", rug: 0.16 },
  { nome: "Grafite", cor: "#555a61", sw: "linear-gradient(135deg,#9aa0a8,#23262b 55%,#6b7078)", pulso: "#bfe0ff", rug: 0.22 },
];
let acab = guarda.ler("alba.acab2", 0); if (!ACAB[acab]) acab = 0;
let corAlvo = new THREE.Color(ACAB[acab].cor), pulsoAlvo = new THREE.Color(ACAB[acab].pulso);
$("#finish").innerHTML = ACAB.map((a, i) => `<button type="button" aria-label="Acabamento ${a.nome}" aria-pressed="${i === acab}" class="${i === acab ? "selected" : ""}"><span style="background:${a.sw}"></span></button>`).join("");
$("#finishNome").textContent = ACAB[acab].nome;
$("#finish").addEventListener("click", (e) => {
  const b = e.target.closest("button"); if (!b) return; acab = $$("button", $("#finish")).indexOf(b);
  $$("button", $("#finish")).forEach((x, i) => { x.classList.toggle("selected", i === acab); x.setAttribute("aria-pressed", String(i === acab)); });
  $("#finishNome").textContent = ACAB[acab].nome; corAlvo.set(ACAB[acab].cor); pulsoAlvo.set(ACAB[acab].pulso); guarda.gravar("alba.acab2", acab);
});

const LS = { x: 0.24, y: -0.48, z: -0.22 };
const alvo = { ...LS }; const est = { manual: { ...LS }, phase: 0, vel: 0 };
let girando = movimento, arrastando = null, pulsoFator = 0;
const IS = (Math.PI * 2) / 24;
function setGirar(v) { girando = v; const b = $("#girar"); b.setAttribute("aria-pressed", String(v)); b.textContent = v ? "❚❚ Pausar" : "▶ Girar"; }
setGirar(movimento);
$("#girar").addEventListener("click", () => setGirar(!girando));
$("#mov").addEventListener("change", (e) => setGirar(e.target.checked));
$("#resetar").addEventListener("click", () => { const t = est.manual.y + est.phase; est.manual.y = t; est.phase = 0; est.vel = 0; Object.assign(alvo, LS, { y: LS.y + Math.PI * 2 * Math.round((t - LS.y) / (Math.PI * 2)) }); });

function estudio() {
  const s = new THREE.Scene();
  s.add(new THREE.Mesh(new THREE.SphereGeometry(30, 48, 24), new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false,
    vertexShader: "varying vec3 v;void main(){v=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}",
    fragmentShader: "varying vec3 v;void main(){float h=normalize(v).y;vec3 c=mix(vec3(.02,.028,.03),vec3(.5,.56,.58),smoothstep(-.1,1.,h));c+=vec3(.12,.1,.08)*smoothstep(.2,-.9,h);gl_FragColor=vec4(c,1.);}" })));
  const caixa = (w, h, pos, cor, k) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(cor).multiplyScalar(k), side: THREE.DoubleSide })); m.position.set(...pos); m.lookAt(0, 0, 0); s.add(m); };
  caixa(12, 9, [-10, 9, 11], "#fff1e0", 9);      // luz principal, quente, grande
  caixa(1.6, 16, [14, 3, 4], "#dfeaff", 14);     // tira vertical fria à direita
  caixa(16, 2.2, [0, 16, -2], "#ffffff", 8);     // tira de cima
  caixa(2.2, 12, [-15, 0, -4], "#ffd9b0", 7);    // tira de contraluz, esquerda
  caixa(10, 3, [3, -9, 10], "#cfe0e8", 2.2);     // preenchimento baixo
  caixa(5, 5, [6, -7, -12], "#ffe0bd", 6);       // brilho de fundo
  return s;
}
function anel() {
  const host = $("#ringCanvas");
  const r = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  r.setPixelRatio(Math.min(devicePixelRatio, 2)); r.setClearColor(0, 0);
  r.toneMapping = THREE.ACESFilmicToneMapping; r.toneMappingExposure = 1.05;
  host.appendChild(r.domElement);
  const scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(33, 1, 0.1, 30); cam.position.z = 5.3;
  const pm = new THREE.PMREMGenerator(r); const envTex = pm.fromScene(estudio(), 0.02); scene.environment = envTex.texture;
  const g = new THREE.Group(); scene.add(g);

  // perfil próprio: banda larga de conforto com bordas arredondadas e um friso fino no centro
  const P = []; { const Ro = 1.24, Ri = 1.04, hw = 0.3, rc = 0.1, n = 10;
    const arco = (cx, cy, a0, a1) => { for (let i = 0; i <= n; i++) { const a = a0 + (a1 - a0) * (i / n); P.push([cx + Math.cos(a) * rc, cy + Math.sin(a) * rc]); } };
    P.push([Ri, -hw + rc]); arco(Ri + rc, -hw + rc, Math.PI, Math.PI * 1.5);
    arco(Ro - rc, -hw + rc, Math.PI * 1.5, Math.PI * 2);
    P.push([Ro, -0.03]); P.push([Ro - 0.014, -0.018]); P.push([Ro - 0.018, 0]); P.push([Ro - 0.014, 0.018]); P.push([Ro, 0.03]);
    arco(Ro - rc, hw - rc, 0, Math.PI * 0.5); arco(Ri + rc, hw - rc, Math.PI * 0.5, Math.PI); P.push([Ri, hw - rc]); P.push([Ri, -hw + rc]); }
  const pts = P.map(([x, y]) => new THREE.Vector2(x, y));
  const geo = new THREE.LatheGeometry(pts, 256); geo.rotateX(Math.PI / 2);
  const mat = new THREE.MeshPhysicalMaterial({ color: corAlvo.clone(), metalness: 1, roughness: ACAB[acab].rug, envMapIntensity: 1.25, anisotropy: 0.55 });
  g.add(new THREE.Mesh(geo, mat));
  // interior: mesmo metal, um pouco mais fosco
  const ig = new THREE.CylinderGeometry(1.036, 1.036, 0.6, 200, 1, true); ig.rotateX(Math.PI / 2);
  const matI = new THREE.MeshPhysicalMaterial({ color: corAlvo.clone().multiplyScalar(0.8), metalness: 1, roughness: 0.34, side: THREE.BackSide });
  g.add(new THREE.Mesh(ig, matI));
  const sensorMat = new THREE.MeshBasicMaterial({ color: pulsoAlvo.clone(), transparent: true, opacity: 0.9 });
  const sensor = new THREE.Mesh(new THREE.TorusGeometry(1.2455, 0.006, 8, 256), sensorMat); sensor.position.z = 0; g.add(sensor);
  const halo = new THREE.MeshBasicMaterial({ color: pulsoAlvo.clone(), transparent: true, opacity: 0.1, blending: THREE.AdditiveBlending, depthWrite: false });
  const haloM = new THREE.Mesh(new THREE.TorusGeometry(1.2455, 0.03, 8, 256), halo); g.add(haloM);
  // pontos de luz internos (três "contatos")
  for (let i = 0; i < 3; i++) { const a = Math.PI + (i - 1) * 0.22; const d = new THREE.Mesh(new THREE.SphereGeometry(0.028, 16, 12), new THREE.MeshBasicMaterial({ color: "#d9fff0" })); d.position.set(Math.cos(a) * 1.034, Math.sin(a) * 1.034, 0); g.add(d); }

  const tam = () => { const { width, height } = host.getBoundingClientRect(); if (!width || !height) return; r.setSize(width, height); cam.aspect = width / height; cam.updateProjectionMatrix(); };
  tam(); new ResizeObserver(tam).observe(host);

  host.addEventListener("pointerdown", (e) => { if (e.pointerType === "mouse" || e.isPrimary) { arrastando = { x: e.clientX, y: e.clientY }; host.setPointerCapture(e.pointerId); } });
  host.addEventListener("pointermove", (e) => { if (!arrastando) return; alvo.y += (e.clientX - arrastando.x) * 0.008; alvo.x = clamp(alvo.x + (e.clientY - arrastando.y) * 0.004, -1.2, 1.2); arrastando = { x: e.clientX, y: e.clientY }; });
  const solta = () => { arrastando = null; }; host.addEventListener("pointerup", solta); host.addEventListener("pointercancel", solta);
  host.addEventListener("keydown", (e) => {
    if (!e.key.startsWith("Arrow")) return; e.preventDefault();
    if (e.key === "ArrowLeft") alvo.y -= 0.12; if (e.key === "ArrowRight") alvo.y += 0.12;
    if (e.key === "ArrowUp") alvo.x = Math.max(-1.2, alvo.x - 0.1); if (e.key === "ArrowDown") alvo.x = Math.min(1.2, alvo.x + 0.1);
  });

  let ant = null, t = 0; const cor = new THREE.Color();
  (function f(ms) {
    requestAnimationFrame(f); if (document.hidden) { ant = null; return; }
    const dt = ant === null ? 0 : (ms - ant) / 1000; ant = ms; t += dt;
    if (dt > 0) {
      const a = reduzidoSO ? 1 : -Math.expm1(-dt / 0.1);
      est.manual.x += (alvo.x - est.manual.x) * a; est.manual.y += (alvo.y - est.manual.y) * a; est.manual.z += (alvo.z - est.manual.z) * a;
      if (girando) {
        const s = arrastando ? 0 : IS, c = -Math.expm1(-dt / 0.35);
        est.phase += s * dt + (est.vel - s) * 0.35 * c; est.vel += (s - est.vel) * c;
      } else est.vel = 0;
    }
    g.rotation.set(est.manual.x, est.manual.y + est.phase, est.manual.z);
    if (movimento && girando) g.position.y += (Math.sin(t * 0.65) * 0.045 - g.position.y) * -Math.expm1(-dt * 3);
    const kc = reduzidoSO ? 1 : -Math.expm1(-dt * 7); mat.color.lerp(corAlvo, kc); matI.color.copy(mat.color).multiplyScalar(0.8); mat.roughness += (ACAB[acab].rug - mat.roughness) * kc;
    sensorMat.color.lerp(pulsoAlvo, -Math.expm1(-dt * 7)); halo.color.copy(sensorMat.color);
    const resp = movimento ? 0.5 + 0.5 * Math.sin(t * 1.1) : 0.6 + pulsoFator * 0.4;
    sensorMat.opacity = 0.55 + resp * 0.45 + pulsoFator * 0.3; halo.opacity = 0.08 + resp * 0.22 + pulsoFator * 0.3;
    r.render(scene, cam);
  })(0);
  host.classList.add("is-ready");
  window.__alba = { pulso: (v) => { pulsoFator = v; } };
}
try { anel(); } catch (e) { console.warn("3D indisponível", e); }

/* ---------- sessão de respiração (porta do original) ---------- */
const dlg = $("#dlg"), orb = $("#orb");
let dur = 1, seg = 0, rodando = false, ini = 0, tim = 0, feito = false;
const fmt = (n) => `${Math.floor(n / 60)}:${String(n % 60).padStart(2, "0")}`;
function momentos() { return guarda.ler("alba.min", 0); }
function pintaMomentos() {
  const m = momentos(); $("#minutos").textContent = String(m);
  $("#momMsg").textContent = m ? "Obrigado por abrir esse espaço. Volte quando quiser." : "Toda prática começa com uma pequena pausa.";
  $("#momBtn").textContent = m ? "Respirar mais um minuto →" : "Faça seu primeiro minuto →";
}
pintaMomentos();
function pinta() {
  const total = dur * 60, fim = seg >= total, ciclo = seg % 10;
  const esc = fim ? 1 : 1 + (ciclo < 4 ? ciclo / 4 : (10 - ciclo) / 6) * 0.3;
  orb.style.transform = `scale(${esc.toFixed(3)})`;
  $("#resp").classList.toggle("running", rodando); $("#resp").classList.toggle("completed", fim);
  $("#respT").textContent = fim ? "Muito bem." : rodando ? (ciclo < 4 ? "Inspire" : "Expire") : seg > 0 ? "Sem pressa." : "Encontre a sua calma.";
  const resta = Math.ceil(total - seg); $("#respS").textContent = fim ? "Adicionado aos seus momentos de calma." : `${fmt(resta)} restantes`;
  $("#prog").style.width = (seg / total) * 100 + "%";
  $("#iniciar").textContent = fim ? "Respirar de novo" : rodando ? "Pausar" : seg > 0 ? "Continuar sessão" : `Começar · ${dur} ${dur === 1 ? "minuto" : "minutos"}`;
  $("#fimBtn").textContent = fim ? "Voltar ao seu espaço" : "Encerrar sessão";
  $("#dlgH").hidden = fim;
  if (window.__alba) window.__alba.pulso(rodando ? (ciclo < 4 ? ciclo / 4 : (10 - ciclo) / 6) : 0);
}
function para() { clearInterval(tim); rodando = false; }
function comeca() {
  const total = dur * 60; ini = performance.now() - seg * 1000; rodando = true; clearInterval(tim);
  tim = setInterval(() => {
    seg = Math.min(total, (performance.now() - ini) / 1000);
    if (seg >= total) { para(); if (!feito) { feito = true; guarda.gravar("alba.min", momentos() + dur); pintaMomentos(); } }
    pinta();
  }, 100); pinta();
}
$("#iniciar").addEventListener("click", () => { if (seg >= dur * 60) { seg = 0; feito = false; comeca(); } else if (rodando) { para(); pinta(); } else comeca(); });
function abre(min) {
  dur = min; seg = 0; feito = false; para(); dlg.hidden = false; document.body.classList.add("trava");
  $("#dlgEb").textContent = `SUA PAUSA DE ${min} ${min === 1 ? "MINUTO" : "MINUTOS"}`; pinta(); $("#iniciar").focus();
}
function fecha() { para(); dlg.hidden = true; document.body.classList.remove("trava"); if (window.__alba) window.__alba.pulso(0); }
$$("[data-sessao]").forEach((el) => el.addEventListener("click", (e) => { if (el.tagName === "ARTICLE" && e.target.closest("button")) return; abre(+el.dataset.sessao); }));
$$("[data-fechar]").forEach((el) => el.addEventListener("click", fecha));
addEventListener("keydown", (e) => { if (e.key === "Escape" && !dlg.hidden) fecha(); });

/* ---------- navegação ativa ---------- */
const links = $$(".pill-nav a"); const secs = links.map((a) => $(a.getAttribute("href")));
function nav() { let k = 0; secs.forEach((s, i) => { if (s && s.getBoundingClientRect().top < innerHeight * 0.4) k = i; }); links.forEach((a, i) => a.classList.toggle("on", i === k)); }
addEventListener("scroll", nav, { passive: true }); nav();
