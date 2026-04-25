import streamlit as st
import sqlite3
import os
from datetime import datetime
import base64
import pandas as pd

st.set_page_config(page_title="DOROTHY", page_icon="📖", layout="wide", initial_sidebar_state="expanded")

# ================= CONFIGURACIÓN Y CARPETAS =================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads/covers")
IMAGES_FOLDER = os.path.join(BASE_DIR, "uploads/images")
CHAPTER_IMAGES = os.path.join(BASE_DIR, "uploads/chapter_images")
CHAPTER_FILES = os.path.join(BASE_DIR, "uploads/chapter_files")
CUSTOM_BG_FOLDER = os.path.join(BASE_DIR, "uploads/custom_bg")

for f in [UPLOAD_FOLDER, IMAGES_FOLDER, CHAPTER_IMAGES, CHAPTER_FILES, CUSTOM_BG_FOLDER]:
    if not os.path.exists(f):
        os.makedirs(f)

# ================= BASE DE DATOS =================
def init_db():
    conn = sqlite3.connect('dorothy.db')
    c = conn.cursor()
    
    # Tablas principales
    c.execute('''CREATE TABLE IF NOT EXISTS libros (
        id INTEGER PRIMARY KEY AUTOINCREMENT, titulo TEXT NOT NULL, autor TEXT, tipo TEXT,
        categoria TEXT, portada TEXT, puntuacion INTEGER, estado_lectura TEXT,
        fecha_inicio DATE, fecha_fin DATE, resumen TEXT, tropes TEXT,
        deleted BOOLEAN DEFAULT 0, deleted_at TIMESTAMP,
        fecha_agregado TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS capitulos (
        id INTEGER PRIMARY KEY AUTOINCREMENT, libro_id INTEGER, numero_capitulo INTEGER,
        titulo_capitulo TEXT, opinion TEXT, puntuacion INTEGER, fecha_lectura DATE,
        FOREIGN KEY (libro_id) REFERENCES libros (id))''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS chapter_images (
        id INTEGER PRIMARY KEY AUTOINCREMENT, capitulo_id INTEGER, ruta_imagen TEXT,
        descripcion TEXT, FOREIGN KEY (capitulo_id) REFERENCES capitulos (id))''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS chapter_files (
        id INTEGER PRIMARY KEY AUTOINCREMENT, capitulo_id INTEGER, ruta_archivo TEXT,
        nombre_original TEXT, tipo_archivo TEXT, tamano INTEGER,
        FOREIGN KEY (capitulo_id) REFERENCES capitulos (id))''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS frases (
        id INTEGER PRIMARY KEY AUTOINCREMENT, libro_id INTEGER, frase TEXT, pagina INTEGER,
        FOREIGN KEY (libro_id) REFERENCES libros (id))''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS imagenes (
        id INTEGER PRIMARY KEY AUTOINCREMENT, libro_id INTEGER, ruta_imagen TEXT,
        descripcion TEXT, fecha_subida TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (libro_id) REFERENCES libros (id))''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS anotaciones (
        id INTEGER PRIMARY KEY AUTOINCREMENT, libro_id INTEGER, anotacion TEXT,
        fecha TIMESTAMP DEFAULT CURRENT_TIMESTAMP, FOREIGN KEY (libro_id) REFERENCES libros (id))''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS personalizaciones (
        id INTEGER PRIMARY KEY AUTOINCREMENT, libro_id INTEGER UNIQUE, fondo_pantalla TEXT,
        tipo_fuente TEXT DEFAULT 'Arial', color_fuente TEXT DEFAULT '#2d3436',
        tamano_fuente INTEGER DEFAULT 16, tamano_titulo INTEGER DEFAULT 32,
        decoracion_floral BOOLEAN DEFAULT 0, FOREIGN KEY (libro_id) REFERENCES libros (id))''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS personalizacion_inicio (
        id INTEGER PRIMARY KEY AUTOINCREMENT, fondo_pantalla TEXT,
        color_titulo TEXT DEFAULT '#ffffff', tamano_titulo INTEGER DEFAULT 72)''')
    
    # Migraciones automáticas
    migrations = [
        ("libros", "deleted", "BOOLEAN DEFAULT 0"),
        ("libros", "deleted_at", "TIMESTAMP"),
        ("libros", "tropes", "TEXT"),
        ("personalizaciones", "tamano_titulo", "INTEGER DEFAULT 32"),
        ("imagenes", "fecha_subida", "TIMESTAMP DEFAULT CURRENT_TIMESTAMP")
    ]
    
    for table, col, dtype in migrations:
        try:
            c.execute(f"PRAGMA table_info({table})")
            columns = [info[1] for info in c.fetchall()]
            if col not in columns:
                c.execute(f"ALTER TABLE {table} ADD COLUMN {col} {dtype}")
        except: pass
            
    conn.commit()
    return conn

# ================= UTILIDADES SEGURAS =================
def guardar_archivo_seguro(file_obj, carpeta, nombre):
    """Guarda archivo manejando errores de disco/permisos"""
    if not file_obj: return None
    try:
        os.makedirs(carpeta, exist_ok=True)
        ruta = os.path.join(carpeta, nombre)
        with open(ruta, "wb") as f:
            f.write(file_obj.getbuffer())
        return os.path.abspath(ruta)
    except Exception as e:
        st.error(f"Error al guardar {nombre}: {e}")
        return None

def eliminar_archivo_seguro(ruta):
    if ruta and os.path.exists(ruta):
        try: os.remove(ruta)
        except: pass

def get_file_size(ruta):
    if ruta and os.path.exists(ruta):
        size = os.path.getsize(ruta)
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024: return f"{size:.1f} {unit}"
            size /= 1024
    return "0 B"

# ================= CRUD LIBROS =================
def agregar_libro(titulo, autor, tipo, categoria, portada, puntuacion, estado, fi, ff, resumen, tropes):
    conn = init_db(); c = conn.cursor()
    c.execute('INSERT INTO libros (titulo,autor,tipo,categoria,portada,puntuacion,estado_lectura,fecha_inicio,fecha_fin,resumen,tropes) VALUES (?,?,?,?,?,?,?,?,?,?,?)',
              (titulo,autor,tipo,categoria,portada,puntuacion,estado,fi,ff,resumen,tropes))
    conn.commit(); lid=c.lastrowid; conn.close(); return lid

def obtener_libros(fc=None, ft=None, busq=None):
    conn = init_db(); c = conn.cursor()
    q, p = "SELECT * FROM libros WHERE deleted=0", []
    if fc and fc!="Todas": q+=" AND categoria=?"; p.append(fc)
    if ft and ft!="Todos": q+=" AND tipo=?"; p.append(ft)
    if busq: q+=" AND (titulo LIKE ? OR autor LIKE ?)"; p.extend([f"%{busq}%",f"%{busq}%"])
    q+=" ORDER BY fecha_agregado DESC"
    c.execute(q, p); r=c.fetchall(); conn.close(); return r

def obtener_libro(lid):
    conn = init_db(); c = conn.cursor(); c.execute("SELECT * FROM libros WHERE id=?", (lid,)); r=c.fetchone(); conn.close(); return r

def actualizar_libro(lid, **kw):
    conn = init_db(); c = conn.cursor()
    c.execute(f"UPDATE libros SET {', '.join([f'{k}=?' for k in kw.keys()])} WHERE id=?", list(kw.values())+[lid])
    conn.commit(); conn.close()

def mover_a_papelera(lid):
    conn = init_db(); c = conn.cursor()
    c.execute("UPDATE libros SET deleted=1, deleted_at=CURRENT_TIMESTAMP WHERE id=?", (lid,))
    conn.commit(); conn.close()

def restaurar_libro(lid):
    conn = init_db(); c = conn.cursor()
    c.execute("UPDATE libros SET deleted=0, deleted_at=NULL WHERE id=?", (lid,))
    conn.commit(); conn.close()

def eliminar_definitivamente(lid):
    conn = init_db(); c = conn.cursor()
    # Eliminar archivos
    c.execute("SELECT portada FROM libros WHERE id=?", (lid,))
    row = c.fetchone()
    if row and row[0]: eliminar_archivo_seguro(row[0])
    
    c.execute("SELECT ruta_imagen FROM imagenes WHERE libro_id=?", (lid,))
    for r in c.fetchall(): eliminar_archivo_seguro(r[0])
    
    c.execute("SELECT ruta_imagen FROM chapter_images WHERE capitulo_id IN (SELECT id FROM capitulos WHERE libro_id=?)", (lid,))
    for r in c.fetchall(): eliminar_archivo_seguro(r[0])
    
    c.execute("SELECT ruta_archivo FROM chapter_files WHERE capitulo_id IN (SELECT id FROM capitulos WHERE libro_id=?)", (lid,))
    for r in c.fetchall(): eliminar_archivo_seguro(r[0])
    
    # Eliminar DB
    tables = ["chapter_files", "chapter_images", "capitulos", "frases", "anotaciones", "personalizaciones"]
    for t in tables:
        c.execute(f"DELETE FROM {t} WHERE {'capitulo_id IN (SELECT id FROM capitulos WHERE libro_id=?)' if 'chapter' in t else 'libro_id'}=?", (lid,))
        
    c.execute("DELETE FROM imagenes WHERE libro_id=?", (lid,))
    c.execute("DELETE FROM libros WHERE id=?", (lid,))
    
    conn.commit(); conn.close()

def obtener_papelera():
    conn = init_db(); c = conn.cursor()
    c.execute("SELECT * FROM libros WHERE deleted=1 ORDER BY deleted_at DESC")
    r=c.fetchall(); conn.close(); return r

# ================= CRUD CAPÍTULOS =================
def agregar_capitulo(lid, num, tit, op, punt, fecha):
    conn = init_db(); c = conn.cursor()
    c.execute("INSERT INTO capitulos (libro_id,numero_capitulo,titulo_capitulo,opinion,puntuacion,fecha_lectura) VALUES (?,?,?,?,?,?)",
              (lid,num,tit,op,punt,fecha))
    conn.commit(); cid=c.lastrowid; conn.close(); return cid

def obtener_capitulos(lid):
    conn = init_db(); c = conn.cursor(); c.execute("SELECT * FROM capitulos WHERE libro_id=? ORDER BY numero_capitulo", (lid,)); r=c.fetchall(); conn.close(); return r

def actualizar_capitulo(cid, **kw):
    conn = init_db(); c = conn.cursor()
    c.execute(f"UPDATE capitulos SET {', '.join([f'{k}=?' for k in kw.keys()])} WHERE id=?", list(kw.values())+[cid])
    conn.commit(); conn.close()

def eliminar_capitulo(cid):
    conn = init_db(); c = conn.cursor()
    c.execute("SELECT ruta_imagen FROM chapter_images WHERE capitulo_id=?", (cid,))
    for r in c.fetchall(): eliminar_archivo_seguro(r[0])
    c.execute("SELECT ruta_archivo FROM chapter_files WHERE capitulo_id=?", (cid,))
    for r in c.fetchall(): eliminar_archivo_seguro(r[0])
    c.execute("DELETE FROM chapter_images WHERE capitulo_id=?", (cid,))
    c.execute("DELETE FROM chapter_files WHERE capitulo_id=?", (cid,))
    c.execute("DELETE FROM capitulos WHERE id=?", (cid,))
    conn.commit(); conn.close()

def agregar_imagen_capitulo(cid, ruta, desc):
    conn = init_db(); c = conn.cursor()
    c.execute("INSERT INTO chapter_images (capitulo_id, ruta_imagen, descripcion) VALUES (?,?,?)", (cid, ruta, desc))
    conn.commit(); conn.close()

def obtener_imagenes_capitulo(cid):
    conn = init_db(); c = conn.cursor()
    c.execute("SELECT * FROM chapter_images WHERE capitulo_id=?", (cid,))
    r=c.fetchall(); conn.close(); return r

def eliminar_imagen_capitulo(iid, ruta):
    eliminar_archivo_seguro(ruta)
    conn = init_db(); c = conn.cursor()
    c.execute("DELETE FROM chapter_images WHERE id=?", (iid,))
    conn.commit(); conn.close()

def agregar_archivo_capitulo(cid, ruta, nombre_orig, tipo, tamano):
    conn = init_db(); c = conn.cursor()
    c.execute("INSERT INTO chapter_files (capitulo_id, ruta_archivo, nombre_original, tipo_archivo, tamano) VALUES (?,?,?,?,?)",
              (cid, ruta, nombre_orig, tipo, tamano))
    conn.commit(); conn.close()

def obtener_archivos_capitulo(cid):
    conn = init_db(); c = conn.cursor()
    c.execute("SELECT * FROM chapter_files WHERE capitulo_id=?", (cid,))
    r=c.fetchall(); conn.close(); return r

# ================= CRUD GALERÍA =================
def agregar_imagen_galeria(lid, ruta, desc):
    conn = init_db(); c = conn.cursor()
    c.execute("INSERT INTO imagenes (libro_id, ruta_imagen, descripcion) VALUES (?,?,?)", (lid, ruta, desc))
    conn.commit(); conn.close()

def obtener_imagenes_galeria(lid):
    conn = init_db(); c = conn.cursor()
    try:
        c.execute("SELECT * FROM imagenes WHERE libro_id=? ORDER BY fecha_subida DESC", (lid,))
    except:
        c.execute("SELECT * FROM imagenes WHERE libro_id=? ORDER BY id DESC", (lid,))
    r=c.fetchall(); conn.close(); return r

def eliminar_imagen_galeria(iid, ruta):
    eliminar_archivo_seguro(ruta)
    conn = init_db(); c = conn.cursor()
    c.execute("DELETE FROM imagenes WHERE id=?", (iid,))
    conn.commit(); conn.close()

# ================= CRUD FRASES Y ANOTACIONES =================
def agregar_frase(lid, frase, pag):
    conn = init_db(); c = conn.cursor(); c.execute("INSERT INTO frases (libro_id,frase,pagina) VALUES (?,?,?)", (lid,frase,pag)); conn.commit(); conn.close()
def obtener_frases(lid):
    conn = init_db(); c = conn.cursor(); c.execute("SELECT * FROM frases WHERE libro_id=?", (lid,)); r=c.fetchall(); conn.close(); return r
def actualizar_frase(fid, frase, pagina):
    conn = init_db(); c = conn.cursor(); c.execute("UPDATE frases SET frase=?, pagina=? WHERE id=?", (frase,pagina,fid)); conn.commit(); conn.close()
def eliminar_frase(fid):
    conn = init_db(); c = conn.cursor(); c.execute("DELETE FROM frases WHERE id=?", (fid,)); conn.commit(); conn.close()

def agregar_anotacion(lid, anot):
    conn = init_db(); c = conn.cursor(); c.execute("INSERT INTO anotaciones (libro_id,anotacion) VALUES (?,?)", (lid,anot)); conn.commit(); conn.close()
def obtener_anotaciones(lid):
    conn = init_db(); c = conn.cursor(); c.execute("SELECT * FROM anotaciones WHERE libro_id=? ORDER BY fecha DESC", (lid,)); r=c.fetchall(); conn.close(); return r
def actualizar_anotacion(aid, texto):
    conn = init_db(); c = conn.cursor(); c.execute("UPDATE anotaciones SET anotacion=? WHERE id=?", (texto,aid)); conn.commit(); conn.close()
def eliminar_anotacion(aid):
    conn = init_db(); c = conn.cursor(); c.execute("DELETE FROM anotaciones WHERE id=?", (aid,)); conn.commit(); conn.close()

# ================= PERSONALIZACIÓN =================
FONDOS_LIBRO = {
    "Gradiente Púrpura Real": "linear-gradient(135deg, #667eea 0%, #764ba2 100%)",
    "Gradiente Atardecer Cálido": "linear-gradient(135deg, #ff9a9e 0%, #fecfef 100%)",
    "Gradiente Bosque Profundo": "linear-gradient(135deg, #11998e 0%, #38ef7d 100%)",
    "Gradiente Océano Nocturno": "linear-gradient(135deg, #2193b0 0%, #6dd5ed 100%)",
    "Gradiente Medianoche": "linear-gradient(135deg, #0f2027 0%, #203a43 50%, #2c5364 100%)",
    "Gradiente Fuego Dorado": "linear-gradient(135deg, #f12711 0%, #f5af19 100%)",
    "Gradiente Lavanda Suave": "linear-gradient(135deg, #a18cd1 0%, #fbc2eb 100%)",
    "Gradiente Carbón Elegante": "linear-gradient(135deg, #232526 0%, #414345 100%)",
    "Gradiente Rosa Pastel": "linear-gradient(135deg, #ffecd2 0%, #fcb69f 100%)",
    "Sólido Blanco Puro": "#ffffff",
    "Sólido Crema Pergamino": "#fdfbf7",
    "Sólido Negro Mate": "#121212",
    "Sólido Azul Marino": "#0a192f",
    "Sólido Gris Pizarra": "#2d3748",
    "Sólido Verde Esmeralda": "#064e3b"
}

def guardar_pers(lid, fondo, fuente, color, tam, ttit, floral):
    conn = init_db(); c = conn.cursor()
    c.execute("SELECT id FROM personalizaciones WHERE libro_id=?", (lid,))
    if c.fetchone():
        c.execute("UPDATE personalizaciones SET fondo_pantalla=?,tipo_fuente=?,color_fuente=?,tamano_fuente=?,tamano_titulo=?,decoracion_floral=? WHERE libro_id=?",
                  (fondo,fuente,color,tam,ttit,1 if floral else 0,lid))
    else:
        c.execute("INSERT INTO personalizaciones (libro_id,fondo_pantalla,tipo_fuente,color_fuente,tamano_fuente,tamano_titulo,decoracion_floral) VALUES (?,?,?,?,?,?,?)",
                  (lid,fondo,fuente,color,tam,ttit,1 if floral else 0))
    conn.commit(); conn.close()

def obtener_pers(lid):
    conn = init_db(); c = conn.cursor(); c.execute("SELECT * FROM personalizaciones WHERE libro_id=?", (lid,)); r=c.fetchone(); conn.close(); return r

def guardar_pers_inicio(fondo, color, tam):
    conn = init_db(); c = conn.cursor()
    c.execute("SELECT id FROM personalizacion_inicio")
    if c.fetchone():
        c.execute("UPDATE personalizacion_inicio SET fondo_pantalla=?,color_titulo=?,tamano_titulo=? WHERE id=1", (fondo,color,tam))
    else:
        c.execute("INSERT INTO personalizacion_inicio (fondo_pantalla,color_titulo,tamano_titulo) VALUES (?,?,?)", (fondo,color,tam))
    conn.commit(); conn.close()

def obtener_pers_inicio():
    conn = init_db(); c = conn.cursor(); c.execute("SELECT * FROM personalizacion_inicio LIMIT 1"); r=c.fetchone(); conn.close(); return r

# ================= CSS =================
def get_css(font='Arial', fsize=16, tsize=32, fondo_key=None, floral=False, fcolor='#2d3436'):
    bg_css = FONDOS_LIBRO.get(fondo_key, "linear-gradient(135deg, #667eea 0%, #764ba2 100%)")
    fmap = {"Playfair Display":"Playfair+Display","Times New Roman":"Times+New+Roman","Courier New":"Courier+New",
            "Arial":"Arial","Georgia":"Georgia","Verdana":"Verdana","Roboto":"Roboto","Lato":"Lato"}
    return f"""<style>
    @import url('https://fonts.googleapis.com/css2?family={fmap.get(font,'Arial')}:wght@300;400;600;700&display=swap');
    .stApp {{ background:{bg_css} no-repeat center center fixed; background-size:cover; font-family:'{font}',serif !important; font-size:{fsize}px !important; color:{fcolor} !important; }}
    .book-card {{ background:rgba(255,255,255,0.95); border-radius:15px; padding:15px; margin:10px; box-shadow:0 8px 16px rgba(0,0,0,0.1); text-align:center; transition:transform 0.2s; }}
    .book-card:hover {{ transform: translateY(-4px); }}
    .book-review {{ background:rgba(255,255,255,0.98); border-radius:20px; padding:40px; margin:20px; box-shadow:0 10px 30px rgba(0,0,0,0.15); color:{fcolor} !important; }}
    .section-title {{ color:{fcolor}; border-bottom:3px solid #0984e3; padding-bottom:10px; margin:30px 0 20px 0; font-size:1.8em; }}
    .quote-box {{ background:linear-gradient(135deg,#ffeaa7 0%,#fdcb6e 100%); border-left:5px solid #d63031; padding:20px; margin:15px 0; border-radius:10px; }}
    .trope-tag {{ display:inline-block; background:linear-gradient(135deg,#a29bfe 0%,#6c5ce7 100%); color:white; padding:5px 15px; border-radius:20px; margin:5px; }}
    .chapter-card {{ background:rgba(240,246,252,0.95); border-radius:10px; padding:20px; margin:15px 0; border-left:4px solid #0984e3; position:relative; }}
    .item-box {{ background:rgba(255,255,255,0.9); border-radius:10px; padding:15px; margin:10px 0; border:1px solid #ddd; }}
    .gallery-grid {{ display:grid; grid-template-columns:repeat(auto-fill, minmax(200px, 1fr)); gap:15px; margin:20px 0; }}
    .gallery-item {{ position:relative; border-radius:10px; overflow:hidden; box-shadow:0 4px 8px rgba(0,0,0,0.1); transition:transform 0.2s; background:#fff; }}
    .gallery-item:hover {{ transform:scale(1.02); }}
    .gallery-item img {{ width:100%; height:200px; object-fit:cover; display:block; }}
    .gallery-item-overlay {{ position:absolute; bottom:0; left:0; right:0; background:rgba(0,0,0,0.7); color:white; padding:8px; font-size:0.85em; }}
    .chapter-thumb-container {{ display:flex; flex-wrap:wrap; gap:10px; margin-top:10px; }}
    .chapter-thumb {{ width:120px; height:120px; object-fit:cover; border-radius:8px; cursor:pointer; border:2px solid transparent; }}
    .chapter-thumb:hover {{ border-color:#0984e3; }}
    .file-item {{ background:#f8f9fa; padding:10px; border-radius:8px; margin:8px 0; display:flex; align-items:center; justify-content:space-between; border:1px solid #eee; }}
    h1,h2,h3,h4 {{ font-family:'{font}',serif !important; color:{fcolor} !important; }}
    </style>"""

# ================= VISTAS =================
def vista_inicio():
    p = obtener_pers_inicio()
    bg_key = p[1] if p else "Gradiente Medianoche"
    bg_css = FONDOS_LIBRO.get(bg_key, FONDOS_LIBRO["Gradiente Medianoche"])
    tc = p[2] if p else '#ffffff'; ts = p[3] if p else 72
    st.markdown(f"""<div style="background:{bg_css} no-repeat center center fixed; background-size:cover; min-height:100vh; display:flex; flex-direction:column; align-items:center; justify-content:center; text-align:center;">
        <h1 style="font-size:{ts}px; color:{tc}; text-shadow:3px 3px 6px rgba(0,0,0,0.7); margin:0; font-weight:800; letter-spacing:2px;">DOROTHY</h1>
        <p style="font-size:24px; color:{tc}; margin-top:15px; opacity:0.9; font-style:italic;">Tu biblioteca personal</p>
    </div>""", unsafe_allow_html=True)
    if st.button("Entrar a la Biblioteca", type="primary"): st.session_state.lib=True; st.rerun()

def biblioteca_grid():
    st.title("DOROTHY - Biblioteca")
    st.markdown("---")
    libros = obtener_libros(st.session_state.fc, st.session_state.ft, st.session_state.bq)
    if not libros: st.info("No hay libros. ¡Agrega tu primero!"); return
    
    cols = st.columns(5)
    for i, lb in enumerate(libros):
        with cols[i%5]:
            st.markdown('<div class="book-card">', unsafe_allow_html=True)
            if lb[5] and os.path.exists(lb[5]): st.image(lb[5], use_container_width=True)
            else: st.markdown("<div style='background:#eee;height:280px;display:flex;align-items:center;justify-content:center;border-radius:10px;font-size:3em;'>📖</div>", unsafe_allow_html=True)
            st.markdown(f"<h4 style='margin:10px 0 5px;'>{lb[1]}</h4><p style='color:#666;margin:0;font-size:0.9em;'><i>{lb[2]}</i></p>", unsafe_allow_html=True)
            c1,c2 = st.columns(2)
            with c1:
                if st.button("Ver", key=f"v{lb[0]}", use_container_width=True): st.session_state.sel=lb[0]; st.rerun()
            with c2:
                if st.button("🗑️", key=f"d{lb[0]}", use_container_width=True, help="Mover a papelera"): 
                    mover_a_papelera(lb[0]); st.success("Movido a papelera"); st.rerun()
            st.markdown('</div>', unsafe_allow_html=True)

def vista_papelera():
    st.title("🗑️ Papelera de Libros")
    st.markdown("Aquí puedes restaurar libros eliminados o borrarlos permanentemente.")
    st.markdown("---")
    
    basura = obtener_papelera()
    if not basura:
        st.info("La papelera está vacía.")
        return
        
    for lb in basura:
        with st.expander(f"{lb[1]} (Eliminado: {lb[13] or 'Reciente'})"):
            c1,c2,c3 = st.columns([3,1,1])
            with c1: st.write(f"**Autor:** {lb[2]} | **Nota:** {lb[6]}/10")
            with c2:
                if st.button("♻️ Restaurar", key=f"res{lb[0]}"):
                    restaurar_libro(lb[0]); st.success("Restaurado"); st.rerun()
            with c3:
                if st.button("❌ Borrar Def.", key=f"def{lb[0]}", type="secondary"):
                    eliminar_definitivamente(lb[0]); st.warning("Eliminado permanentemente"); st.rerun()

def render_item(item, itype, lid, del_func, upd_func):
    with st.container():
        st.markdown('<div class="item-box">', unsafe_allow_html=True)
        if itype == 'frase':
            st.markdown(f'<p style="font-style:italic;margin:0;">"{item[2]}"</p>', unsafe_allow_html=True)
            st.caption(f"📄 Pág. {item[3] or 'N/A'}")
        elif itype == 'anotacion':
            st.markdown(f'<p style="margin:0;">{item[2]}</p>', unsafe_allow_html=True)
            st.caption(f"📅 {item[3]}")
        elif itype == 'capitulo':
            stars = "⭐"*item[5] if item[5] else ""
            st.markdown(f'<h4 style="margin:0;">📕 Cap. {item[2]}: {item[3] or "Sin título"}</h4>', unsafe_allow_html=True)
            st.caption(f"📅 {item[6]} | {stars}")
            if item[4]: st.markdown(f'<p style="font-style:italic;margin:5px 0 0;">{item[4]}</p>', unsafe_allow_html=True)
        
        c1,c2,c3 = st.columns([3,1,1])
        with c2:
            if st.button("✏️", key=f"e{itype}{item[0]}"): st.session_state[f"edit_{itype}"] = item[0]; st.rerun()
        with c3:
            if st.button("🗑️", key=f"d{itype}{item[0]}"): del_func(item[0]); st.rerun()
        st.markdown('</div>', unsafe_allow_html=True)
        
        if st.session_state.get(f"edit_{itype}") == item[0]:
            st.markdown("**Editando...**")
            with st.form(f"form_e{itype}{item[0]}"):
                if itype == 'frase':
                    nf=st.text_area("Frase", item[2], height=60); np=st.number_input("Pág.",0,9999,item[3] or 0)
                    if st.form_submit_button("Guardar"): upd_func(item[0], nf, np); del st.session_state[f"edit_{itype}"]; st.rerun()
                elif itype == 'anotacion':
                    na=st.text_area("Anotación", item[2], height=80)
                    if st.form_submit_button("Guardar"): upd_func(item[0], na); del st.session_state[f"edit_{itype}"]; st.rerun()
                elif itype == 'capitulo':
                    c1,c2=st.columns(2)
                    with c1: nn=st.number_input("Número",1,1000,item[2]); nt=st.text_input("Título",item[3] or "")
                    with c2: np=st.slider("Nota",1,10,item[5] or 5); nf=st.date_input("Fecha", datetime.strptime(item[6],"%Y-%m-%d") if item[6] else datetime.now())
                    no=st.text_area("Opinión", item[4] or "", height=80)
                    if st.form_submit_button("Guardar"):
                        upd_func(item[0], numero_capitulo=nn, titulo_capitulo=nt, opinion=no, puntuacion=np, fecha_lectura=str(nf))
                        del st.session_state[f"edit_{itype}"]; st.rerun()
                if st.button("Cancelar", key=f"ce{itype}{item[0]}"): del st.session_state[f"edit_{itype}"]; st.rerun()

def vista_detalle(lid):
    lb = obtener_libro(lid)
    if not lb: return
    
    p = obtener_pers(lid)
    bg=p[2] if p else "Gradiente Púrpura Real"; font=p[3] if p and p[3] else 'Arial'; fs=p[5] if p and p[5] else 16
    ts=p[6] if p and p[6] else 32; floral=bool(p[7]) if p and p[7] else False; fc=p[4] if p and p[4] else '#2d3436'
    
    st.markdown(get_css(font=font, fsize=fs, tsize=ts, fondo_key=bg, floral=floral, fcolor=fc), unsafe_allow_html=True)
    if floral: st.markdown('<div style="text-align:center;font-size:2em;margin:20px 0;">🌸 </div>', unsafe_allow_html=True)
    
    st.markdown('<div class="book-review"><div style="display:flex;gap:30px;flex-wrap:wrap;">', unsafe_allow_html=True)
    c1,c2 = st.columns([1,2])
    with c1:
        if lb[5] and os.path.exists(lb[5]): st.image(lb[5], use_container_width=True)
        else: st.markdown("<div style='background:#eee;height:400px;display:flex;align-items:center;justify-content:center;border-radius:10px;font-size:4em;'>📖</div>", unsafe_allow_html=True)
        st.markdown(f"<h3 style='text-align:center;'>{'⭐'*lb[6]}</h3><p style='text-align:center;font-size:1.2em;'>{lb[6]}/10</p>", unsafe_allow_html=True)
    with c2:
        st.markdown(f"<h1 style='font-size:{ts}px;'>{lb[1]}</h1><h3 style='color:#636e72;margin-top:0;'>por {lb[2] or 'Autor desconocido'}</h3><p><b>Tipo:</b> {lb[3]}</p><p><b>Categoría:</b> {lb[4] or 'Sin categoría'}</p><p><b>Estado:</b> {lb[7]}</p><p><b>Inicio:</b> {lb[8]}</p><p><b>Fin:</b> {lb[9]}</p>", unsafe_allow_html=True)
        if lb[11]:
            st.markdown("<h4 style='margin-top:30px;'>Tropes:</h4>", unsafe_allow_html=True)
            for t in lb[11].split(','): st.markdown(f"<span class='trope-tag'>{t.strip()}</span>", unsafe_allow_html=True)
    st.markdown("</div></div>", unsafe_allow_html=True)
    
    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(["Review", "Capítulos", "Galería", "Frases", "Anotaciones", "Personalizar"])
    
    with tab1:
        st.markdown("<h2 class='section-title'>Resumen & Review</h2>", unsafe_allow_html=True)
        if lb[10]: st.markdown(f"<div style='font-size:1.1em;line-height:1.8;padding:20px;background:rgba(240,240,240,0.5);border-radius:10px;'>{lb[10]}</div>", unsafe_allow_html=True)
        else: st.info("No hay review.")
        st.markdown("---")
        with st.form("edit_review"):
            nuevo = st.text_area("Modificar review", lb[10] or "", height=200, key=f"edrev_{lid}")
            if st.form_submit_button("Guardar", type="primary"): actualizar_libro(lid, resumen=nuevo); st.success("✅"); st.rerun()
            
    with tab2:
        st.markdown("<h2 class='section-title'>Capítulos</h2>", unsafe_allow_html=True)
        caps = obtener_capitulos(lid)
        if caps:
            for cap in caps:
                with st.container():
                    st.markdown('<div class="chapter-card">', unsafe_allow_html=True)
                    stars = "⭐"*cap[5] if cap[5] else ""
                    st.markdown(f"<h4>📕 Cap. {cap[2]}: {cap[3] or 'Sin título'}</h4>")
                    st.caption(f"📅 {cap[6]} | {stars}")
                    if cap[4]: st.markdown(f"<p style='font-style:italic'>{cap[4]}</p>")
                    
                    # Imágenes del capítulo (CORREGIDO CON ST.IMAGE)
                    imgs_cap = obtener_imagenes_capitulo(cap[0])
                    if imgs_cap:
                        st.markdown("**📷 Imágenes del Capítulo:**")
                        st.markdown('<div class="chapter-thumb-container">', unsafe_allow_html=True)
                        
                        # Usamos columnas para los thumbnails
                        cols_imgs = st.columns(min(4, len(imgs_cap)))
                        for idx, img_data in enumerate(imgs_cap):
                            with cols_imgs[idx % 4]:
                                image_path = img_data[2]
                                if os.path.exists(image_path):
                                    # USAMOS ST.IMAGE AQUÍ PARA QUE FUNCIONE
                                    st.image(image_path, use_container_width=True)
                                    
                                    if st.button("🗑️", key=f"delci{img_data[0]}_{lid}"):
                                        eliminar_imagen_capitulo(img_data[0], image_path)
                                        st.rerun()
                                else:
                                    st.warning("Img no encontrada")
                        st.markdown('</div>', unsafe_allow_html=True)
                    
                    # Archivos del capítulo
                    files_cap = obtener_archivos_capitulo(cap[0])
                    if files_cap:
                        st.markdown("**📎 Archivos adjuntos:**")
                        for f in files_cap:
                            if os.path.exists(f[2]):
                                st.markdown(f"""
                                    <div class="file-item">
                                        <div>
                                            <b>📄 {f[3]}</b><br>
                                            <small>{f[4]} • {get_file_size(f[5])}</small>
                                        </div>
                                        <div>
                                            <a href="file://{f[2]}" download target="_blank" style="text-decoration:none;background:#3498db;color:white;padding:5px 10px;border-radius:5px;margin-right:5px;">Descargar</a>
                                        </div>
                                    </div>
                                """, unsafe_allow_html=True)
                    
                    st.markdown('</div>', unsafe_allow_html=True)
                    
                    # Expander para agregar contenido
                    with st.expander(f"📎 Agregar contenido a Cap. {cap[2]}"):
                        c1, c2 = st.columns(2)
                        
                        # --- LÓGICA CORREGIDA PARA IMÁGENES DE CAPÍTULO ---
                        with c1:
                            st.markdown("**Agregar Imágenes**")
                            uploader_key_img = f"up_img_cap_{cap[0]}"
                            
                            if f"temp_imgs_cap_{cap[0]}" not in st.session_state:
                                st.session_state[f"temp_imgs_cap_{cap[0]}"] = []
                            
                            uploaded_imgs = st.file_uploader(
                                "Selecciona imágenes", 
                                type=['png','jpg','jpeg'], 
                                accept_multiple_files=True, 
                                key=uploader_key_img
                            )
                            
                            if uploaded_imgs:
                                new_files = [f for f in uploaded_imgs if f.name not in [x.name for x in st.session_state[f"temp_imgs_cap_{cap[0]}"]]]
                                if new_files:
                                    st.session_state[f"temp_imgs_cap_{cap[0]}"].extend(new_files)
                                    st.info(f"{len(new_files)} imagen(es) listas para subir.")
                            
                            if st.session_state[f"temp_imgs_cap_{cap[0]}"]:
                                st.write(f"**En cola:** {len(st.session_state[f'temp_imgs_cap_{cap[0]}'])} archivos")
                                if st.button("✅ Confirmar Subida al Capítulo", type="primary", key=f"btn_confirm_img_{cap[0]}"):
                                    count = 0
                                    for img in st.session_state[f"temp_imgs_cap_{cap[0]}"]:
                                        ruta = guardar_archivo_seguro(img, CHAPTER_IMAGES, f"cap{cap[0]}_{datetime.now().strftime('%H%M%S%f')}_{img.name}")
                                        if ruta:
                                            agregar_imagen_capitulo(cap[0], ruta, "")
                                            count += 1
                                    st.session_state[f"temp_imgs_cap_{cap[0]}"] = []
                                    st.success(f"✅ {count} imágenes subidas correctamente.")
                                    st.rerun()
                                
                                if st.button("❌ Cancelar", key=f"btn_cancel_img_{cap[0]}"):
                                    st.session_state[f"temp_imgs_cap_{cap[0]}"] = []
                                    st.rerun()

                        # --- LÓGICA CORREGIDA PARA ARCHIVOS DE CAPÍTULO ---
                        with c2:
                            st.markdown("**Agregar Archivos (PDF, etc)**")
                            uploader_key_file = f"up_file_cap_{cap[0]}"
                            
                            if f"temp_files_cap_{cap[0]}" not in st.session_state:
                                st.session_state[f"temp_files_cap_{cap[0]}"] = []
                            
                            uploaded_files = st.file_uploader(
                                "Selecciona archivos", 
                                type=['pdf','txt','doc','docx','zip'], 
                                accept_multiple_files=True, 
                                key=uploader_key_file
                            )
                            
                            if uploaded_files:
                                new_files = [f for f in uploaded_files if f.name not in [x.name for x in st.session_state[f"temp_files_cap_{cap[0]}"]]]
                                if new_files:
                                    st.session_state[f"temp_files_cap_{cap[0]}"].extend(new_files)
                                    st.info(f"{len(new_files)} archivo(s) listo(s).")
                            
                            if st.session_state[f"temp_files_cap_{cap[0]}"]:
                                st.write(f"**En cola:** {len(st.session_state[f'temp_files_cap_{cap[0]}'])} archivos")
                                if st.button("✅ Confirmar Subida Archivos", type="primary", key=f"btn_confirm_file_{cap[0]}"):
                                    count = 0
                                    for f in st.session_state[f"temp_files_cap_{cap[0]}"]:
                                        ruta = guardar_archivo_seguro(f, CHAPTER_FILES, f"cap{cap[0]}_{datetime.now().strftime('%H%M%S%f')}_{f.name}")
                                        if ruta:
                                            agregar_archivo_capitulo(cap[0], ruta, f.name, f.type, f.size)
                                            count += 1
                                    st.session_state[f"temp_files_cap_{cap[0]}"] = []
                                    st.success(f"✅ {count} archivos subidos.")
                                    st.rerun()
                                if st.button("❌ Cancelar", key=f"btn_cancel_file_{cap[0]}"):
                                    st.session_state[f"temp_files_cap_{cap[0]}"] = []
                                    st.rerun()

        else: st.info("No hay capítulos aún.")
        
        st.markdown("---")
        st.markdown("**➕ Agregar Nuevo Capítulo**")
        with st.form("new_cap"):
            c1,c2=st.columns(2)
            with c1: nn=st.number_input("Número",1,1000,1); nt=st.text_input("Título")
            with c2: np=st.slider("Nota",1,10,5); nf=st.date_input("Fecha", datetime.now())
            no=st.text_area("Opinión", height=80)
            if st.form_submit_button("Agregar Capítulo", type="primary"):
                agregar_capitulo(lid, nn, nt, no, np, str(nf))
                st.success("✅ Capítulo agregado"); st.rerun()
                
    with tab3:
        st.markdown("<h2 class='section-title'>🖼️ Galería de Imágenes Favoritas</h2>", unsafe_allow_html=True)
        st.markdown("Sube aquí tus imágenes favoritas del manhwa/libro")
        
        imgs = obtener_imagenes_galeria(lid)
        
        if imgs:
            # CORREGIDO: USAR ST.IMAGE EN LUGAR DE HTML DIRECTO
            cols = st.columns(3)
            for i, img_data in enumerate(imgs):
                with cols[i % 3]:
                    image_path = img_data[2] # La ruta está en la 3ra columna (índice 2)
                    description = img_data[3] or "Sin descripción"
                    
                    # VERIFICAMOS SI EL ARCHIVO EXISTE ANTES DE INTENTAR MOSTRARLO
                    if os.path.exists(image_path):
                        # USAMOS ST.IMAGE PARA MOSTRAR LA IMAGEN CORRECTAMENTE
                        st.image(image_path, caption=description, use_container_width=True)
                        
                        # Botón para eliminar
                        if st.button("🗑️", key=f"delgal_{img_data[0]}_{lid}", help="Eliminar"):
                            eliminar_imagen_galeria(img_data[0], image_path)
                            st.success("Imagen eliminada")
                            st.rerun() # Recargamos para ver los cambios
                    else:
                        st.warning(f"⚠️ Archivo no encontrado: `{image_path}`")
        else:
            st.info("📷 Aún no hay imágenes en la galería. ¡Sube tus favoritas!")
        
        st.markdown("---")
        st.markdown("**📤 Subir Imágenes a la Galería**")
        
        # --- LÓGICA DE SUBIDA CON ESTADO TEMPORAL ---
        uploader_key_gal = f"up_img_gal_{lid}"
        
        if f"temp_imgs_gal_{lid}" not in st.session_state:
            st.session_state[f"temp_imgs_gal_{lid}"] = []
        
        uploaded_gal = st.file_uploader(
            "Seleccionar imágenes",
            type=['png', 'jpg', 'jpeg'],
            accept_multiple_files=True,
            key=uploader_key_gal
        )
        
        if uploaded_gal:
            new_files = [f for f in uploaded_gal if f.name not in [x.name for x in st.session_state[f"temp_imgs_gal_{lid}"]]]
            if new_files:
                st.session_state[f"temp_imgs_gal_{lid}"].extend(new_files)
                st.info(f"{len(new_files)} imagen(es) seleccionada(s).")
        
        if st.session_state[f"temp_imgs_gal_{lid}"]:
            st.write(f"**En cola:** {len(st.session_state[f'temp_imgs_gal_{lid}'])} archivos")
            if st.button("📤 Confirmar Subida a Galería", type="primary", key=f"btn_confirm_gal_{lid}"):
                count = 0
                for img in st.session_state[f"temp_imgs_gal_{lid}"]:
                    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
                    nombre = f"gal_{lid}_{timestamp}_{img.name}"
                    ruta = guardar_archivo_seguro(img, IMAGES_FOLDER, nombre)
                    if ruta:
                        agregar_imagen_galeria(lid, ruta, "")
                        count += 1
                
                st.session_state[f"temp_imgs_gal_{lid}"] = []
                if count > 0:
                    st.success(f"✅ {count} imágenes agregadas correctamente")
                    st.balloons()
                    st.rerun()
            
            if st.button("❌ Cancelar", key=f"btn_cancel_gal_{lid}"):
                st.session_state[f"temp_imgs_gal_{lid}"] = []
                st.rerun()
            
    with tab4:
        st.markdown("<h2 class='section-title'>Frases Destacadas</h2>", unsafe_allow_html=True)
        frases = obtener_frases(lid)
        if frases:
            for fr in frases: render_item(fr, 'frase', lid, eliminar_frase, actualizar_frase)
        else: st.info("No hay frases.")
        st.markdown("---")
        with st.form("new_fr"):
            txt=st.text_area("Frase", height=60); pag=st.number_input("Página",0,9999,0)
            if st.form_submit_button("Guardar Frase"):
                if txt: agregar_frase(lid, txt, pag); st.success("✅"); st.rerun()
                
    with tab5:
        st.markdown("<h2 class='section-title'>Anotaciones</h2>", unsafe_allow_html=True)
        anots = obtener_anotaciones(lid)
        if anots:
            for a in anots: render_item(a, 'anotacion', lid, eliminar_anotacion, actualizar_anotacion)
        else: st.info("No hay anotaciones.")
        st.markdown("---")
        txt=st.text_area("Nueva anotación", height=120)
        if st.button("Guardar"):
            if txt: agregar_anotacion(lid, txt); st.success("✅"); st.rerun()
            
    with tab6:
        st.markdown("<h2 class='section-title'>Personalizar Vista</h2>", unsafe_allow_html=True)
        c1,c2=st.columns(2)
        with c1:
            st.markdown("### Fondo")
            fondo_sel = st.selectbox("Selecciona fondo", list(FONDOS_LIBRO.keys()), index=list(FONDOS_LIBRO.keys()).index(bg) if bg in FONDOS_LIBRO else 0, key=f"bg{lid}")
        with c2:
            st.markdown("### Tipografía")
            fonts=["Arial","Playfair Display","Georgia","Times New Roman","Courier New","Verdana","Roboto","Lato"]
            fsel=st.selectbox("Fuente", fonts, index=fonts.index(font) if font in fonts else 0, key=f"fn{lid}")
            fsz=st.slider("Texto",12,24,fs,key=f"fs{lid}")
            tsz=st.slider("Título",24,72,ts,key=f"ts{lid}")
            fcol=st.color_picker("Color",fc,key=f"fc{lid}")
            fl=st.checkbox("Decoración floral", value=floral, key=f"fl{lid}")
        if st.button("Aplicar", type="primary"):
            guardar_pers(lid, fondo_sel, fsel, fcol, fsz, tsz, fl)
            st.success("✅ Personalizado"); st.balloons(); st.rerun()
            
    if st.button("⬅️ Volver"):
        for k in ['sel','conf_del']+list(st.session_state.keys()): 
            if k.startswith('edit_'): del st.session_state[k]
            if k.startswith('temp_'): del st.session_state[k] # Limpiar temporales al salir
        st.rerun()

def vista_estadisticas():
    st.title("📊 Estadísticas de Lectura")
    st.markdown("---")
    
    conn = init_db()
    c = conn.cursor()
    
    c.execute("SELECT COUNT(*) FROM libros WHERE deleted=0")
    total = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM libros WHERE deleted=0 AND estado_lectura='Completado'")
    completados = c.fetchone()[0]
    c.execute("SELECT AVG(puntuacion) FROM libros WHERE deleted=0 AND puntuacion IS NOT NULL")
    avg_rat = c.fetchone()[0] or 0
    
    c1,c2,c3,c4 = st.columns(4)
    c1.metric("Total Libros", total)
    c2.metric("Completados", completados)
    c3.metric("Promedio Nota", f"{avg_rat:.1f}/10")
    c4.metric("Tasa Completado", f"{(completados/total*100 if total else 0):.0f}%")
    
    st.markdown("---")
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("Libros por Mes (Finalizados)")
        c.execute("SELECT strftime('%Y-%m', fecha_fin) as mes, COUNT(*) FROM libros WHERE deleted=0 AND fecha_fin IS NOT NULL GROUP BY mes ORDER BY mes")
        df_mes = pd.DataFrame(c.fetchall(), columns=['Mes', 'Cantidad'])
        if not df_mes.empty:
            df_mes.set_index('Mes', inplace=True)
            st.bar_chart(df_mes)
        else: st.info("Sin datos de fechas aún.")
        
    with col2:
        st.subheader("🏆 Top 5 Favoritos")
        c.execute("SELECT titulo, autor, puntuacion FROM libros WHERE deleted=0 AND puntuacion IS NOT NULL ORDER BY puntuacion DESC LIMIT 5")
        top = c.fetchall()
        if top:
            for i, (t, a, p) in enumerate(top, 1):
                st.markdown(f"**{i}. {t}** por {a or 'Desconocido'} — {'⭐'*p} ({p}/10)")
        else: st.info("Aún no hay libros puntuados.")
        
    st.markdown("---")
    st.subheader("Distribución por Tipo")
    c.execute("SELECT tipo, COUNT(*) FROM libros WHERE deleted=0 GROUP BY tipo")
    df_tipo = pd.DataFrame(c.fetchall(), columns=['Tipo', 'Cantidad'])
    if not df_tipo.empty:
        st.bar_chart(df_tipo.set_index('Tipo'))
    else: st.info("Sin datos.")
    
    conn.close()

# ================= SIDEBAR & MAIN =================
with st.sidebar:
    st.title("DOROTHY")
    st.markdown("---")
    if st.button("Inicio", use_container_width=True): st.session_state.lib=False; st.rerun()
    menu = st.radio("Menú", ["Biblioteca", "Agregar Libro", "Papelera", "Estadísticas", "Personalizar Inicio"], index=0)
    if menu=="Biblioteca":
        st.subheader("Filtros")
        conn=init_db(); c=conn.cursor()
        c.execute("SELECT DISTINCT categoria FROM libros WHERE deleted=0"); cats=["Todas"]+[r[0] for r in c.fetchall() if r[0]]
        c.execute("SELECT DISTINCT tipo FROM libros WHERE deleted=0"); tips=["Todos"]+[r[0] for r in c.fetchall() if r[0]]
        conn.close()
        st.session_state.fc = st.selectbox("Categoría", cats)
        st.session_state.ft = st.selectbox("Tipo", tips)
        st.session_state.bq = st.text_input("Buscar")

# Init session
for k in ['lib','sel','fc','ft','bq']:
    if k not in st.session_state: st.session_state[k] = (False if k=='lib' else None)
if st.session_state.fc is None: st.session_state.fc='Todas'
if st.session_state.ft is None: st.session_state.ft='Todos'
if st.session_state.bq is None: st.session_state.bq=''

if not st.session_state.lib: vista_inicio()
elif menu=="Biblioteca": biblioteca_grid()
elif menu=="Agregar Libro":
    st.title("Agregar Libro")
    st.markdown("---")
    with st.form("nlibro"):
        c1,c2=st.columns(2)
        with c1: tit=st.text_input("Título *"); aut=st.text_input("Autor"); tip=st.selectbox("Tipo",["Libro","Manhwa","Manga","Novela Ligera","Webtoon"]); cat=st.text_input("Categoría")
        with c2: punt=st.slider("Nota",1,10,5); est=st.selectbox("Estado",["Leyendo","Completado","Pendiente","Abandonado"]); fi=st.date_input("Inicio",datetime.now()); ff=st.date_input("Fin",datetime.now())
        port=st.file_uploader("Portada", type=['png','jpg','jpeg']); res=st.text_area("Review", height=150); trop=st.text_input("Tropes (coma)")
        if st.form_submit_button("Guardar", type="primary"):
            if tit:
                pp = guardar_archivo_seguro(port, UPLOAD_FOLDER, f"{tit}_{datetime.now().strftime('%Y%m%d%H%M%S')}.{port.name.split('.')[-1]}") if port else None
                agregar_libro(tit,aut,tip,cat,pp,punt,est,fi,ff,res,trop)
                st.success("✅ Libro agregado!"); st.balloons()
            else: st.error("❌ Título requerido")
elif menu=="Papelera": vista_papelera()
elif menu=="Estadísticas": vista_estadisticas()
elif menu=="Personalizar Inicio":
    st.title("Personalizar Inicio")
    st.markdown("---")
    p=obtener_pers_inicio(); ba=p[1] if p else "Gradiente Medianoche"; ca=p[2] if p else '#ffffff'; sa=p[3] if p else 72
    c1,c2=st.columns(2)
    with c1:
        st.markdown("### Fondo")
        bs=st.selectbox("Selecciona fondo", list(FONDOS_LIBRO.keys()), index=list(FONDOS_LIBRO.keys()).index(ba) if ba in FONDOS_LIBRO else 0)
    with c2:
        st.markdown("### Título")
        cs=st.color_picker("Color",ca); ss=st.slider("Tamaño",48,120,sa)
    if st.button("Guardar", type="primary"):
        guardar_pers_inicio(bs,cs,ss); st.success("✅"); st.balloons()
        st.markdown(f"""<div style="background:{FONDOS_LIBRO[bs]};padding:80px;text-align:center;border-radius:10px;margin-top:20px;min-height:200px;"><h1 style="font-size:{ss}px;color:{cs};">DOROTHY</h1></div>""", unsafe_allow_html=True)

if st.session_state.lib and 'sel' in st.session_state: vista_detalle(st.session_state.sel)
