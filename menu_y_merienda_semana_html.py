# menu_y_merienda_semana_html.py
# Semana/día + meriendas variadas (2–3 años) + listas de la compra (Markdown) + HTML con iconos.
# Uso:
#   python menu_y_merienda_semana_html.py --this-week --html semana.html
#   python menu_y_merienda_semana_html.py --week-start 2025-09-29 --html semana.html
#   python menu_y_merienda_semana_html.py --date 2025-10-01
import re
from pathlib import Path
import re
from urllib.request import urlopen
from datetime import datetime, date, time, timedelta, timezone
from zoneinfo import ZoneInfo
import argparse, re
from collections import defaultdict, deque

MADRID = ZoneInfo("Europe/Madrid")

# ICS público de tu calendario
PUBLIC_ICS = "https://calendar.google.com/calendar/ical/c3c1f735c2a4b00e5b772e453e6b8e760bdd4e0486832c135139f499e39b47c9%40group.calendar.google.com/public/full.ics"

# --- Palabras clave → categorías (para entender el menú) ---
KEYWORDS = {
    "carne": ["carne","ternera","vaca","res","buey","pollo","pavo","cerdo","lomo","jamón","albondiga","albóndiga","chilindron","chilindrón","estofado"],
    "pescado": ["pescado","merluza","salmon","salmón","atun","atún","bacalao","lubina","dorada","sardina","abadejo"],
    "legumbre": ["legumbre","lentejas","garbanzos","alubias","judias","judías","habas","hummus"],
    "cereal": ["pasta","arroz","semola","sémola","couscous","pan","tostada","avena","fideos","letras","macarrones"],
    "verdura_ensalada": ["ensalada","lechuga","tomate","lombarda","zanahoria","pepino","maiz","maíz","olivas","remolacha"],
    "verdura_cocida": ["judias verdes","judías verdes","brocoli","brócoli","coliflor","acelgas","espinacas","pisto","pure","puré","sopa"],
    "fruta": ["fruta","manzana","platano","plátano","pera","uvas","melon","melón","sandia","sandía","naranja","mandarina","fresa","fresas","cereza","arándanos","arandanos","kiwi","melocotón","melocoton","ciruela"],
    "lacteo": ["lacteo","lácteo","yogur","yogurt","kefir","kéfir","leche","queso fresco","requeson","requesón","queso batido","skyr"],
}
PROTE_CAT = {"carne","pescado"}

# --- Catálogo rotatorio (variedad) ---
FRUTAS  = deque(["plátano","manzana","pera","mandarina","naranja","uvas","melocotón","kiwi","fresas","arándanos"])
LACTEOS = deque(["yogur natural","yogur griego","kéfir","queso fresco batido"])
CEREALES= deque(["tostada integral","pan de molde integral","tortitas de maíz","tortitas de avena","tortitas de arroz"])
UNTAR   = deque(["hummus","crema de cacahuete 100%","tahini"])
TOPPINGS= deque(["canela","semillas de chía","semillas de sésamo"])

LIMITES = {"untar": 2}  # máx untables/semana

# Combos aptos 2–3 años
COMBOS_NORMAL    = [("fruta","lacteo"),("fruta","cereal"),("fruta","cereal","untar"),("lacteo","cereal","fruta"),("lacteo","fruta","topping")]
COMBOS_TRITURADO = [("fruta","lacteo"),("fruta","cereal"),("lacteo","cereal","fruta")]

# INDICES DE HTML

def build_index_page(docs_dir: str | Path, site_title: str = "Menús y meriendas"):
    """Genera docs/index.html con buscador arriba, menú desplegable de semanas y la semana actual embebida."""
    docs = Path(docs_dir)
    weeks = []
    pat = re.compile(r"^semana-(\d{4}-\d{2}-\d{2})\.html$")
    for f in docs.glob("semana-*.html"):
        m = pat.match(f.name)
        if m:
            weeks.append(m.group(1))  # 'YYYY-MM-DD'

    weeks = sorted(weeks)  # ascendente
    # Calcular el lunes de la semana "actual"
    today = date.today()
    current_monday = today - timedelta(days=today.weekday())
    current_iso = current_monday.isoformat()

    # Elegir cuál mostrar en el iframe:
    # 1) si existe la actual -> esa
    # 2) si no, la más reciente anterior disponible
    show_iso = None
    if current_iso in weeks:
        show_iso = current_iso
    else:
        # buscar la mayor < current_iso
        prev = [w for w in weeks if w <= current_iso]
        if prev:
            show_iso = prev[-1]
        elif weeks:
            show_iso = weeks[-1]  # cualquier disponible (la última)

    # Construir <option> del selector (más recientes primero)
    options_html = "\n".join(
        f"<option value='semana-{w}.html' {'selected' if w==show_iso else ''}>Semana {w}</option>"
        for w in sorted(weeks, reverse=True)
    ) if weeks else "<option>(sin semanas)</option>"

    # Lista (oculta) alternativa por si prefieres clics en lugar de select (queda dentro del <details>)
    list_html = ""
    if weeks:
        items = "\n".join(
            f"<li><a href='semana-{w}.html'>Semana {w}</a></li>"
            for w in sorted(weeks, reverse=True)
        )
        list_html = f"<ul class='week-list'>{items}</ul>"

    # Si no hay semanas aún
    iframe_src = f"semana-{show_iso}.html" if show_iso else "about:blank"
    current_label = show_iso or "(sin semanas generadas)"

    index_html = f"""<!doctype html>
<html lang="es">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{site_title}</title>
<style>
  :root {{ color-scheme: light dark; }}
  * {{ box-sizing: border-box; }}
  body {{ font-family: system-ui, -apple-system, Segoe UI, Roboto, Helvetica, Arial, sans-serif; margin: 28px; }}
  h1 {{ margin: 0 0 8px 0; font-size: 28px; }}
  .muted {{ color:#666; margin-bottom: 16px; }}
  #search {{ width: 100%; max-width: 360px; padding: 10px 12px; border-radius: 8px; border:1px solid #ddd; margin: 6px 0 14px 0; }}
  details {{ margin: 8px 0 14px 0; }}
  details > summary {{ cursor: pointer; user-select: none; font-weight: 600; }}
  .picker {{ display:flex; gap:10px; align-items:center; margin: 10px 0; }}
  select {{ padding: 8px 10px; border-radius: 8px; border:1px solid #ddd; min-width: 260px; }}
  .week-list {{ list-style:none; padding-left: 0; margin: 8px 0 0 0; columns: 2; column-gap: 24px; }}
  .week-list li {{ margin: 6px 0; break-inside: avoid; }}
  a {{ text-decoration: none; }}
  a:hover {{ text-decoration: underline; }}
  .current-info {{ margin: 10px 0; font-size: 14px; color:#666; }}
  iframe {{ width: 100%; height: 75vh; border: 1px solid #e5e5e5; border-radius: 12px; }}
  @media (prefers-color-scheme: dark) {{
    .muted {{ color:#aaa; }}
    #search {{ background:#111; color:#eee; border-color:#333; }}
    select {{ background:#111; color:#eee; border-color:#333; }}
    iframe {{ border-color:#333; }}
  }}
</style>
<h1>{site_title}</h1>
<div class="muted">Selecciona una semana o busca por fecha (YYYY-MM-DD). Debajo se muestra la semana actual.</div>

<!-- Buscador arriba -->
<input id="search" placeholder="Buscar (ej. 2025-10-01, 2025-10, 2025)">

<!-- Menú desplegable oculto con selector -->
<details>
  <summary>Elegir semana</summary>
  <div class="picker">
    <label for="week-select">Semana:</label>
    <select id="week-select">{options_html}</select>
    <a id="open-week" href="{iframe_src}" target="_blank">Abrir en nueva pestaña</a>
  </div>
  {list_html}
</details>

<div class="current-info">Semana mostrada: <strong>{current_label}</strong></div>
<iframe id="week-frame" src="{iframe_src}" loading="lazy"></iframe>

<script>
  // Filtro por texto: oculta <li> cuyo data-date no contenga la consulta
  (function(){{
    const input = document.getElementById('search');
    const list = document.querySelector('.week-list');
    if (input && list) {{
      input.addEventListener('input', () => {{
        const q = input.value.trim().toLowerCase();
        for (const li of list.querySelectorAll('li')) {{
          const t = (li.textContent || '').toLowerCase();
          li.style.display = t.includes(q) ? '' : 'none';
        }}
      }});
    }}
  }})();

  // Selector: cambia el src del iframe y el enlace "Abrir"
  (function(){{
    const sel = document.getElementById('week-select');
    const frame = document.getElementById('week-frame');
    const link = document.getElementById('open-week');
    const info = document.querySelector('.current-info strong');
    if (!sel || !frame) return;
    sel.addEventListener('change', () => {{
      const url = sel.value;
      frame.src = url;
      if (link) link.href = url;
      // extraer YYYY-MM-DD del nombre
      const m = url.match(/semana-(\\d{{4}}-\\d{{2}}-\\d{{2}})\\.html/);
      info && (info.textContent = m ? m[1] : url);
    }});
  }})();
</script>
</html>"""

    (docs / "index.html").write_text(index_html, encoding="utf-8")


# ---------- ICS helpers ----------
def unfold_ical_lines(text: str):
    out=[]; 
    for ln in text.splitlines():
        if ln.startswith(" ") and out: out[-1]+=ln[1:]
        else: out.append(ln)
    return out

def parse_params_and_value(raw: str):
    if ":" not in raw: return {}, raw
    left, value = raw.split(":",1)
    params={}
    for p in left.split(";")[1:]:
        if "=" in p: k,v=p.split("=",1); params[k.upper()]=v
        else: params[p.upper()]=""
    return params, value

def parse_dt(value: str, params: dict):
    if params.get("VALUE","").upper()=="DATE" or (len(value)==8 and value.isdigit()):
        y,m,d= int(value[:4]),int(value[4:6]),int(value[6:8])
        return datetime(y,m,d,0,0,tzinfo=MADRID), True
    if value.endswith("Z"):
        return datetime.strptime(value,"%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc).astimezone(MADRID), False
    tzid=params.get("TZID")
    if tzid:
        try: tzinfo=ZoneInfo(tzid)
        except: tzinfo=MADRID
        return datetime.strptime(value,"%Y%m%dT%H%M%S").replace(tzinfo=tzinfo).astimezone(MADRID), False
    return datetime.strptime(value,"%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc).astimezone(MADRID), False

def parse_events(ics_text: str):
    events=[]; cur=None
    for ln in unfold_ical_lines(ics_text):
        if ln=="BEGIN:VEVENT": cur={"SUMMARY":"","DESCRIPTION":"","LOCATION":"","DTSTART":None,"DTEND":None,"_DTSTART_PARAMS":{}, "_DTEND_PARAMS":{}}
        elif ln=="END:VEVENT": 
            if cur: events.append(cur); cur=None
        elif cur is not None:
            if ln.startswith("SUMMARY"): _,v=ln.split(":",1); cur["SUMMARY"]+=(v if not cur["SUMMARY"] else " "+v)
            elif ln.startswith("DESCRIPTION"): _,v=ln.split(":",1); cur["DESCRIPTION"]+=(v if not cur["DESCRIPTION"] else "\\n"+v)
            elif ln.startswith("LOCATION"): _,v=ln.split(":",1); cur["LOCATION"]+=(v if not cur["LOCATION"] else " "+v)
            elif ln.startswith("DTSTART"): p,v=parse_params_and_value(ln); cur["_DTSTART_PARAMS"]=p; cur["DTSTART"]=v
            elif ln.startswith("DTEND"):   p,v=parse_params_and_value(ln); cur["_DTEND_PARAMS"]=p; cur["DTEND"]=v
    out=[]
    for e in events:
        s,ad = parse_dt(e["DTSTART"], e["_DTSTART_PARAMS"]) if e["DTSTART"] else (None,False)
        en,_ = parse_dt(e["DTEND"], e["_DTEND_PARAMS"]) if e["DTEND"] else (None,False)
        def unesc(x): return (x or "").replace("\\,",",").replace("\\n","\n")
        out.append({"start":s,"end":en,"all_day":ad,"summary":unesc(e["SUMMARY"]),"description":unesc(e["DESCRIPTION"]),"location":unesc(e["LOCATION"])})
    return out

def fetch_ics(url: str) -> str:
    with urlopen(url, timeout=30) as r: return r.read().decode("utf-8","replace")

def events_for_day(events, target_day: date):
    day_start=datetime.combine(target_day,time(0,0,tzinfo=MADRID))
    day_end  =datetime.combine(target_day,time(23,59,tzinfo=MADRID))
    def occurs(ev):
        if ev["all_day"]: return ev["start"].date()==target_day
        s,e=ev["start"], ev["end"] or ev["start"]
        return not (e < day_start or s > day_end)
    return [ev for ev in events if ev["start"] and occurs(ev)]

def extract_menu_text(summary: str, description: str, tipo: str)->str:
    parts=[]
    if summary:
        m=re.search(rf"(?:men[úu]\s*{tipo}\s*[-—:]\s*)(.+)$", summary, re.IGNORECASE)
        if m: parts.append(m.group(1).strip())
    if description:
        for line in description.splitlines():
            ln=line.strip().strip("-•").strip()
            if not ln: continue
            if re.search(r"men[úu]\s*(normal|triturado)", ln, re.IGNORECASE): continue
            parts.append(ln)
    txt=", ".join(p for p in parts if p)
    return txt.replace(" | ", ", ").replace(" / ", ", ")

def find_menus_for_day(events, target_day: date):
    todays=events_for_day(events, target_day)
    normal, triturado = "", ""
    for ev in todays:
        s=ev["summary"] or ""; d=ev["description"] or ""
        if re.search(r"^men[úu]\s*normal\b", s, re.IGNORECASE):
            extra=extract_menu_text(s,d,"normal")
            normal = (normal + ", " + extra).strip(", ") if normal and extra else (extra or normal)
        elif re.search(r"^men[úu]\s*triturado\b", s, re.IGNORECASE):
            extra=extract_menu_text(s,d,"triturado")
            triturado = (triturado + ", " + extra).strip(", ") if triturado and extra else (extra or triturado)
    return normal, triturado

# ---------- Clasificación ----------
def tokenize_items(text: str):
    if not text: return []
    raw=[t.strip(" .;:-–—") for t in text.split(",")]
    return [t for t in raw if t]

def categorize(items):
    cats=set(); low=" " + " ".join(items).lower() + " "
    for cat, words in KEYWORDS.items():
        for w in words:
            w=w.lower()
            if f" {w} " in low or f" {w}," in low: cats.add(cat); break
    return cats

# ---------- Rotación ----------
def pop_rotating(q: deque, avoid_last: str|None=None):
    for _ in range(len(q)):
        x=q[0]
        if avoid_last is None or x!=avoid_last: q.rotate(-1); return x
        q.rotate(-1)
    x=q[0]; q.rotate(-1); return x

def pick_fruit(last_fruit, triturado):
    f=pop_rotating(FRUTAS, last_fruit)
    if triturado: return f, f"{f} madura en compota/triturada"
    prep="troceada"
    if f=="mandarina": prep="en gajos pequeños"
    elif f=="uvas": prep="sin pepitas y partidas"
    return f, f"{f} {prep}"

def pick_dairy(last_dairy, triturado):
    d=pop_rotating(LACTEOS, last_dairy)
    return d, f"{d} (sin azúcar)"

def pick_cereal(last_cereal, triturado):
    c=pop_rotating(CEREALES, last_cereal)
    if c=="copos de avena": return c, ("avena fina cocida (papilla)" if triturado else "copos de avena (30 g)")
    if "tortitas" in c: return c, f"{c} (2 uds, sin sal)"
    if "pan" in c or "tostada" in c or "biscotes" in c: return c, f"{c} tierno"
    return c, c

def pick_untar(untar_rest):
    if untar_rest<=0: return None, None
    u=pop_rotating(UNTAR)
    return u, f"{u} (1 cdita, textura fina)"

def pick_topping():
    t=pop_rotating(TOPPINGS)
    return t, f"{t} (pizca)"

# ---------- Generación meriendas (devuelve propuestas + ítems contables) ----------
def sugerir_meriendas(cats_day: set, triturado: bool, memoria, cupos):
    combos = COMBOS_TRITURADO if triturado else COMBOS_NORMAL
    valid=[c for c in combos if not ((cats_day & PROTE_CAT) and any(x in PROTE_CAT for x in c))]

    propuestas=[]; items_opt1=[]; items_opt2=[]
    for idx in (1,2):
        if not valid: break
        combo=valid[min(idx-1, len(valid)-1)]
        partes=[]; items=[]
        if "fruta" in combo:
            f, ft = pick_fruit(memoria["last_fruit"], triturado); memoria["last_fruit"]=f
            partes.append(ft); items.append(f)
        if "lacteo" in combo:
            d, dt = pick_dairy(memoria["last_dairy"], triturado); memoria["last_dairy"]=d
            partes.append(dt); items.append(d)
        if "cereal" in combo:
            c, ct = pick_cereal(memoria["last_cereal"], triturado); memoria["last_cereal"]=c
            partes.append(ct)
            etiqueta = c if c!="copos de avena" else "copos de avena (ración)"
            if "tortitas" in c: etiqueta = c + " (2 uds)"
            items.append(etiqueta)
        if "untar" in combo:
            u, ut = pick_untar(cupos["untar"])
            if u: cupos["untar"]-=1; partes.append(ut); items.append(u)
        if "topping" in combo:
            t, tt = pick_topping(); partes.append(tt); items.append(t)

        propuestas.append(" + ".join(partes))
        (items_opt1 if idx==1 else items_opt2).extend(items)

    return propuestas, items_opt1, items_opt2

# ---------- Presentación consola + captura HTML ----------
def print_day(events, target_day: date, agg1=None, agg2=None, memoria=None, cupos=None, capture_html=False):
    normal_txt, triturado_txt = find_menus_for_day(events, target_day)
    print(f"{target_day.strftime('%d/%m/%Y')} (Europe/Madrid)\n")
    html_lines=[f"<h3>{target_day.strftime('%d/%m/%Y')} (Europe/Madrid)</h3>"]

    if not normal_txt and not triturado_txt:
        msg = "➡️  Fin de semana" if target_day.weekday()>=5 else "➡️  Festivo / No lectivo"
        print(msg+"\n"); html_lines.append(f"<div class='menu'>{msg}</div>")
        return "\n".join(html_lines) if capture_html else None

    memoria = memoria or {"last_fruit":None,"last_dairy":None,"last_cereal":None}
    cupos   = cupos   or {"untar": LIMITES["untar"]}

    # NORMAL
    if normal_txt:
        items = tokenize_items(normal_txt); cats = categorize(items)
        print(f"Menú normal: {normal_txt}")
        snacks, items1, items2 = sugerir_meriendas(cats, False, memoria, cupos)
        for i,s in enumerate(snacks,1): print(f"  - Merienda {i}: {s}")
        print()
        if agg1 is not None:
            for it in items1: agg1[it]+=1
        if agg2 is not None:
            for it in items2: agg2[it]+=1
        html_lines.append(f"<div class='menu'><strong>Menú normal:</strong> {normal_txt}</div>")
        for i,s in enumerate(snacks,1): html_lines.append(f"<div class='snack'>Merienda {i}: {s}</div>")
    else:
        print("Menú normal: (no encontrado)\n")
        html_lines.append("<div class='menu'><strong>Menú normal:</strong> (no encontrado)</div>")

    # TRITURADO
    if triturado_txt:
        items = tokenize_items(triturado_txt); cats = categorize(items)
        print(f"Menú triturado: {triturado_txt}")
        snacks, items1, items2 = sugerir_meriendas(cats, True, memoria, cupos)
        for i,s in enumerate(snacks,1): print(f"  - Merienda {i}: {s}")
        print()
        if agg1 is not None:
            for it in items1: agg1[it]+=1
        if agg2 is not None:
            for it in items2: agg2[it]+=1
        html_lines.append(f"<div class='menu'><strong>Menú triturado:</strong> {triturado_txt}</div>")
        for i,s in enumerate(snacks,1): html_lines.append(f"<div class='snack'>Merienda {i}: {s}</div>")
    else:
        print("Menú triturado: (no encontrado)\n")
        html_lines.append("<div class='menu'><strong>Menú triturado:</strong> (no encontrado)</div>")

    return "\n".join(html_lines) if capture_html else None

# ---------- Salida Markdown ----------
def print_markdown_table(title: str, counter: dict):
    print(title)
    print("| Producto | Unidades |")
    print("|---|---:|")
    if not counter: print("| (sin ítems) | 0 |")
    else:
        for k in sorted(counter.keys(), key=lambda x: x.lower()):
            print(f"| {k} | {counter[k]} |")
    print()

# ---------- HTML bonito con iconos (emojis) ----------
def icon_for(product: str) -> str:
    p = product.lower()
    p = re.sub(r"\s*\(.*?\)\s*$", "", p)  # quita "(2 uds)", "(ración)", etc.
    # Frutas
    FR_ICON = {
        "plátano":"🍌","platano":"🍌","manzana":"🍎","pera":"🍐","mandarina":"🍊","naranja":"🍊",
        "uvas":"🍇","melocotón":"🍑","melocoton":"🍑","ciruela":"🟣","kiwi":"🥝","fresas":"🍓","fresa":"🍓","arándanos":"🫐","arandanos":"🫐"
    }
    for k,v in FR_ICON.items():
        if p.startswith(k): return v
    # Lácteos
    if any(x in p for x in ["yogur","yogurt","kéfir","kefir","queso fresco batido","requesón","requeson","skyr","leche"]): return "🥛"
    # Cereales / pan
    if "copos de avena" in p or "avena" in p: return "🌾"
    if "tortitas" in p: return "🫓"
    if "pan" in p or "tostada" in p or "biscotes" in p: return "🍞"
    # Untables / semillas / toppings
    if "hummus" in p: return "🧆"
    if "cacahuete" in p or "almendra" in p or "tahini" in p: return "🥜"
    if "semillas" in p or "sésamo" in p or "chía" in p: return "🌱"
    if "canela" in p: return "🧂"
    # Genérico
    return "🛒"

def render_html_week(monday: date, daily_blocks, title1, agg1, title2, agg2):
        # --- iconos por producto (igual que en tu script) ---
        def icon_for(product: str) -> str:
            p = product.lower()
            p = re.sub(r"\s*\(.*?\)\s*$", "", p)  # quita "(2 uds)", "(ración)", etc.
            FR_ICON = {
                "plátano":"🍌","platano":"🍌","manzana":"🍎","pera":"🍐","mandarina":"🍊","naranja":"🍊",
                "uvas":"🍇","melocotón":"🍑","melocoton":"🍑","ciruela":"🟣","kiwi":"🥝","fresas":"🍓",
                "fresa":"🍓","arándanos":"🫐","arandanos":"🫐"
            }
            for k,v in FR_ICON.items():
                if p.startswith(k): return v
            if any(x in p for x in ["yogur","yogurt","kéfir","kefir","queso fresco batido","requesón","requeson","skyr","leche"]): return "🥛"
            if "copos de avena" in p or "avena" in p: return "🌾"
            if "tortitas" in p: return "🫓"
            if "pan" in p or "tostada" in p or "biscotes" in p: return "🍞"
            if "hummus" in p: return "🧆"
            if "cacahuete" in p or "almendra" in p or "tahini" in p: return "🥜"
            if "semillas" in p or "sésamo" in p or "chía" in p: return "🌱"
            if "canela" in p: return "🧂"
            return "🛒"

        # --- tabla HTML para la lista de la compra ---
        def html_table(title, counter):
            rows = []
            if counter:
                for k in sorted(counter.keys(), key=lambda x: x.lower()):
                    rows.append(f"<tr><td><span class='ico'>{icon_for(k)}</span> {k}</td><td class='num'>{counter[k]}</td></tr>")
            else:
                rows.append("<tr><td>(sin ítems)</td><td class='num'>0</td></tr>")
            return f"""
            <h2>{title}</h2>
            <table class="shopping">
            <thead><tr><th>Producto</th><th>Unidades</th></tr></thead>
            <tbody>
                {''.join(rows)}
            </tbody>
            </table>"""

        # --- grid semanal estilo calendario (L→D) ---
        week_days = ["Lunes","Martes","Miércoles","Jueves","Viernes","Sábado","Domingo"]
        cells = []
        for i in range(7):
            d = monday + timedelta(days=i)
            # Encabezado limpio con nombre del día y fecha corta
            head = f"<div class='cell-head'><div class='dow'>{week_days[i]}</div><div class='date'>{d.strftime('%d/%m')}</div></div>"
            # Contenido del día: ocultamos h3 internos de daily_blocks para no duplicar cabecera
            content = f"<div class='cell-body'>{daily_blocks[i] if i < len(daily_blocks) else ''}</div>"
            cells.append(f"<div class='cell'>{head}{content}</div>")

        days_html = "\n".join(cells)

        # --- estilos: calendario en grid con tarjetas y tablas con iconos ---
        style = """
        <style>
        :root { color-scheme: light dark; }
        * { box-sizing: border-box; }
        body { font-family: system-ui, -apple-system, Segoe UI, Roboto, Helvetica, Arial, sans-serif; margin: 28px; }
        h1 { margin: 0 0 6px 0; font-size: 28px; }
        h2 { margin: 28px 0 10px 0; font-size: 20px; }
        .muted { color: #666; font-size: 14px; margin-bottom: 20px; }

        .week-grid {
            display: grid;
            grid-template-columns: repeat(7, 1fr);
            gap: 12px;
            margin: 12px 0 24px 0;
        }
        /* responsive: en móviles 1-2-3 columnas */
        @media (max-width: 1200px) { .week-grid { grid-template-columns: repeat(4, 1fr); } }
        @media (max-width: 900px)  { .week-grid { grid-template-columns: repeat(3, 1fr); } }
        @media (max-width: 640px)  { .week-grid { grid-template-columns: repeat(2, 1fr); } }
        @media (max-width: 420px)  { .week-grid { grid-template-columns: 1fr; } }

        .cell {
            border: 1px solid #e5e5e5;
            border-radius: 12px;
            background: #fafafa;
            display: flex;
            flex-direction: column;
            min-height: 160px;
            overflow: hidden;
        }
        .cell-head {
            display: flex; align-items: baseline; gap: 8px;
            padding: 10px 12px;
            border-bottom: 1px solid #eee;
            background: #f7f7f7;
        }
        .dow { font-weight: 600; }
        .date { margin-left: auto; color: #777; font-variant-numeric: tabular-nums; }

        .cell-body { padding: 10px 12px; }
        /* Oculta h3 internos del bloque capturado para no duplicar fecha */
        .cell-body h3 { display: none; }
        .cell-body .menu { margin: 4px 0 8px 0; }
        .cell-body .snack { margin: 2px 0; padding-left: 2px; }

        table.shopping { border-collapse: collapse; width: 100%; margin-top: 8px; }
        table.shopping th, table.shopping td { border: 1px solid #e5e5e5; padding: 10px 12px; }
        table.shopping th { text-align: left; background: #f3f3f3; }
        table.shopping td.num { text-align: right; width: 120px; }
        .ico { display:inline-block; width: 1.4em; text-align:center; margin-right: 6px; }

        @media (prefers-color-scheme: dark) {
            body { background: #111; color: #eee; }
            .muted { color: #aaa; }
            .cell { background: #1a1a1a; border-color:#333; }
            .cell-head { background:#222; border-bottom-color:#333; }
            table.shopping th, table.shopping td { border-color:#333; }
            table.shopping th { background:#222; }
        }

        @media print { .muted { display:none } body { margin: 0; } }
        </style>
        """

        html = f"""<!doctype html>
    <html lang="es">
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Meriendas de la semana</title>
    {style}
    <body>
    <h1>Meriendas de la semana</h1>
    <div class="muted">Semana que empieza el {monday.strftime('%d/%m/%Y')}</div>

    <div class="week-grid">
        {days_html}
    </div>

    {html_table(title1, agg1)}
    {html_table(title2, agg2)}
    </body>
    </html>"""
        return html


# ---------- Main ----------
def main():
    ap = argparse.ArgumentParser(description="Menú (día/semana) + meriendas 2–3 años + listas de la compra (Markdown/HTML con iconos).")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--date", help="Día (YYYY-MM-DD).")
    g.add_argument("--this-week", action="store_true", help="Lunes..Domingo de esta semana.")
    g.add_argument("--week-start", help="Lunes de la semana (YYYY-MM-DD).")
    ap.add_argument("--html", help="Ruta de salida para generar HTML (p.ej., semana.html).")
    args = ap.parse_args()

    try:
        ics = fetch_ics(PUBLIC_ICS)
    except Exception as e:
        print(f"[Error] No se pudo descargar el ICS: {e}")
        return
    events = parse_events(ics)

    if args.this_week or args.week_start:
        if args.week_start:
            try: monday = datetime.strptime(args.week_start, "%Y-%m-%d").date()
            except: raise SystemExit("Formato inválido en --week-start (YYYY-MM-DD).")
        else:
            today = datetime.now(MADRID).date()
            monday = today - timedelta(days=today.weekday())

        memoria = {"last_fruit":None,"last_dairy":None,"last_cereal":None}
        cupos   = {"untar": LIMITES["untar"]}

        agg_opt1 = defaultdict(int)
        agg_opt2 = defaultdict(int)
        daily_blocks=[]

        for i in range(7):
            d = monday + timedelta(days=i)
            html_frag = print_day(events, d, agg_opt1, agg_opt2, memoria, cupos, capture_html=True)
            daily_blocks.append(html_frag or "")
            if i<6: print("-"*60)

        print("="*60)
        print_markdown_table("**Lista de la compra — Opción 1 (todas las ‘Merienda 1’ de la semana)**", agg_opt1)
        print_markdown_table("**Lista de la compra — Opción 2 (todas las ‘Merienda 2’ de la semana)**", agg_opt2)

        if args.html:
            html = render_html_week(
                monday,
                daily_blocks,
                "Lista de la compra — Opción 1 (todas las ‘Merienda 1’ de la semana)",
                dict(agg_opt1),
                "Lista de la compra — Opción 2 (todas las ‘Merienda 2’ de la semana)",
                dict(agg_opt2),
            )
            with open(args.html, "w", encoding="utf-8") as f:
                f.write(html)
            print(f"\n[✓] HTML generado: {args.html}")
            build_index_page(Path(args.html).parent, site_title="Menús y meriendas")

    else:
        target = datetime.now(MADRID).date() if not args.date else datetime.strptime(args.date,"%Y-%m-%d").date()
        print_day(events, target)

if __name__ == "__main__":
    main()
