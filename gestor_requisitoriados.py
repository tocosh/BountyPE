import os
import re
import sys
import json
import time
import random
import urllib.request
from urllib.parse import urljoin
from playwright.sync_api import sync_playwright

URL_LISTA = "https://www.recompensas.pe/requisitoriados"

MEME_SOURCES = [
    ("rollsafe.png", "Roll Safe", [
        "https://i.imgflip.com/1h7in3.jpg",
        "https://i.kym-cdn.com/entries/icons/original/000/022/138/rollsafe.jpg",
    ]),
    ("spiderman_pointing.png", "Spider-Man Pointing", [
        "https://i.imgflip.com/1tkjq9.jpg",
        "https://i.kym-cdn.com/entries/icons/original/000/023/397/C-658VsXoAA3mgC.jpg",
    ]),
    ("surprised_pikachu.png", "Surprised Pikachu", [
        "https://i.imgflip.com/2kbn1e.jpg",
        "https://i.kym-cdn.com/entries/icons/original/000/027/475/Pikachu.jpg",
    ]),
    ("hehe_boy.png", "Hehe Boy", [
        "https://i.imgflip.com/19v69p.jpg",
        "https://i.kym-cdn.com/entries/icons/original/000/017/163/hehe.jpg",
    ]),
    ("overly_attached_girlfriend.png", "Overly Attached Girlfriend", [
        "https://i.imgflip.com/1ihzfe.jpg",
        "https://i.kym-cdn.com/entries/icons/original/000/010/496/Overly_Attached_Girlfriend.jpg",
    ]),
    ("disaster_girl.png", "Disaster Girl", [
        "https://i.imgflip.com/23ls.jpg",
        "https://i.kym-cdn.com/entries/icons/original/000/000/043/disaster-girl.jpg",
    ]),
    ("django_leo.png", "Django Laughing Leo", [
        "https://i.imgflip.com/4g417d.jpg",
        "https://i.kym-cdn.com/entries/icons/original/000/034/772/Untitled-1.png",
    ]),
    ("confused_nick_young.png", "Confused Nick Young", [
        "https://i.kym-cdn.com/entries/icons/original/000/018/489/nick-young-confused-face-300x256-nqlyaa.jpg",
    ]),
    ("fry_take_my_money.png", "Shut Up and Take My Money", [
        "https://i.imgflip.com/3si4.jpg",
        "https://i.kym-cdn.com/entries/icons/original/000/006/426/shutupandtakemymoney.jpg",
    ]),
    ("this_is_fine.png", "This Is Fine", [
        "https://i.imgflip.com/wxica.jpg",
        "https://i.kym-cdn.com/entries/icons/original/000/021/668/thisisok.jpg",
    ]),
    ("side_eyeing_chloe.png", "Side-Eyeing Chloe", [
        "https://i.imgflip.com/243o58.jpg",
        "https://i.kym-cdn.com/entries/icons/original/000/015/007/side_eyeing_chloe.jpg",
    ]),
]

DEPTOS_PERU = {
    "AMAZONAS", "ANCASH", "APURIMAC", "AREQUIPA", "AYACUCHO", "CAJAMARCA",
    "CALLAO", "CUSCO", "HUANCAVELICA", "HUANUCO", "ICA", "JUNIN",
    "LA LIBERTAD", "LAMBAYEQUE", "LIMA", "LORETO", "MADRE DE DIOS",
    "MOQUEGUA", "PASCO", "PIURA", "PUNO", "SAN MARTIN", "TACNA",
    "TUMBES", "UCAYALI"
}

def obtener_carpeta_db():
    base = os.path.join(os.path.expanduser("~"), "Desktop")
    if not os.path.exists(base):
        base = os.path.join(os.path.expanduser("~"), "Escritorio")
    db_dir = os.path.join(base, "requisitoriados_db")
    os.makedirs(os.path.join(db_dir, "fotos"), exist_ok=True)
    os.makedirs(os.path.join(db_dir, "memes"), exist_ok=True)
    return db_dir

def hay_internet(timeout=3):
    for url in ["https://www.recompensas.pe", "https://1.1.1.1"]:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=timeout):
                return True
        except Exception:
            continue
    return False

def asegurar_memes(db_dir):
    memes_dir = os.path.join(db_dir, "memes")
    os.makedirs(memes_dir, exist_ok=True)
    disponibles = []
    for filename, alt_txt, urls in MEME_SOURCES:
        destino = os.path.join(memes_dir, filename)
        if not (os.path.exists(destino) and os.path.getsize(destino) > 400):
            for u in urls:
                try:
                    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
                    with urllib.request.urlopen(req, timeout=2.5) as resp:
                        data = resp.read()
                        if data and len(data) > 400:
                            with open(destino, "wb") as f:
                                f.write(data)
                            break
                except Exception:
                    continue
        if os.path.exists(destino) and os.path.getsize(destino) > 400:
            disponibles.append({"src": f"memes/{filename}", "alt": alt_txt})
    return disponibles

def limpiar(val):
    if val is None:
        return ""
    return re.sub(r"\s+", " ", str(val)).strip()

def partes_detalle(item):
    txt = limpiar(item.get("detalle_texto", ""))
    partes = [p.strip() for p in txt.split("|") if p.strip()]
    # Si aparece "Volver a la lista", cortar todo lo anterior (menús y dropdowns)
    for i, p in enumerate(partes):
        if "volver a la lista" in p.lower():
            return partes[i + 1 :]
    return partes

def sacar_recompensa(item):
    for k in ["recompensa", "monto", "bounty", "_recompensa"]:
        if k in item and item[k] not in [None, ""]:
            m = re.search(r"([0-9][0-9\s,\.]*)", str(item[k]))
            if m:
                digits = re.sub(r"[^0-9]", "", m.group(1))
                if digits:
                    return int(digits)
    txt = " | ".join(partes_detalle(item)) or limpiar(item.get("detalle_texto", ""))
    m = re.search(r"S/\s*([0-9][0-9\s,\.]*)", txt, re.IGNORECASE)
    if m:
        digits = re.sub(r"[^0-9]", "", m.group(1))
        if digits:
            return int(digits)
    return None

def sacar_genero(item):
    for k in ["sexo", "genero", "_sexo"]:
        up = limpiar(item.get(k, "")).upper()
        if "FEMENINO" in up:
            return "FEMENINO"
        if "MASCULINO" in up:
            return "MASCULINO"
    txt = " | ".join(partes_detalle(item)).upper()
    if "FEMENINO" in txt:
        return "FEMENINO"
    if "MASCULINO" in txt:
        return "MASCULINO"
    return ""

def sacar_lugar_rq(item):
    partes = partes_detalle(item)
    for i, p in enumerate(partes):
        if "lugar de rq" in p.lower() and i + 1 < len(partes):
            nxt = partes[i + 1].strip()
            if not nxt.lower().startswith("delito"):
                return nxt
    return limpiar(item.get("departamento", ""))

def sacar_delito(item):
    for k in ["delito", "delitos", "_delito"]:
        up = limpiar(item.get(k, "")).upper()
        if up and up not in {"N/D", "DEPARTAMENTO", ":"}:
            return up

    partes = partes_detalle(item)
    for i, p in enumerate(partes):
        low = p.lower()
        if "delito" in low:
            m_inline = re.search(r"delito(?:\(s\))?\s*:?\s*(.+)", p, re.IGNORECASE)
            if m_inline and limpiar(m_inline.group(1)):
                val = limpiar(m_inline.group(1)).upper()
                if val not in {"N/D", "DELITO(S)", "DELITO", ":"}:
                    return val
            for nxt in partes[i + 1 : i + 4]:
                up_nxt = nxt.strip().upper()
                if up_nxt in {":", "N/D"}:
                    continue
                if not up_nxt.startswith(("S/", "ESTADO", "SEXO", "LUGAR", "DEPARTAMENTO", "PROVINCIA", "DISTRITO", "OTROS")):
                    return up_nxt
    return ""

def sacar_nombre(item):
    for k in ["nombre", "_nombre"]:
        val = limpiar(item.get(k, ""))
        if val and val.upper() not in DEPTOS_PERU and val.upper() not in {"N/D", "DEPARTAMENTO"}:
            return val

    partes = partes_detalle(item)
    excluir_exactos = {
        "INICIO", "ACERCA DEL PROGRAMA", "LISTA DE BUSCADOS",
        "RECOMPENSAS", "VOLVER A LA LISTA", "OTROS REQUISITORIADOS BUSCADOS",
        "ESTADO:", "ESTADO", "SEXO:", "SEXO", "LUGAR DE RQ:", "LUGAR DE RQ",
        "DELITO(S):", "DELITO(S)", "DELITO:", "DELITO",
        "DEPARTAMENTO", "PROVINCIA", "DISTRITO", "REQUISITORIADO",
        "MASCULINO", "FEMENINO", "N/D", ":"
    }
    for p in partes:
        up = p.strip().upper()
        if up in excluir_exactos or up in DEPTOS_PERU:
            continue
        if up.startswith(("S/", "ESTADO", "SEXO", "LUGAR", "DELITO", "DEPARTAMENTO", "OTROS REQUISITORIADOS", "0-800")):
            continue
        if re.fullmatch(r"[0-9\s/.,:-]+", p):
            continue
        if 4 <= len(p) <= 95:
            return p

    idx = item.get("id_secuencial", "")
    return f"Registro #{idx}" if idx else "Sin nombre"

def resolver_foto_relativa(item, db_dir):
    candidatos = []
    if item.get("foto_jpg_local"):
        candidatos.append("fotos/" + os.path.basename(str(item["foto_jpg_local"])))
    for rel in candidatos:
        if os.path.exists(os.path.join(db_dir, rel.replace("/", os.sep))):
            return rel.replace("\\", "/")
    fotos_dir = os.path.join(db_dir, "fotos")
    seq = item.get("id_secuencial")
    if seq and os.path.isdir(fotos_dir):
        prefijo = f"{int(seq):04d}_"
        for fname in os.listdir(fotos_dir):
            if fname.startswith(prefijo) and fname.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
                return f"fotos/{fname}"
    return limpiar(item.get("foto_url", ""))

def clave_identidad(item):
    url = limpiar(item.get("url_detalle", "")).lower()
    if url and "/details/" in url:
        return url
    return f"{sacar_nombre(item).lower()}||{sacar_delito(item).lower()}"

def normalizar_registros(raw_items, db_dir):
    salida = []
    for i, item in enumerate(raw_items if isinstance(raw_items, list) else [], start=1):
        salida.append({
            "id_secuencial": item.get("id_secuencial") or i,
            "nombre": sacar_nombre(item),
            "delito": sacar_delito(item),
            "genero": sacar_genero(item),
            "recompensa": sacar_recompensa(item),
            "departamento": sacar_lugar_rq(item) or limpiar(item.get("departamento", "")),
            "foto": resolver_foto_relativa(item, db_dir),
            "foto_jpg_local": item.get("foto_jpg_local"),
            "foto_url": limpiar(item.get("foto_url", "")),
            "url_detalle": limpiar(item.get("url_detalle", "")),
        })
    return salida

def construir_html_offline(registros, memes):
    datos_json = json.dumps(registros, ensure_ascii=False).replace("</", "<\\/")
    memes_json = json.dumps(memes, ensure_ascii=False).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Y ASI VAMOS A SALIR DE POBRES PERRIN</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: Segoe UI, Roboto, Arial, sans-serif;
      background: #f3f5f8;
      color: #161d26;
    }}
    header {{
      background: #0d274d;
      color: #ffffff;
      padding: 18px 20px;
      text-align: center;
    }}
    header h1 {{
      margin: 0 0 14px 0;
      font-size: 24px;
      letter-spacing: 0.5px;
    }}
    .carousel-wrap {{
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 10px;
      max-width: 1100px;
      margin: 0 auto;
    }}
    .carousel-track {{
      display: flex;
      align-items: center;
      gap: 12px;
      overflow-x: auto;
      scroll-behavior: smooth;
      padding: 6px 4px;
      scrollbar-width: thin;
    }}
    .carousel-track img {{
      height: 140px;
      width: auto;
      flex: 0 0 auto;
      object-fit: cover;
      border-radius: 8px;
      border: 2px solid #ffffff;
      background: #1e293b;
    }}
    .nav-btn {{
      background: rgba(255, 255, 255, 0.16);
      color: #ffffff;
      border: 1px solid rgba(255, 255, 255, 0.35);
      border-radius: 6px;
      padding: 8px 12px;
      font-size: 16px;
      font-weight: 700;
      cursor: pointer;
      flex: 0 0 auto;
    }}
    .controles {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
      gap: 12px;
      padding: 16px 24px;
      background: #ffffff;
      border-bottom: 1px solid #d8e0ea;
      position: sticky;
      top: 0;
      z-index: 10;
    }}
    .campo {{ display: flex; flex-direction: column; gap: 4px; }}
    .campo label {{ font-size: 12px; font-weight: 600; color: #526071; }}
    .campo select, .campo input {{
      padding: 8px 10px;
      border: 1px solid #cbd5e1;
      border-radius: 6px;
      font-size: 13px;
      background: #ffffff;
      color: #161d26;
    }}
    .btn-limpiar {{
      align-self: flex-end;
      width: 100%;
      padding: 8px 12px;
      border: 1px solid #cbd5e1;
      border-radius: 6px;
      background: #eef2f7;
      font-weight: 600;
      cursor: pointer;
    }}
    .estado {{
      padding: 12px 24px;
      font-size: 13px;
      color: #475569;
    }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(250px, 1fr));
      gap: 16px;
      padding: 0 24px 32px 24px;
    }}
    .tarjeta {{
      background: #ffffff;
      border: 1px solid #d8e0ea;
      border-radius: 10px;
      overflow: hidden;
      display: flex;
      flex-direction: column;
    }}
    .tarjeta img {{
      width: 100%;
      height: 220px;
      object-fit: cover;
      background: #e2e8f0;
    }}
    .monto {{
      background: #b91c1c;
      color: #ffffff;
      font-weight: 700;
      font-size: 15px;
      padding: 7px 10px;
      text-align: center;
    }}
    .cuerpo {{
      padding: 12px 14px;
      display: flex;
      flex-direction: column;
      gap: 6px;
      font-size: 13px;
    }}
    .nombre {{
      font-size: 15px;
      font-weight: 700;
      color: #0d274d;
    }}
    .lbl {{ font-weight: 600; color: #526071; }}
  </style>
</head>
<body>
  <header>
    <h1>Y ASI VAMOS A SALIR DE POBRES PERRIN</h1>
    <div class="carousel-wrap">
      <button class="nav-btn" id="prevMeme" type="button" aria-label="Anterior">&#10094;</button>
      <div class="carousel-track" id="memeTrack"></div>
      <button class="nav-btn" id="nextMeme" type="button" aria-label="Siguiente">&#10095;</button>
    </div>
  </header>

  <section class="controles">
    <div class="campo">
      <label for="fBuscar">Buscar texto</label>
      <input id="fBuscar" type="text" placeholder="Nombre, lugar..." />
    </div>
    <div class="campo">
      <label for="fBounty">Recompensa (bounty)</label>
      <select id="fBounty">
        <option value="">Todas</option>
        <option value="0-10000">Hasta S/ 10,000</option>
        <option value="10001-25000">S/ 10,001 – S/ 25,000</option>
        <option value="25001-50000">S/ 25,001 – S/ 50,000</option>
        <option value="50001+">Más de S/ 50,000</option>
      </select>
    </div>
    <div class="campo">
      <label for="fDelito">Delito (crime)</label>
      <select id="fDelito">
        <option value="">Todos</option>
      </select>
    </div>
    <div class="campo">
      <label for="fGenero">Género (gender)</label>
      <select id="fGenero">
        <option value="">Todos</option>
        <option value="MASCULINO">Masculino</option>
        <option value="FEMENINO">Femenino</option>
      </select>
    </div>
    <div class="campo">
      <label for="fOrden">Organizar</label>
      <select id="fOrden">
        <option value="default">Por defecto</option>
        <option value="alpha_asc">Alfabético (A → Z)</option>
        <option value="alpha_desc">Alfabético (Z → A)</option>
        <option value="asc">Ascendente (menor a mayor recompensa)</option>
        <option value="desc">Descendente (mayor a menor recompensa)</option>
      </select>
    </div>
    <div class="campo">
      <button class="btn-limpiar" id="fLimpiar" type="button">Mostrar todos</button>
    </div>
  </section>

  <div class="estado" id="estado"></div>
  <main class="grid" id="grid"></main>

  <script>
    const DATOS = {datos_json};
    const MEMES = {memes_json};

    const track = document.getElementById("memeTrack");
    MEMES.forEach(m => {{
      const img = document.createElement("img");
      img.src = m.src;
      img.alt = m.alt;
      img.title = m.alt;
      img.onerror = () => {{ img.remove(); }};
      track.appendChild(img);
    }});
    document.getElementById("prevMeme").addEventListener("click", () => {{
      track.scrollBy({{ left: -260, behavior: "smooth" }});
    }});
    document.getElementById("nextMeme").addEventListener("click", () => {{
      track.scrollBy({{ left: 260, behavior: "smooth" }});
    }});

    const selDelito = document.getElementById("fDelito");
    [...new Set(DATOS.map(r => r.delito).filter(Boolean))].sort((a, b) => a.localeCompare(b, "es")).forEach(d => {{
      const opt = document.createElement("option");
      opt.value = d;
      opt.textContent = d;
      selDelito.appendChild(opt);
    }});

    function matchesBounty(amount, bucket) {{
      if (!bucket) return true;
      if (amount === null || amount === undefined) return false;
      if (bucket === "0-10000") return amount <= 10000;
      if (bucket === "10001-25000") return amount >= 10001 && amount <= 25000;
      if (bucket === "25001-50000") return amount >= 25001 && amount <= 50000;
      if (bucket === "50001+") return amount > 50000;
      return true;
    }}

    function countActiveFilters() {{
      let count = 0;
      if (document.getElementById("fBuscar").value.trim()) count++;
      if (document.getElementById("fBounty").value) count++;
      if (selDelito.value) count++;
      if (document.getElementById("fGenero").value) count++;
      return count;
    }}

    function renderizar() {{
      const q = document.getElementById("fBuscar").value.trim().toLowerCase();
      const bounty = document.getElementById("fBounty").value;
      const delito = selDelito.value;
      const genero = document.getElementById("fGenero").value;
      const orden = document.getElementById("fOrden").value;
      const activeCount = countActiveFilters();
      const filtrado = activeCount > 0;

      let lista = DATOS.filter(r => {{
        if (!filtrado) return true;
        if (bounty && !matchesBounty(r.recompensa, bounty)) return false;
        if (delito && r.delito !== delito) return false;
        if (genero && r.genero !== genero) return false;
        if (q) {{
          const hay = `${{r.nombre}} ${{r.delito}} ${{r.genero}} ${{r.departamento}}`.toLowerCase();
          if (!hay.includes(q)) return false;
        }}
        return true;
      }});

      if (orden === "alpha_asc") {{
        lista.sort((a, b) => a.nombre.localeCompare(b.nombre, "es", {{ sensitivity: "base" }}));
      }} else if (orden === "alpha_desc") {{
        lista.sort((a, b) => b.nombre.localeCompare(a.nombre, "es", {{ sensitivity: "base" }}));
      }} else if (orden === "asc") {{
        lista.sort((a, b) => (a.recompensa ?? Number.MAX_SAFE_INTEGER) - (b.recompensa ?? Number.MAX_SAFE_INTEGER));
      }} else if (orden === "desc") {{
        lista.sort((a, b) => (b.recompensa ?? -1) - (a.recompensa ?? -1));
      }}

      const modoTexto = filtrado
        ? `Filtros activos (${{activeCount}})`
        : "Mostrando todos";
      document.getElementById("estado").textContent =
        `${{modoTexto}}: ${{lista.length}} de ${{DATOS.length}} registros`;

      const grid = document.getElementById("grid");
      grid.innerHTML = "";

      lista.forEach(r => {{
        const card = document.createElement("article");
        card.className = "tarjeta";

        if (r.foto) {{
          const img = document.createElement("img");
          img.loading = "lazy";
          img.decoding = "async";
          img.src = r.foto;
          img.alt = r.nombre;
          img.onerror = () => {{ img.remove(); }};
          card.appendChild(img);
        }}

        const montoDiv = document.createElement("div");
        montoDiv.className = "monto";
        montoDiv.textContent = r.recompensa !== null
          ? `S/ ${{r.recompensa.toLocaleString("es-PE")}}`
          : "Recompensa N/D";
        card.appendChild(montoDiv);

        const cuerpo = document.createElement("div");
        cuerpo.className = "cuerpo";

        const nom = document.createElement("div");
        nom.className = "nombre";
        nom.textContent = r.nombre;

        const del = document.createElement("div");
        del.innerHTML = `<span class="lbl">Delito:</span> ${{r.delito || "N/D"}}`;

        const gen = document.createElement("div");
        gen.innerHTML = `<span class="lbl">Género:</span> ${{r.genero || "N/D"}}`;

        const dep = document.createElement("div");
        dep.innerHTML = `<span class="lbl">Lugar / Depto:</span> ${{r.departamento || "N/D"}}`;

        cuerpo.append(nom, del, gen, dep);
        card.appendChild(cuerpo);
        grid.appendChild(card);
      }});
    }}

    ["fBuscar", "fBounty", "fDelito", "fGenero", "fOrden"].forEach(id => {{
      const el = document.getElementById(id);
      el.addEventListener("input", renderizar);
      el.addEventListener("change", renderizar);
    }});

    document.getElementById("fLimpiar").addEventListener("click", () => {{
      document.getElementById("fBuscar").value = "";
      document.getElementById("fBounty").value = "";
      selDelito.value = "";
      document.getElementById("fGenero").value = "";
      document.getElementById("fOrden").value = "default";
      renderizar();
    }});

    renderizar();
  </script>
</body>
</html>
"""

def actualizar_html_desde_json(db_dir):
    json_path = os.path.join(db_dir, "requisitoriados_db.json")
    raw = []
    if os.path.exists(json_path):
        with open(json_path, "r", encoding="utf-8") as f:
            raw = json.load(f)
    normalizados = normalizar_registros(raw, db_dir)
    memes = asegurar_memes(db_dir)
    html_path = os.path.join(db_dir, "index.html")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(construir_html_offline(normalizados, memes))
    return len(normalizados), html_path

def descargar_foto_rapida(page, src, img_dir, seq):
    if not src:
        return None
    full = urljoin(page.url, src.strip())
    ruta = os.path.join(img_dir, f"{seq:04d}_sync.jpg")
    try:
        resp = page.request.get(full, timeout=12000)
        if resp.ok and resp.body():
            with open(ruta, "wb") as f:
                f.write(resp.body())
            return ruta
    except Exception:
        pass
    return None

def raspar_actual_web(db_dir):
    img_dir = os.path.join(db_dir, "fotos")
    os.makedirs(img_dir, exist_ok=True)
    capturados = []
    seq = 0

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(URL_LISTA, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(1500)

        selects = page.locator("select")
        sel_depto = None
        for i in range(selects.count()):
            cand = selects.nth(i)
            txt = " ".join((cand.inner_text() or "").lower().split())
            if "departamento" in txt or "amazonas" in txt or "lima" in txt:
                sel_depto = cand
                break

        deptos = []
        if sel_depto:
            opts = sel_depto.locator("option")
            for idx in range(opts.count()):
                o = opts.nth(idx)
                val = (o.get_attribute("value") or "").strip()
                lbl = " ".join((o.inner_text() or "").strip().split())
                if not lbl or "departamento" in lbl.lower() or lbl.startswith("--"):
                    continue
                deptos.append((val, lbl))

        if not deptos:
            deptos = [("", "TODOS")]

        for val, lbl in deptos:
            if page.url.rstrip("/") != URL_LISTA.rstrip("/"):
                page.goto(URL_LISTA, wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(1000)
            selects = page.locator("select")
            sel = None
            for i in range(selects.count()):
                cand = selects.nth(i)
                txt = " ".join((cand.inner_text() or "").lower().split())
                if "departamento" in txt or "amazonas" in txt or "lima" in txt:
                    sel = cand
                    break
            if sel and (val or lbl):
                try:
                    sel.select_option(value=val if val else None, label=lbl if not val else None)
                except Exception:
                    try:
                        sel.select_option(label=lbl)
                    except Exception:
                        pass
            btn = page.locator("button:has-text('BUSCAR'), button:has-text('Buscar'), input[type='submit']").first
            if btn.count() > 0:
                try:
                    btn.click(timeout=4000)
                    page.wait_for_timeout(1200)
                except Exception:
                    pass

            num_pag = 1
            while True:
                urls = []
                anchors = page.locator("a[href*='/requisitoriados/details/'], a[href*='details/']")
                for a_i in range(anchors.count()):
                    href = anchors.nth(a_i).get_attribute("href")
                    if href:
                        full = urljoin(page.url, href.strip())
                        if full not in urls:
                            urls.append(full)
                if not urls:
                    break

                base_res_url = page.url
                for u in urls:
                    seq += 1
                    try:
                        page.goto(u, wait_until="domcontentloaded", timeout=60000)
                        page.wait_for_timeout(700)
                        lineas = [limpiar(ln) for ln in (page.locator("body").inner_text() or "").splitlines() if limpiar(ln)]
                        # Guardar TODAS las líneas relevantes (sin truncar en 35)
                        capturados.append({
                            "id_secuencial": seq,
                            "url_detalle": page.url,
                            "foto_url": None,
                            "foto_jpg_local": None,
                            "detalle_texto": " | ".join(lineas[:80]),
                            "departamento": lbl,
                        })
                    except Exception:
                        continue

                page.goto(base_res_url, wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(800)
                num_pag += 1
                nxt = page.locator(f"a:text-is('{num_pag}'), button:text-is('{num_pag}')").first
                if nxt.count() > 0:
                    try:
                        nxt.click(timeout=4000)
                        page.wait_for_timeout(1200)
                    except Exception:
                        break
                else:
                    break

        browser.close()
    return capturados

def enriquecer_urls_existentes(db_dir, existentes):
    status_file = os.path.join(db_dir, "sync_status.txt")
    urls_pendientes = [
        (i, item) for i, item in enumerate(existentes)
        if item.get("url_detalle") and (
            not sacar_delito(item) or sacar_recompensa(item) is None
        )
    ]
    total = len(urls_pendientes)
    with open(status_file, "w", encoding="utf-8") as sf:
        sf.write(f"Iniciando enriquecimiento de {total} registros...")
    if total == 0:
        return 0

    actualizados = 0
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()
        for n, (idx, item) in enumerate(urls_pendientes, start=1):
            u = item["url_detalle"]
            try:
                page.goto(u, wait_until="domcontentloaded", timeout=30000)
                page.wait_for_timeout(450)
                lineas = [
                    limpiar(ln)
                    for ln in (page.locator("body").inner_text() or "").splitlines()
                    if limpiar(ln)
                ]
                if lineas:
                    existentes[idx]["detalle_texto"] = " | ".join(lineas[:85])
                    actualizados += 1
            except Exception as e:
                with open(status_file, "w", encoding="utf-8") as sf:
                    sf.write(f"Progreso {n}/{total} (actualizados: {actualizados}) - ultimo error: {e}")
                continue

            if n % 10 == 0 or n == total:
                with open(status_file, "w", encoding="utf-8") as sf:
                    sf.write(f"Progreso {n}/{total} (actualizados: {actualizados})")
        browser.close()
    return actualizados
def sincronizar_una_vez(db_dir):
    if not hay_internet():
        return False, "Sin internet: manteniendo datos locales."

    json_path = os.path.join(db_dir, "requisitoriados_db.json")
    existentes = []
    if os.path.exists(json_path):
        with open(json_path, "r", encoding="utf-8") as f:
            existentes = json.load(f)

    enriquecidos = enriquecer_urls_existentes(db_dir, existentes)
    if enriquecidos > 0:
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(existentes, f, indent=2, ensure_ascii=False)
        actualizar_html_desde_json(db_dir)

    actuales_web = raspar_actual_web(db_dir)
    if not actuales_web:
        return False, "No se obtuvieron registros remotos; manteniendo JSON actual."

    json_path = os.path.join(db_dir, "requisitoriados_db.json")
    existentes = []
    if os.path.exists(json_path):
        with open(json_path, "r", encoding="utf-8") as f:
            existentes = json.load(f)

    mapa_existentes = {clave_identidad(x): x for x in existentes}
    claves_web = set()
    agregados = 0

    for item in actuales_web:
        k = clave_identidad(item)
        claves_web.add(k)
        if k not in mapa_existentes:
            mapa_existentes[k] = item
            agregados += 1
        else:
            # Actualizar detalle_texto completo (delito y recompensa) conservando foto_jpg_local
            mapa_existentes[k]["detalle_texto"] = item["detalle_texto"]

    finales = [item for k, item in mapa_existentes.items() if k in claves_web]
    eliminados = max(0, len(existentes) - (len(finales) - agregados))

    for idx, rec in enumerate(finales, start=1):
        rec["id_secuencial"] = idx

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(finales, f, indent=2, ensure_ascii=False)

    actualizar_html_desde_json(db_dir)
    return True, f"Sincronizado: +{agregados} nuevos, -{eliminados} eliminados, total {len(finales)}."

def cargar_estado_semanal(db_dir):
    state_path = os.path.join(db_dir, "sync_state.json")
    if os.path.exists(state_path):
        try:
            with open(state_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def guardar_estado_semanal(db_dir, estado):
    state_path = os.path.join(db_dir, "sync_state.json")
    with open(state_path, "w", encoding="utf-8") as f:
        json.dump(estado, f, indent=2)

def elegible_ventana_semanal(now_ts, estado):
    lt = time.localtime(now_ts)
    if not (2 <= lt.tm_hour < 5):
        return False
    ultima = estado.get("ultima_sync_ts", 0)
    if ultima and (now_ts - ultima) < (6 * 24 * 3600):
        return False
    dia_objetivo = estado.get("dia_semana_objetivo")
    if dia_objetivo is None:
        dia_objetivo = random.randint(0, 6)
        estado["dia_semana_objetivo"] = dia_objetivo
    return lt.tm_wday == dia_objetivo

def ejecutar_daemon_semanal(db_dir):
    estado = cargar_estado_semanal(db_dir)
    if "dia_semana_objetivo" not in estado:
        estado["dia_semana_objetivo"] = random.randint(0, 6)
        guardar_estado_semanal(db_dir, estado)

    while True:
        now_ts = time.time()
        if elegible_ventana_semanal(now_ts, estado) and hay_internet():
            ok, msg = sincronizar_una_vez(db_dir)
            print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}", flush=True)
            if ok:
                estado["ultima_sync_ts"] = time.time()
                estado["dia_semana_objetivo"] = random.randint(0, 6)
                guardar_estado_semanal(db_dir, estado)
        time.sleep(60)

def main():
    db_dir = obtener_carpeta_db()
    if "--daemon" in sys.argv:
        ejecutar_daemon_semanal(db_dir)
    elif "--sync-ahora" in sys.argv:
        ok, msg = sincronizar_una_vez(db_dir)
        print(msg)
    else:
        cnt, html_path = actualizar_html_desde_json(db_dir)
        print(f"HTML offline listo ({cnt} registros): {html_path}")

if __name__ == "__main__":
    main()

