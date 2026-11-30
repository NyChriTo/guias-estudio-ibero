"""Prueba integral de la aplicación (roles, guías, mensajes, foro, estadísticas,
apariencia y recuperación de contraseña).

Requiere la base de DEMOSTRACIÓN recién cargada:
  mysql -u root -p < sql/00_reiniciar_desarrollo.sql
  mysql -u root -p < sql/01_esquema.sql
  mysql -u root -p < sql/02_datos_prueba.sql
  python scripts/cargar_demo.py
  python tests/prueba_integral.py
NO ejecutar contra la base del servidor real: modifica datos.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import create_app
from app.db import uno
app = create_app(); app.testing = True
fallas = 0
def ok(desc, cond):
    global fallas
    if not cond: fallas += 1
    print(("OK  " if cond else "FALLA ") + desc)

def cliente(email):
    c = app.test_client()
    t = re.search(r'name="csrf_token" value="([^"]+)', c.get("/login").text).group(1)
    r = c.post("/login", data={"email": email, "password": "Prueba123", "csrf_token": t})
    assert r.status_code == 302, email
    c.tok = re.search(r'name="csrf-token" content="([^"]+)', c.get("/").text).group(1)
    c.H = {"X-CSRF-Token": c.tok}
    return c

with app.app_context():
    def plan(email, materia, periodo="Otoño 2026"):
        return uno("SELECT plan_id FROM v_planes_detalle WHERE maestro_email=%s AND materia_clave=%s AND periodo=%s", (email, materia, periodo))["plan_id"]
    def uid(email): return uno("SELECT id FROM usuarios WHERE email=%s", (email,))["id"]
    P_JUAN, P_LAURA, P_LAURA_ANT, P_CARLOS = plan("juan@universidad.edu","PA201"), plan("laura@universidad.edu","FP101"), plan("laura@universidad.edu","FP101","Primavera 2026"), plan("carlos@universidad.edu","POO301")
    P_WEB = plan("coordinador@universidad.edu","4788928")
    P_CAL, P_FIS, P_ETI = plan("maria@universidad.edu","CAL101"), plan("maria@universidad.edu","FIS101"), plan("sofia@universidad.edu","ETI101")
    U = {e: uid(e) for e in ["juan@universidad.edu","maria@universidad.edu","coordinador@universidad.edu","jefe.cb@universidad.edu","laura@universidad.edu"]}
    PER_INACTIVO = uno("SELECT id FROM periodos WHERE nombre='Primavera 2026'")["id"]
    PER_O27 = uno("SELECT id FROM periodos WHERE nombre='Otoño 2027'")["id"]

usuarios = {k: cliente(f"{k}@universidad.edu") for k in ["juan","laura","carlos","maria","sofia","coordinador","coordinador.ele","jefe.cb","jefe.pro","admin","superadmin"]}
juan, sis, ele, jcb, jpro, adm, su = (usuarios[k] for k in ["juan","coordinador","coordinador.ele","jefe.cb","jefe.pro","admin","superadmin"])

# login y rol
c = app.test_client(); t = re.search(r'name="csrf_token" value="([^"]+)', c.get("/login").text).group(1)
r = c.post("/login", data={"email":"jefe.cb@universidad.edu","password":"Prueba123","csrf_token":t}, follow_redirects=True)
ok("login muestra rol 'Jefe de academia'", "Entraste como Jefe de academia" in r.text)
ok("login malo 401", app.test_client().post("/login", data={"email":"x@y.z","password":"x","csrf_token":t}).status_code in (400,401))

# páginas por rol
for n, cl in usuarios.items():
    urls = ["/", "/guias", "/mensajes", "/foro", "/foro/nuevo", "/perfil/password"]
    for u in urls:
        r = cl.get(u); ok(f"{n} GET {u} -> {r.status_code}", r.status_code == 200)
for u in ["/estadisticas", "/estadisticas?periodo_id=2", "/admin/asignaciones", "/admin/auditoria"]:
    ok(f"admin {u}", adm.get(u).status_code == 200)
for e in ["usuarios","academias","jefes-academia","coordinadores","materias","seriacion","asignaciones"]:
    ok(f"superadmin /admin/{e}", su.get(f"/admin/{e}").status_code == 200 and su.get(f"/admin/{e}/nuevo").status_code == 200)
ok("jefe sin estadísticas 403", jcb.get("/estadisticas").status_code == 403)
ok("maestro sin admin 403", juan.get("/admin/materias").status_code == 403)

# visibilidad
vis = lambda cl: {p["plan_id"] for p in cl.get("/api/planes").json}
ok("juan ve propio + toda la cadena (FP x2, POO, Web)", vis(juan) == {P_JUAN, P_LAURA, P_LAURA_ANT, P_CARLOS, P_WEB})
ok("laura ve propias + cadena completa (PA, POO, Web)", vis(usuarios["laura"]) == {P_LAURA, P_LAURA_ANT, P_JUAN, P_CARLOS, P_WEB})
r = usuarios["laura"].get(f"/guias/{P_WEB}"); ok("laura ve Web como 3 materias después", r.status_code == 200 and "3 materias después" in r.text)
cad = juan.get(f"/api/planes/{P_JUAN}/seriadas").json
ok("cadena de juan ordenada FP(-1) PA(0) POO(1) Web(2)", [(e["clave"], e["pos"]) for e in cad] == [("FP101",-1),("PA201",0),("POO301",1),("4788928",2)])
ok("maria cadena CAL->FIS", [e["clave"] for e in usuarios["maria"].get(f"/api/planes/{P_CAL}/seriadas").json] == ["CAL101","FIS101"])
ok("maria solo propias", vis(usuarios["maria"]) == {P_CAL, P_FIS})
ok("jefe.cb ve CAL y FIS", vis(jcb) == {P_CAL, P_FIS})
ok("coord ELE no ve juan, ve CAL", P_JUAN not in vis(ele) and P_CAL in vis(ele) and P_ETI in vis(ele))
ok("admin ve 9", len(vis(adm)) == 9)
ok("maria GET guía juan 403", usuarios["maria"].get(f"/guias/{P_JUAN}").status_code == 403)
r = juan.get(f"/guias/{P_LAURA}"); ok("juan ve guía de laura con cinta seriada y sin editar", r.status_code == 200 and "1 materia antes" in r.text and "Editar guía" not in r.text)
r = usuarios["carlos"].get(f"/guias/{P_JUAN}"); ok("carlos ve juan como 1 antes", "1 materia antes" in r.text)
ok("inicio de juan muestra cadena", "Cadena de seriación · Programación Aplicada" in juan.get("/").text)
ok("juan GET editar laura -> redirect", juan.get(f"/guias/{P_LAURA}/editar").status_code == 302)
ok("juan PUT laura -> 400", juan.put(f"/api/planes/{P_LAURA}", json={"contenido":{"objetivo_general":"x"}}, headers=juan.H).status_code == 400)
r = sis.get(f"/guias/{P_JUAN}"); ok("coord ve juan, sin editar, con mensaje", r.status_code == 200 and "Editar guía" not in r.text and "Mensaje a Juan" in r.text)
ok("coord PUT -> 400", sis.put(f"/api/planes/{P_JUAN}", json={"contenido":{"objetivo_general":"x"}}, headers=sis.H).status_code == 400)
ok("admin PUT -> 400", adm.put(f"/api/planes/{P_JUAN}", json={"contenido":{"objetivo_general":"x"}}, headers=adm.H).status_code == 400)

# edición del maestro
r = juan.get(f"/guias/{P_JUAN}/editar"); ok("editor: datos fijos y select periodo", r.status_code == 200 and "P-1001" in r.text and 'name="periodo_id"' in r.text and "Primavera 2027" in r.text and "Primavera 2026 (" not in r.text)
form = {"csrf_token": juan.tok, "periodo_id": str(PER_O27), "objetivo_general": "Nuevo objetivo",
        "competencias": ["C1",""], "unidades__nombre": ["U1"], "unidades__horas": ["8"], "unidades__temas": ["t"],
        "actividades__descripcion": ["Act", ""], "actividades__fecha": ["2027-09-01", ""], "actividades__unidad": ["1", ""],
        "examenes__nombre": ["Parcial"], "examenes__fecha": ["2026-01-01"], "examenes__temas": [""],
        "proyectos__nombre": [], "proyectos__fecha_entrega": [], "proyectos__descripcion": [],
        "evaluacion__criterio": ["Exámenes","Proyecto"], "evaluacion__porcentaje": ["60","40"],
        "bibliografia": ["Libro"], "observaciones": "", "comentario": "prueba"}
r = juan.post(f"/guias/{P_JUAN}/editar", data=form, follow_redirects=True)
d = juan.get(f"/api/planes/{P_JUAN}").json
ok("guardado con periodo Otoño 2027", d["periodo"] == "Otoño 2027" and d["contenido"]["objetivo_general"] == "Nuevo objetivo")
ok("aviso fecha fuera de periodo", "fuera del periodo" in r.text)
ok("actividades normalizadas", len(d["contenido"]["actividades"]) == 1 and d["contenido"]["unidades"][0]["horas"] == 8)
r = juan.put(f"/api/planes/{P_JUAN}", json={"periodo_id": PER_INACTIVO, "contenido": d["contenido"]}, headers=juan.H)
ok(f"periodo inactivo rechazado: {r.json}", r.status_code == 400)
c2 = dict(d["contenido"]); c2["evaluacion"] = [{"criterio":"a","porcentaje":80},{"criterio":"b","porcentaje":30}]
ok("evaluación >100 rechazada", juan.put(f"/api/planes/{P_JUAN}", json={"contenido": c2}, headers=juan.H).status_code == 400)
c2["evaluacion"] = [{"criterio":"","porcentaje":10}]
ok("criterio sin nombre rechazado", juan.put(f"/api/planes/{P_JUAN}", json={"contenido": c2}, headers=juan.H).status_code == 400)
ok("version history includes periodo", "Otoño 2027" in juan.get(f"/guias/{P_JUAN}/historial").text)

# cerrar / reabrir
ok("coord MEC? no (usamos ELE) no cierra juan", ele.post(f"/api/planes/{P_JUAN}/cerrar", json={}, headers=ele.H).status_code in (400,403))
ok("jefe no cierra", jpro.post(f"/api/planes/{P_JUAN}/cerrar", json={}, headers=jpro.H).status_code == 400)
ok("coord SIS cierra", sis.post(f"/api/planes/{P_JUAN}/cerrar", json={}, headers=sis.H).status_code == 200)
ok("juan ya no edita cerrado", juan.get(f"/guias/{P_JUAN}/editar").status_code == 302)
ok("admin reabre", adm.post(f"/api/planes/{P_JUAN}/reabrir", json={"motivo":"ajuste"}, headers=adm.H).status_code == 200)

# retro
ok("laura (seriada) no retroalimenta", usuarios["laura"].post(f"/api/planes/{P_JUAN}/retroalimentaciones", json={"comentario":"x"}, headers=usuarios["laura"].H).status_code == 400)
ok("jefe.pro retroalimenta", jpro.post(f"/api/planes/{P_JUAN}/retroalimentaciones", json={"comentario":"ok"}, headers=jpro.H).status_code == 201)

# mensajes
cont = lambda cl: {c["id"] for c in cl.get("/api/mensajes/contactos").json}
cj = cont(juan)
ok("juan puede escribir a coord SIS", U["coordinador@universidad.edu"] in cj)
ok("contactos juan sin maria", U["maria@universidad.edu"] not in cj and U["laura@universidad.edu"] not in cj)
ok("contactos coord incluyen juan", U["juan@universidad.edu"] in cont(sis))
ok("juan -> maria rechazado", juan.post(f"/api/mensajes/{U['maria@universidad.edu']}", json={"texto":"hola"}, headers=juan.H).status_code == 400)
ok("coord -> juan ok", sis.post(f"/api/mensajes/{U['juan@universidad.edu']}", json={"texto":"¿Avance?"}, headers=sis.H).status_code == 201)
n = juan.get("/api/mensajes/no-leidos").json["total"]; ok(f"juan tiene no leídos ({n})", n >= 1)
msgs = juan.get(f"/api/mensajes/{U['coordinador@universidad.edu']}").json
ok("juan lee conversación", msgs[-1]["texto"] == "¿Avance?" and not msgs[-1]["mio"])
ok("leídos marcados", juan.get("/api/mensajes/no-leidos").json["total"] == 0)
ok("juan responde", juan.post(f"/api/mensajes/{U['coordinador@universidad.edu']}", json={"texto":"Listo"}, headers=juan.H).status_code == 201)
ok("despues= filtra", len(sis.get(f"/api/mensajes/{U['juan@universidad.edu']}?despues={msgs[-1]['id']}").json) == 1)
ok("mensaje vacío 400", juan.post(f"/api/mensajes/{U['coordinador@universidad.edu']}", json={"texto":"  "}, headers=juan.H).status_code == 400)
ok("maria -> jefe.cb ok", usuarios["maria"].post(f"/api/mensajes/{U['jefe.cb@universidad.edu']}", json={"texto":"Listo"}, headers=usuarios["maria"].H).status_code == 201)
ok("chat página", juan.get(f"/mensajes/{U['coordinador@universidad.edu']}").status_code == 200)
ok("chat ajeno 403", juan.get(f"/mensajes/{U['maria@universidad.edu']}").status_code == 403)

# foro
r = juan.post("/foro/nuevo", data={"csrf_token": juan.tok, "categoria":"tips", "titulo":"Mi tip de prueba", "cuerpo":"Contenido"})
tid = int(r.headers["Location"].rstrip("/").split("/")[-1]); ok("crear tema", r.status_code == 302)
ok("tema corto rechazado", "al menos 5" in juan.post("/foro/nuevo", data={"csrf_token": juan.tok, "categoria":"tips", "titulo":"ab", "cuerpo":"x"}).text)
r = usuarios["laura"].post(f"/foro/{tid}/responder", data={"csrf_token": usuarios["laura"].tok, "cuerpo":"Buen tip"}); ok("responder", r.status_code == 302)
rid = int(r.headers["Location"].split("#r")[1])
v = juan.post(f"/api/foro/respuestas/{rid}/voto", headers=juan.H).json; ok("votar", v["votado"] and v["votos"] == 1)
v = juan.post(f"/api/foro/respuestas/{rid}/voto", headers=juan.H).json; ok("quitar voto", not v["votado"] and v["votos"] == 0)
ok("otro no borra tema ajeno", usuarios["maria"].delete(f"/api/foro/temas/{tid}", headers=usuarios["maria"].H).status_code == 403)
ok("otro no borra respuesta ajena", usuarios["maria"].delete(f"/api/foro/respuestas/{rid}", headers=usuarios["maria"].H).status_code == 403)
ok("admin modera (cerrar)", adm.post(f"/foro/{tid}/moderar", data={"csrf_token": adm.tok, "campo":"cerrado"}).status_code == 302)
ok("tema cerrado no admite respuestas", "cerrado" in usuarios["laura"].post(f"/foro/{tid}/responder", data={"csrf_token": usuarios["laura"].tok, "cuerpo":"x"}, follow_redirects=True).text)
ok("maestro no modera", juan.post(f"/foro/{tid}/moderar", data={"csrf_token": juan.tok, "campo":"fijado"}).status_code == 403)
ok("editar respuesta propia", usuarios["laura"].post(f"/foro/respuestas/{rid}/editar", data={"csrf_token": usuarios["laura"].tok, "cuerpo":"Editada"}).status_code == 302)
ok("autor borra tema", juan.delete(f"/api/foro/temas/{tid}", headers=juan.H).status_code == 200)
ok("foro filtro categoría", adm.get("/foro?categoria=inquietudes").status_code == 200 and "Choque de parciales" in adm.get("/foro?categoria=inquietudes").text)

# estadísticas / exportación
r = adm.get("/estadisticas?periodo_id=2"); ok("tablero con datos", "Exámenes por semana" in r.text and "Días con varios exámenes" in r.text)
for t in ["guias.csv","actividades.csv","examenes.csv","evaluacion.csv","competencias.csv","completo.json"]:
    r = adm.get(f"/estadisticas/exportar/{t}?academia_id=2"); ok(f"export {t} ({len(r.data)} bytes)", r.status_code == 200 and len(r.data) > 50)
ok("export inválido 404", adm.get("/estadisticas/exportar/objetivo_general.csv").status_code == 404)
csvtxt = adm.get("/estadisticas/exportar/examenes.csv").data.decode("utf-8-sig")
ok("csv exámenes tiene Primer parcial", "Primer parcial" in csvtxt and "Clave profesor" in csvtxt)

# catálogos nuevos
ok("alta academia", su.post("/api/academias", json={"clave":"MAT","nombre":"Matemáticas Aplicadas"}, headers=su.H).status_code == 201)
r = su.post("/api/asignaciones", json={"usuario_id": U["maria@universidad.edu"], "grupo_id": 3}, headers=su.H)
ok(f"asignación crea guía con periodo", r.status_code == 201)
ok("logout", juan.post("/logout", data={"csrf_token": juan.tok}).status_code == 302 and juan.get("/api/planes").status_code == 401)
# apariencia
ok("login institucional rojo", 'data-tema="ibero"' in app.test_client().get("/login").text and "Universidad Iberoamericana" in app.test_client().get("/login").text)
ok("página apariencia", usuarios["maria"].get("/perfil/apariencia").status_code == 200)
r = usuarios["maria"].post("/perfil/apariencia", data={"csrf_token": usuarios["maria"].tok, "tema":"azul", "modo":"oscuro"}, follow_redirects=True)
ok("guardar azul/oscuro", 'data-tema="azul" data-modo="oscuro"' in r.text)
r = usuarios["maria"].post("/perfil/apariencia", data={"csrf_token": usuarios["maria"].tok, "tema":"personalizado", "modo":"claro", "color_personal":"rojo"}, follow_redirects=True)
ok("color inválido rechazado", "color válido" in r.text and 'data-tema="azul"' in r.text)
r = usuarios["maria"].post("/perfil/apariencia", data={"csrf_token": usuarios["maria"].tok, "tema":"personalizado", "modo":"sistema", "color_personal":"#FFCC00"}, follow_redirects=True)
ok("color claro usa texto oscuro", "--primario: #ffcc00; --sobre-primario: #1a1d23;" in r.text and 'data-modo="sistema"' in r.text)
ok("tema no afecta a otros", 'data-tema="ibero"' in usuarios["sofia"].get("/").text)
ok("tema inválido", "no válida" in usuarios["maria"].post("/perfil/apariencia", data={"csrf_token": usuarios["maria"].tok, "tema":"x", "modo":"claro"}).text)
# ayuda / guía de llenado
juan = cliente("juan@universidad.edu")  # se cerró su sesión en la prueba de logout
for n, cl in [("juan", juan), ("coordinador", sis), ("admin", adm)]:
    ok(f"ayuda para {n}", cl.get("/ayuda").status_code == 200)
ok("editor con «¿Cómo llenarla?»", juan.get(f"/guias/{P_JUAN}/editar").text.count('<summary>¿Cómo llenarla?</summary>') == 9)
ok("api esquema con instrucciones", all(x["instrucciones"] for x in juan.get("/api/esquema").json))

# recuperación de contraseña
correos = app.extensions.setdefault("correos_enviados", [])
def enlaces(email):
    return [re.search(r"/recuperar/([\w-]+)", c["texto"]).group(1) for c in correos if c["para"] == email and "/recuperar/" in c["texto"]]
anon = app.test_client()
t = re.search(r'name="csrf_token" value="([^"]+)', anon.get("/login").text).group(1)
ok("login con enlace «¿Olvidaste tu contraseña?»", "/recuperar" in anon.get("/login").text)
r1 = anon.post("/recuperar", data={"csrf_token": t, "email": "nadie@universidad.edu"})
r2 = anon.post("/recuperar", data={"csrf_token": t, "email": "sofia@universidad.edu"})
ok("misma respuesta exista o no el correo", r1.status_code == r2.status_code == 200 and "Si <strong>" in r1.text and "Si <strong>" in r2.text)
ok("no se envía correo a cuentas inexistentes", not enlaces("nadie@universidad.edu"))
ok("se envía enlace a sofia", len(enlaces("sofia@universidad.edu")) == 1)
tok = enlaces("sofia@universidad.edu")[-1]
ok("token no aparece en la página", tok not in r2.text)
sofia = usuarios["sofia"]
r = anon.get(f"/recuperar/{tok}")
ok("formulario de nueva contraseña (página pública, sin menú)", r.status_code == 200 and 'name="nueva"' in r.text and 'class="lateral"' not in r.text and "sofia@universidad.edu" in r.text)
ok("rechaza contraseña sin números", "letras y números" in anon.post(f"/recuperar/{tok}", data={"csrf_token": t, "nueva": "soloLetras", "confirmar": "soloLetras"}).text)
ok("rechaza confirmación distinta", "no coinciden" in anon.post(f"/recuperar/{tok}", data={"csrf_token": t, "nueva": "Nueva2027x", "confirmar": "Nueva2027y"}).text)
ok("rechaza el correo como contraseña", "no puede ser tu correo" in anon.post(f"/recuperar/{tok}", data={"csrf_token": t, "nueva": "sofia@universidad.edu", "confirmar": "sofia@universidad.edu"}).text or "letras y números" in anon.post(f"/recuperar/{tok}", data={"csrf_token": t, "nueva": "sofia@universidad.edu", "confirmar": "sofia@universidad.edu"}).text)
r = anon.post(f"/recuperar/{tok}", data={"csrf_token": t, "nueva": "Nueva2027x", "confirmar": "Nueva2027x"})
ok("cambia la contraseña", r.status_code == 302 and "/login" in r.headers["Location"])
ok("enlace usado ya no sirve", anon.get(f"/recuperar/{tok}").status_code == 410)
ok("sesiones de sofia cerradas", sofia.get("/api/planes").status_code == 401)
ok("aviso de cambio enviado", any(c["para"] == "sofia@universidad.edu" and "cambió" in c["asunto"] for c in correos))
c3 = app.test_client(); t3 = re.search(r'name="csrf_token" value="([^"]+)', c3.get("/login").text).group(1)
ok("contraseña anterior ya no entra", c3.post("/login", data={"email": "sofia@universidad.edu", "password": "Prueba123", "csrf_token": t3}).status_code == 401)
ok("contraseña nueva entra", c3.post("/login", data={"email": "sofia@universidad.edu", "password": "Nueva2027x", "csrf_token": t3}).status_code == 302)
# un enlace nuevo anula el anterior
anon.post("/recuperar", data={"csrf_token": t, "email": "maria@universidad.edu"})
anon.post("/recuperar", data={"csrf_token": t, "email": "maria@universidad.edu"})
m1, m2 = enlaces("maria@universidad.edu")[-2:]
ok("enlace anterior anulado", anon.get(f"/recuperar/{m1}").status_code == 410 and anon.get(f"/recuperar/{m2}").status_code == 200)
# enlace caducado
with app.app_context():
    from app.db import ejecutar
    ejecutar("UPDATE recuperaciones_password SET expira_en = NOW() - INTERVAL 1 MINUTE WHERE usado_en IS NULL")
ok("enlace caducado", anon.get(f"/recuperar/{m2}").status_code == 410)
ok("token inventado", anon.get("/recuperar/token-falso").status_code == 410)
# límite por cuenta: 3 por hora (maria ya lleva 2)
antes = len(enlaces("maria@universidad.edu"))
for _ in range(3):
    anon.post("/recuperar", data={"csrf_token": t, "email": "maria@universidad.edu"})
ok("máximo 3 enlaces por hora por cuenta", len(enlaces("maria@universidad.edu")) - antes == 1)
# envío desde administración
ok("maestro no puede enviar enlaces", juan.post(f"/api/usuarios/{U['maria@universidad.edu']}/enviar-recuperacion", headers=juan.H).status_code == 403)
r = su.post(f"/api/usuarios/{U['laura@universidad.edu']}/enviar-recuperacion", headers=su.H)
ok("superadmin envía enlace", r.status_code == 200 and any("administrador" in c["texto"] for c in correos if c["para"] == "laura@universidad.edu"))
ok("botón en ficha de usuario", "Enviar enlace de recuperación" in su.get(f"/admin/usuarios/{U['laura@universidad.edu']}").text)
# límite por IP: 10 por hora
codigos = [anon.post("/recuperar", data={"csrf_token": t, "email": f"x{i}@y.mx"}).status_code for i in range(10)]
ok("límite por IP (429)", 429 in codigos)

print("\nFALLAS:", fallas)
sys.exit(1 if fallas else 0)
