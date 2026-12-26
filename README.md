# Gedox DTF Studio

Prepara tus artes para estampar en DTF: quita el fondo, pone tramas y bordes, muestra cómo se ve en la camiseta y arma la hoja de film con sus costos.

![Pantalla del programa](web/manual/pantalla.webp)

## Úsalo en la web, sin instalar nada

**https://gedox-dtf-studio.vercel.app**

Funciona en el navegador (la primera vez tarda en cargar y necesita internet). Tu imagen se procesa en tu equipo, no se sube a ningún servidor. Después de la primera vez se puede instalar y usar sin internet.

**Manual corto con imágenes:** https://gedox-dtf-studio.vercel.app/manual.html (también está en el botón "Manual" de arriba).

## Instalar en un PC (Windows 10 u 11)

1. Arriba en esta página: botón **Code** → **Download ZIP**, y descomprímelo.
2. Doble clic en **Instalar Gedox.bat** (necesita internet).
3. Abre **Gedox DTF Studio** desde el escritorio (o con **Ejecutar Gedox.bat**).

## Qué hace

- **Quitar el fondo:** de un clic, o con varita, mano alzada y pinceles. Limpia la orilla para que no quede el ribete del color anterior y marca los huecos que faltan.
- **Estilos:** sólido limpio, semitonos y tramas, pocas tintas y duotono.
- **Bordes:** recto, desgastado, brochazos, papel rasgado y otros.
- **Revisión antes de imprimir:** líneas, huecos y puntos demasiado pequeños.
- **Camiseta de prueba** en distintos colores y medidas por producto.
- **Hoja de film:** acomoda varios diseños y calcula costo y precio.
- **Salida para Vector Magic** y tira de prueba para tu maquila.

## Para quien programe

La web está en `web/`, el motor de imagen en los archivos `.py` de la raíz (en la web corre con Pyodide) y la ventana del PC en `desktop_web.py`.

```powershell
dtf_env\Scripts\python.exe -m unittest discover -s tests
node --test tests/*.mjs
```

## Crédito y licencia

Basado en el trabajo de **Iman Shirani** (Espadan LLC), publicado con licencia MIT. Cambios y ampliaciones de **Gedox**. El texto completo está en [LICENSE](LICENSE). Las letras de la web tienen su propia licencia en `web/fonts/`.
