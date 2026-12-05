(() => {
    const paneles = document.querySelectorAll("[data-panel-actualizable][id]");
    if (!paneles.length) return;

    let enCurso = false;
    let consultaAnterior = 0;
    async function actualizar() {
        if (document.hidden || enCurso || Date.now() - consultaAnterior < 5000) return;
        enCurso = true;
        consultaAnterior = Date.now();
        try {
            const url = new URL(location.href);
            if (paneles[0].dataset.panelFragmento) url.searchParams.set("fragmento", paneles[0].dataset.panelFragmento);
            const respuesta = await fetch(url, {
                cache: "no-store",
                redirect: "error",
                signal: AbortSignal.timeout(15000),
            });
            if (!respuesta.ok) return;
            const pagina = new DOMParser().parseFromString(await respuesta.text(), "text/html");
            for (const bloque of paneles) {
                const actualizado = pagina.getElementById(bloque.id);
                if (actualizado && !bloque.contains(document.activeElement) && bloque.innerHTML !== actualizado.innerHTML) {
                    bloque.innerHTML = actualizado.innerHTML;
                }
            }
        } catch {
            // El siguiente intervalo vuelve a consultar.
        } finally {
            enCurso = false;
        }
    }

    window.setInterval(actualizar, 60000);
    document.addEventListener("visibilitychange", actualizar);
})();
