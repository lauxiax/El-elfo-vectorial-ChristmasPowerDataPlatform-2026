# El elfo vectorial - chat web del taller.
# Recorrido RAG: SQL Server vectoriza y recupera (dbo.ElfoBuscar, con filtro opcional @maxPrecio)
# y la redaccion la hace el LLM llamado DESDE ESTE programa (streaming real).
# Conversacion: el backend recuerda los ultimos turnos; las continuaciones ("y por menos de 20 EUR")
# buscan con el texto acumulado de la carta y el LLM recibe el historial. "Carta nueva" reinicia.
# La condicion de precio se detecta aqui (texto) y se pasa a SQL como parametro tipado: el LLM no filtra.
# La clave de OpenAI va en la variable de entorno ELFO_OPENAI_KEY: nunca viaja al navegador
# ni aparece en la pagina. La credencial de SQL Server se sigue usando solo para los embeddings.
# Dependencias: Python 3.10 o superior, pyodbc y ODBC Driver 18 for SQL Server.
# No usa LangChain ni agentes: recorrido fijo, la busqueda SQL esta escrita en dbo.ElfoBuscar.
# Uso: lanzar_elfo.bat, o configurar ELFO_OPENAI_KEY y ejecutar python web\elfo_app.py.
import configparser, http.client, json, mimetypes, os, re
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

CONFIG_PATH = Path(__file__).parent / "config" / "app.ini"
CONFIG = configparser.ConfigParser(interpolation=None)
CONFIG.read_string(CONFIG_PATH.read_text(encoding="utf-8"), source=str(CONFIG_PATH))
CONN = os.environ.get("ELFO_CONN", CONFIG["database"]["connection_string"]).strip()
if not CONN:
    raise RuntimeError(f"La cadena de conexión está vacía: {CONFIG_PATH}")

MODELO = CONFIG["llm"]["modelo"].strip()
OPENAI_HOST = CONFIG["llm"]["host"].strip()
OPENAI_TIMEOUT = CONFIG.getint("llm", "timeout_segundos")
CONSULTA_BUSQUEDA = CONFIG["database"]["consulta_busqueda"].strip()
SISTEMA = CONFIG["llm"]["system_prompt"].strip()
if not (MODELO and CONSULTA_BUSQUEDA and SISTEMA):
    raise RuntimeError(f"Faltan valores en la configuración (modelo, consulta_busqueda o system_prompt): {CONFIG_PATH}")
MAX_TURNOS_MEMORIA = CONFIG.getint("conversacion", "max_turnos_memoria")   # turnos previos que se envian al LLM y se acumulan en la busqueda y al contexto previo
HISTORIAL = []           # en memoria: se pierde al reiniciar la app o con "Carta nueva"
PRESUPUESTO = [None]     # en memoria: presupuesto vigente de la conversacion: persiste hasta "Carta nueva"
IMAGENES = {f"/assets/{a}": (a, mimetypes.guess_type(a)[0] or "application/octet-stream")
            for a in CONFIG["imagenes"].values()}
RUTAS_IMAGEN = {k: f"/assets/{v}" for k, v in CONFIG["imagenes"].items()}

def precio_maximo(texto):
    # Condicion de precio en lenguaje natural; se aplica en SQL como parametro tipado (decimal), nunca interpolada.
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:€|eur(?:os)?)", texto, re.I) or \
        re.search(r"(?:menos de|hasta|máximo de|maximo de|presupuesto(?: de)?|por)\s*(\d+(?:[.,]\d+)?)", texto, re.I)
    return float(m.group(1).replace(",", ".")) if m else None


def texto_acumulado(deseo):
    # La carta crece con las continuaciones: el embedding representa todo lo pedido hasta ahora.
    partes = [t["deseo"] for t in HISTORIAL[-MAX_TURNOS_MEMORIA:]] + [deseo]
    return " . ".join(partes)[:500]


def mensajes_llm(deseo, contexto):
    msgs = [{"role": "system", "content": SISTEMA}]
    for t in HISTORIAL[-MAX_TURNOS_MEMORIA:]:
        msgs.append({"role": "user", "content": "Deseo: " + t["deseo"] + "\nRegalos disponibles:\n" + t["contexto"]})
        msgs.append({"role": "assistant", "content": t["respuesta"]})
    msgs.append({"role": "user", "content": "Deseo: " + deseo + "\nRegalos disponibles:\n" + contexto})
    return msgs

PAGE = r"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>El taller del elfo</title>
<link rel="stylesheet" href="/css/estilos.css"><link rel="stylesheet" href="/css/vista_v2.css"></head><body class="vista-v2">
<canvas id="nieve"></canvas><canvas id="confeti"></canvas>
<header>
<div class="cabecera">
<div class="personajes-col"><img class="personajes" src="@@personajes@@" alt="Papá Noel y su compañero">
<img class="logo" src="@@logo@@" alt="Cienciaterapia" onerror="this.style.display='none'"></div>
<div class="titulo"><h1>El taller del elfo vectorial</h1>
<div class="sub">Cómo pasar de buscar por palabras a buscar<br>por significado con SQL Server 2025 y OpenAI.</div>
<div class="sub"><i>Por Laura Varela Avellanal</i></div></div>
</div>
<div class="guirnalda" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div>
<div class="guirnalda guirnalda-superior" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div></header>
<main><div class="chat" id="chat">
<div class="msg elfo"><span class="quien">Elfo</span>¡Ho ho ho! Cuéntame un deseo o una carta a Papá Noel y buscaré el regalo por su significado.</div>
</div>
<div class="entrada">
<input id="deseo" type="text" value="mi abuela siempre tiene frío" autocomplete="off" placeholder="Escribe tu carta...">
<button id="boton" onclick="enviar()">Enviar</button></div>
<div>
<label class="op"><input id="efectos" type="checkbox" checked> Efectos</label>
<a class="op" id="nueva" href="#" onclick="cartaNueva();return false;">Carta nueva (el elfo olvida esta conversación)</a>
</div>
<details><summary><b>Entre bastidores</b>: el recorrido real de la última pregunta</summary>
<h3>1. Parámetros enviados a SQL</h3><pre id="parametros"></pre>
<h3>2. Consulta parametrizada ejecutada</h3><pre id="consulta"></pre>
<h3>Procedimiento almacenado en SQL Server</h3><pre id="sql"></pre>
<h3>3. Mensajes para el LLM (instrucciones, historial y regalos)</h3><pre id="mensajes"></pre>
<h3>4. Respuesta del LLM</h3><pre id="salida"></pre>
<p id="estado-llm" aria-live="polite"></p></details>
</main>
<script>
const $=id=>document.getElementById(id);
function efectosOn(){return $('efectos').checked&&!matchMedia('(prefers-reduced-motion: reduce)').matches;}
let copos=[];
function nieve(){
  const c=$('nieve'),x=c.getContext('2d');
  function medir(){c.width=innerWidth;c.height=innerHeight;}
  medir();addEventListener('resize',medir);
  for(let i=0;i<90;i++)copos.push({x:Math.random()*c.width,y:Math.random()*c.height,r:1+Math.random()*3,v:.4+Math.random()*1.2,o:Math.random()*6});
  (function paso(t){x.clearRect(0,0,c.width,c.height);
    if(efectosOn()){x.fillStyle='rgba(255,255,255,.85)';
      for(const f of copos){f.y+=f.v;f.x+=Math.sin(t/1200+f.o)*.4;if(f.y>c.height){f.y=-5;f.x=Math.random()*c.width;}
        x.beginPath();x.arc(f.x,f.y,f.r,0,6.3);x.fill();}}
    requestAnimationFrame(paso);})(0);
}
function confeti(){
  if(!efectosOn())return;
  const c=$('confeti'),x=c.getContext('2d');c.width=innerWidth;c.height=innerHeight;
  const col=['#b71c24','#14804a','#e8b83e','#ffffff','#2e9cca'];
  const ps=[];for(let i=0;i<140;i++)ps.push({x:innerWidth/2+(Math.random()-.5)*300,y:innerHeight*.35,
    vx:(Math.random()-.5)*14,vy:-4-Math.random()*10,w:6+Math.random()*7,h:4+Math.random()*6,a:Math.random()*6,va:(Math.random()-.5)*.4,c:col[i%5]});
  let n=0;(function paso(){x.clearRect(0,0,c.width,c.height);
    for(const p of ps){p.vy+=.35;p.x+=p.vx;p.y+=p.vy;p.a+=p.va;
      x.save();x.translate(p.x,p.y);x.rotate(p.a);x.fillStyle=p.c;x.fillRect(-p.w/2,-p.h/2,p.w,p.h);x.restore();}
    if(++n<130)requestAnimationFrame(paso);else x.clearRect(0,0,c.width,c.height);})();
}
function mostrarEnChat(elemento){
  const chat=$('chat');
  if(document.body.classList.contains('vista-v2')&&getComputedStyle(chat).overflowY==='auto')chat.scrollTop=chat.scrollHeight;
  else elemento.scrollIntoView({behavior:'smooth',block:'end'});
}
function burbuja(quien,texto){
  const d=document.createElement('div');d.className='msg '+(quien==='tu'?'tu':'elfo');
  if(quien!=='tu'){const q=document.createElement('span');q.className='quien';q.textContent='Elfo';d.appendChild(q);}
  const t=document.createElement('span');t.textContent=texto;d.appendChild(t);
  $('chat').appendChild(d);mostrarEnChat(d);return t;
}
function ponerEstado(texto){
  quitarEstado();
  const d=document.createElement('div');d.className='msg elfo estado';d.id='estado';
  d.innerHTML=texto+'<span>.</span><span>.</span><span>.</span>';
  $('chat').appendChild(d);mostrarEnChat(d);
}
function quitarEstado(){const e=$('estado');if(e)e.remove();}
function limpiarBastidores(){
  for(const id of ['parametros','consulta','sql','mensajes','salida','estado-llm'])$(id).textContent='';
}
function pintarRegalos(regalos){
  const g=document.createElement('div');g.id='regalos';
  regalos.forEach((r,i)=>{
    const e=document.createElement('div');e.className='gift oculta';
    setTimeout(()=>e.classList.remove('oculta'),150+i*160);
    setTimeout(()=>{e.style.transition='none';e.classList.remove('oculta');e.style.opacity='1';e.style.transform='none';},900+i*160);
    const n=document.createElement('div');n.className='n';n.textContent=i+1;e.appendChild(n);
    const b=document.createElement('b');b.textContent=r.nombre;e.appendChild(b);
    const p=document.createElement('div');p.className='p';p.textContent=r.precio+' EUR';e.appendChild(p);
    const s=document.createElement('div');s.className='d';s.textContent='distancia '+r.distancia.toFixed(3);e.appendChild(s);
    g.appendChild(e);});
  $('chat').appendChild(g);mostrarEnChat(g);
}
/* Escritura: el texto llega por streaming y se va revelando con efecto de escritura.
   Llega a medida que el modelo lo genera. */
async function escribir(destino,resp){
  const lector=resp.body.getReader(),dec=new TextDecoder();
  let objetivo='',mostrado=0,fin=false;
  const reloj=setInterval(()=>{
    if(mostrado<objetivo.length){
      const chat=$('chat'),seguir=document.body.classList.contains('vista-v2')&&chat.scrollHeight-chat.scrollTop-chat.clientHeight<40;
      mostrado=Math.min(objetivo.length,mostrado+2);destino.textContent=objetivo.slice(0,mostrado);
      if(seguir)chat.scrollTop=chat.scrollHeight;
    }
    else if(fin){clearInterval(reloj);}
  },25);
  let buf='';
  for(;;){
    const {done,value}=await lector.read();
    if(done)break;
    buf+=dec.decode(value,{stream:true});
    let i;
    while((i=buf.indexOf('\n'))>=0){
      const linea=buf.slice(0,i).trim();buf=buf.slice(i+1);
      if(!linea)continue;
      const d=JSON.parse(linea);
      if(d.mensajes)$('mensajes').textContent=JSON.stringify(d.mensajes,null,2);
      if(d.t){objetivo+=d.t;$('salida').textContent=objetivo;}
      if(d.error){
        $('estado-llm').textContent='Error: '+d.error;
        objetivo='No se pudo completar: '+d.error;mostrado=0;destino.textContent='';
      }
      if(d.done)fin=true;
    }
  }
  fin=true;
}
async function enviar(){
  const deseo=$('deseo').value.trim();if(!deseo)return;
  const boton=$('boton');if(boton.disabled)return;
  boton.disabled=true;$('nueva').setAttribute('aria-disabled','true');limpiarBastidores();
  burbuja('tu',deseo);$('deseo').value='';
  try{
    ponerEstado('El elfo está buscando en el catálogo');
    const r1=await fetch('/buscar',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({deseo})});
    const d1=await r1.json();quitarEstado();
    if(d1.error){burbuja('elfo','No se pudo buscar: '+d1.error);return;}
    pintarRegalos(d1.regalos||[]);
    $('parametros').textContent=JSON.stringify(d1.parametros,null,2);
    $('consulta').textContent=d1.consulta;$('sql').textContent=d1.sql||'';
    ponerEstado('El elfo está escribiendo su recomendación');
    const r2=await fetch('/contar',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({deseo,contexto:d1.contexto||''})});
    quitarEstado();
    const destino=burbuja('elfo','');
    await escribir(destino,r2);
    try{confeti();}catch(e){}
  }catch(e){quitarEstado();burbuja('elfo','No se pudo contactar con la pantalla local: '+e);}
  finally{boton.disabled=false;$('nueva').removeAttribute('aria-disabled');}
}
async function cartaNueva(){
  if($('boton').disabled)return;
  try{
    const r=await fetch('/nueva',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
    const d=await r.json();if(!r.ok||d.error)throw new Error(d.error||'No se pudo reiniciar');
  }catch(e){burbuja('elfo','No se pudo iniciar una carta nueva: '+e);return;}
  limpiarBastidores();
  $('chat').innerHTML='';burbuja('elfo','¡Ho ho ho! Carta nueva: cuéntame un deseo y buscaré el regalo por su significado.');
}
$('deseo').addEventListener('keydown',e=>{if(e.key==='Enter')enviar();});
try{nieve();}catch(e){}
</script></body></html>"""


def conectar():
    import pyodbc as connect_module # se importa aqui para poder ver la pagina aunque falte el paquete
    return connect_module.connect(CONN)


def buscar(texto, max_precio):
    conn = conectar()
    try:
        cur = conn.cursor()
        cur.execute(CONSULTA_BUSQUEDA, (texto, max_precio))
        regalos = [
            {"nombre": r[0], "precio": float(r[1]), "descripcion": r[2], "distancia": float(r[3])}
            for r in cur.fetchall()
        ]
        cur.nextset()
        contexto = cur.fetchone()[0]
        cur.close()
        cur2 = conn.cursor()
        cur2.execute("SELECT OBJECT_DEFINITION(OBJECT_ID('dbo.ElfoBuscar'))")
        sql = cur2.fetchone()[0]
        return {
            "regalos": regalos, "contexto": contexto, "sql": sql,
            "consulta": CONSULTA_BUSQUEDA, "parametros": {"deseo": texto, "maxPrecio": max_precio},
        }
    finally:
        conn.close()


def contar_en_directo(messages):
    # Devuelve trozos de texto a medida que el modelo los genera (stream: true, server-sent events).
    clave = os.environ.get("ELFO_OPENAI_KEY", "")
    if not clave:
        raise RuntimeError("falta la variable de entorno ELFO_OPENAI_KEY en este equipo")
    cuerpo = json.dumps({
        "model": MODELO, "stream": True, "reasoning_effort": "none", "max_completion_tokens": 300,
        "messages": messages,
    })
    con = http.client.HTTPSConnection(OPENAI_HOST, timeout=OPENAI_TIMEOUT)
    con.request("POST", "/v1/chat/completions", cuerpo,
                {"Authorization": "Bearer " + clave, "Content-Type": "application/json"})
    r = con.getresponse()
    if r.status != 200:
        if r.status == 401:
            raise RuntimeError("OpenAI http 401: clave no válida o revocada; revisa ELFO_OPENAI_KEY")
        detalle = r.read(300).decode("utf-8", "replace")
        raise RuntimeError(f"OpenAI http {r.status}: {detalle}")
    while True:
        linea = r.readline()
        if not linea:
            break
        linea = linea.decode("utf-8", "replace").strip()
        if not linea.startswith("data:"):
            continue
        datos = linea[5:].strip()
        if datos == "[DONE]":
            break
        try:
            trozo = json.loads(datos)["choices"][0].get("delta", {}).get("content")
        except Exception:
            trozo = None
        if trozo:
            yield trozo


class Manejador(BaseHTTPRequestHandler):
    def _enviar(self, codigo, tipo, cuerpo):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def _json(self, datos):
        self._enviar(200, "application/json; charset=utf-8", json.dumps(datos, ensure_ascii=False).encode("utf-8"))

    def _leer(self):
        n = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(n))

    def do_GET(self):
        if self.path in ("/", "/v2"):
            self._enviar(200, "text/html; charset=utf-8",
                         re.sub(r"@@(\w+)@@", lambda m: RUTAS_IMAGEN[m.group(1)], PAGE).encode("utf-8"))
        elif self.path == "/css/estilos.css":
            css = (Path(__file__).parent / "css" / "estilos.css").read_text(encoding="utf-8")
            self._enviar(200, "text/css; charset=utf-8",
                         re.sub(r"@@(\w+)@@", lambda m: RUTAS_IMAGEN[m.group(1)], css).encode("utf-8"))
        elif self.path == "/css/vista_v2.css":
            self._enviar(200, "text/css; charset=utf-8",
                         (Path(__file__).parent / "css" / "vista_v2.css").read_bytes())
        elif self.path in IMAGENES:
            try:
                archivo, tipo = IMAGENES[self.path]
                imagen = (Path(__file__).parent / "assets" / archivo).read_bytes()
            except OSError:
                self.send_error(404, "Imagen no encontrada")
                return
            self._enviar(200, tipo, imagen)
        else:
            self._enviar(404, "text/plain", b"no encontrado")

    def do_POST(self):
        try:
            datos = self._leer()
        except Exception:
            return self._json({"error": "peticion no valida"})
        deseo = str(datos.get("deseo", ""))[:200]
        if self.path == "/buscar":
            try:
                p = precio_maximo(deseo)
                if p is not None:
                    PRESUPUESTO[0] = p   # un presupuesto nuevo sustituye al anterior
                self._json(buscar(texto_acumulado(deseo), PRESUPUESTO[0]))
            except Exception as e:  # el mensaje no contiene claves: la app no las maneja en SQL
                self._json({"error": f"{type(e).__name__}: {str(e)[:300]}"})
        elif self.path == "/nueva":
            HISTORIAL.clear()
            PRESUPUESTO[0] = None
            self._json({"ok": True})
        elif self.path == "/contar":
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
            self.end_headers()
            completa = ""
            contexto = str(datos.get("contexto", ""))[:4000]
            try:
                mensajes = mensajes_llm(deseo, contexto)
                self.wfile.write((json.dumps({"mensajes": mensajes}, ensure_ascii=False) + "\n").encode("utf-8"))
                self.wfile.flush()
                for trozo in contar_en_directo(mensajes):
                    completa += trozo
                    self.wfile.write((json.dumps({"t": trozo}, ensure_ascii=False) + "\n").encode("utf-8"))
                    self.wfile.flush()
                self.wfile.write(b'{"done":true}\n')
                if completa.strip():
                    HISTORIAL.append({"deseo": deseo, "contexto": contexto, "respuesta": completa})
            except (BrokenPipeError, ConnectionResetError):
                pass  # el navegador se cerro a mitad: no hay a quien escribir, no es un fallo
            except Exception as e:
                try:
                    self.wfile.write((json.dumps({"error": f"{type(e).__name__}: {str(e)[:300]}", "done": True},
                                                 ensure_ascii=False) + "\n").encode("utf-8"))
                except (BrokenPipeError, ConnectionResetError):
                    pass
        else:
            self._enviar(404, "text/plain", b"no encontrado")

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print("El taller del elfo en http://127.0.0.1:8000  (Ctrl+C para parar)")
    print("La clave se lee de la variable de entorno ELFO_OPENAI_KEY (nunca se muestra).")
    HTTPServer(("127.0.0.1", 8000), Manejador).serve_forever()
