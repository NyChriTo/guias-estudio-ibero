// Comportamiento del lado del cliente. Sin dependencias.
(function () {
  "use strict";
  const csrf = document.querySelector('meta[name="csrf-token"]')?.content || "";

  // Llamadas a la API JSON con el token CSRF
  window.api = async function (metodo, url, cuerpo) {
    const resp = await fetch(url, {
      method: metodo,
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
      body: cuerpo ? JSON.stringify(cuerpo) : undefined,
      credentials: "same-origin",
    });
    const datos = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(datos.error || "Error " + resp.status);
    return datos;
  };

  // ---------- Menú lateral en celular ----------
  document.querySelector("[data-menu]")?.addEventListener("click", (e) => {
    e.stopPropagation();
    document.body.classList.toggle("menu-abierto");
  });
  document.addEventListener("click", (e) => {
    if (document.body.classList.contains("menu-abierto") && !e.target.closest("#lateral")) {
      document.body.classList.remove("menu-abierto");
    }
  });

  // ---------- Clics delegados ----------
  document.addEventListener("click", async (ev) => {
    // Borrar -> DELETE /api/...
    const borrar = ev.target.closest("[data-borrar]");
    if (borrar) {
      if (!confirm(borrar.dataset.confirmar || "¿Borrar?")) return;
      borrar.disabled = true;
      try {
        await api("DELETE", borrar.dataset.borrar);
        if (borrar.dataset.despues) location.href = borrar.dataset.despues;
        else location.reload();
      } catch (e) {
        alert(e.message);
        borrar.disabled = false;
      }
      return;
    }

    // Acciones POST genéricas con confirmación (p. ej. enviar enlace de recuperación)
    const accion = ev.target.closest("[data-accion-post]");
    if (accion) {
      if (accion.dataset.confirmar && !confirm(accion.dataset.confirmar)) return;
      accion.disabled = true;
      try {
        const r = await api("POST", accion.dataset.accionPost);
        alert(r.mensaje || "Listo.");
      } catch (e) {
        alert(e.message);
      }
      accion.disabled = false;
      return;
    }

    // Votar "me sirve" en el foro
    const votar = ev.target.closest("[data-votar]");
    if (votar) {
      try {
        const r = await api("POST", votar.dataset.votar);
        votar.setAttribute("aria-pressed", r.votado ? "true" : "false");
        votar.querySelector("[data-votos]").textContent = r.votos;
      } catch (e) {
        alert(e.message);
      }
      return;
    }

    // Editor: agregar renglón
    const agregar = ev.target.closest("[data-agregar]");
    if (agregar) {
      const clave = agregar.dataset.agregar;
      const lista = document.getElementById("lista-" + clave);
      lista.appendChild(document.getElementById("tpl-" + clave).content.cloneNode(true));
      lista.lastElementChild.querySelector("input, textarea")?.focus();
      actualizarEditor();
      return;
    }

    // Editor: quitar renglón
    const quitar = ev.target.closest("[data-quitar]");
    if (quitar) {
      const item = quitar.closest(".renglon, .renglon-tabla");
      const conTexto = [...item.querySelectorAll("input, textarea")].some((c) => c.value.trim());
      if (conTexto && !confirm("¿Quitar este elemento?")) return;
      item.remove();
      actualizarEditor();
    }
  });

  // ---------- Editor de guías ----------
  const formPlan = document.getElementById("form-plan");
  function actualizarEditor() {
    if (!formPlan) return;
    document.querySelectorAll(".lista-dinamica").forEach((lista) => {
      lista.querySelectorAll(":scope > .renglon-tabla > .numero-renglon").forEach((n, i) => (n.textContent = i + 1));
      const clave = lista.id.replace("lista-", "");
      const conteo = document.querySelector(`[data-conteo="${clave}"]`);
      if (conteo) conteo.textContent = lista.children.length || "";
    });
    const suma = document.querySelector("[data-suma-evaluacion]");
    if (suma) {
      const total = [...document.querySelectorAll("[data-porcentaje]")].reduce((a, i) => a + (parseInt(i.value, 10) || 0), 0);
      suma.textContent = total ? `Suma: ${total} %` + (total === 100 ? " ✓" : total > 100 ? " — no puede pasar de 100 %" : " — falta llegar a 100 %") : "";
      suma.style.color = total === 100 ? "var(--ok)" : total > 100 ? "var(--peligro)" : "var(--alerta)";
    }
  }
  if (formPlan) {
    actualizarEditor();
    let sucio = false;
    formPlan.addEventListener("input", (e) => {
      sucio = true;
      if (e.target.matches("[data-porcentaje]")) actualizarEditor();
    });
    formPlan.addEventListener("submit", () => (sucio = false));
    window.addEventListener("beforeunload", (e) => {
      if (sucio) e.preventDefault();
    });
  }

  // ---------- Filtro rápido de tablas ----------
  document.querySelectorAll("[data-filtrar]").forEach((input) => {
    const tabla = document.querySelector(input.dataset.filtrar);
    input.addEventListener("input", () => {
      const q = input.value.toLowerCase();
      tabla.querySelectorAll("tbody tr").forEach((tr) => {
        tr.hidden = q && !tr.textContent.toLowerCase().includes(q);
      });
    });
  });

  // ---------- Apariencia: vista previa en vivo ----------
  const formApariencia = document.getElementById("form-apariencia");
  if (formApariencia) {
    const html = document.documentElement;
    const color = document.getElementById("color-personal");
    const muestra = document.querySelector("[data-muestra-personal]");
    const luminancia = (hex) => {
      const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
        .map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
      return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
    };
    function previsualizar() {
      const tema = formApariencia.querySelector('input[name="tema"]:checked')?.value || "ibero";
      const modo = formApariencia.querySelector('input[name="modo"]:checked')?.value || "claro";
      html.dataset.tema = tema;
      html.dataset.modo = modo;
      muestra?.style.setProperty("--m-primario", color.value);
      muestra?.style.setProperty("--m-lateral", `color-mix(in srgb, ${color.value} 40%, #0b0e13)`);
      if (tema === "personalizado") {
        const l = luminancia(color.value);
        html.style.setProperty("--primario", color.value);
        html.style.setProperty("--sobre-primario", 1.05 / (l + 0.05) >= (l + 0.05) / 0.0625 ? "#ffffff" : "#1a1d23");
      } else {
        html.style.removeProperty("--primario");
        html.style.removeProperty("--sobre-primario");
      }
    }
    formApariencia.addEventListener("change", previsualizar);
    color.addEventListener("input", () => {
      formApariencia.querySelector('input[value="personalizado"]').checked = true;
      previsualizar();
    });
  }

  // ---------- Mensajes ----------
  document.querySelector("[data-nueva-conversacion]")?.addEventListener("change", (e) => {
    if (e.target.value) location.href = e.target.dataset.nuevaConversacion + "/" + e.target.value;
  });

  const contadores = document.querySelectorAll("[data-contador-mensajes]");
  async function revisarNoLeidos() {
    try {
      const r = await api("GET", "/api/mensajes/no-leidos");
      contadores.forEach((c) => {
        c.textContent = r.total;
        c.hidden = !r.total;
      });
    } catch (_) { /* sin sesión o sin permiso */ }
  }
  if (contadores.length) setInterval(revisarNoLeidos, 30000);

  const caja = document.getElementById("chat-mensajes");
  if (caja) {
    const form = document.getElementById("chat-form");
    const texto = form?.querySelector("textarea");
    let ultimo = parseInt(caja.dataset.ultimo, 10) || 0;
    let ocupado = false;
    const abajo = () => (caja.scrollTop = caja.scrollHeight);
    abajo();

    function pintar(m) {
      if (caja.querySelector(`[data-id="${m.id}"]`)) return;
      caja.querySelector("[data-sin-mensajes]")?.remove();
      const div = document.createElement("div");
      div.className = "burbuja" + (m.mio ? " mia" : "");
      div.dataset.id = m.id;
      const p = document.createElement("p");
      p.textContent = m.texto;
      const t = document.createElement("time");
      t.textContent = m.hora;
      div.append(p, t);
      caja.appendChild(div);
      ultimo = Math.max(ultimo, m.id);
    }

    async function traer() {
      if (ocupado) return;
      ocupado = true;
      try {
        const cercaDelFinal = caja.scrollHeight - caja.scrollTop - caja.clientHeight < 80;
        const nuevos = await api("GET", `${caja.dataset.api}?despues=${ultimo}`);
        nuevos.forEach(pintar);
        if (nuevos.length && cercaDelFinal) abajo();
      } catch (_) { /* se reintenta en el siguiente ciclo */ }
      ocupado = false;
    }
    setInterval(traer, 4000);

    if (form) {
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        const valor = texto.value.trim();
        if (!valor) return;
        texto.disabled = true;
        try {
          await api("POST", caja.dataset.api, { texto: valor });
          texto.value = "";
          texto.style.height = "";
          await traer();
          abajo();
        } catch (err) {
          alert(err.message);
        }
        texto.disabled = false;
        texto.focus();
      });
      texto.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
          e.preventDefault();
          form.requestSubmit();
        }
      });
      texto.addEventListener("input", () => {
        texto.style.height = "auto";
        texto.style.height = Math.min(texto.scrollHeight, 140) + "px";
      });
    }
  }
})();
