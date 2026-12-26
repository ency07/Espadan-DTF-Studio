# Changelog — Gedox DTF Studio

## Cambio de nombre a Gedox DTF Studio

- Nombre, icono, archivos para instalar y abrir, y dirección web nuevos. Lo guardado en el programa del PC se conserva.

## Sin internet, celular, manual y pruebas automáticas

- La web se puede instalar (celular y computador) y, después de abrirla una vez, funciona sin internet.
- En el celular: todos los botones caben, "Abrir arte" se ve al entrar, la vista previa sigue a la vista al elegir estilo y al recortar.
- Corregido: mover una estampa en la hoja justo después de cambiar un número podía perder la posición.
- Manual corto en español con imágenes (botón "Manual" arriba, o dentro de "¿Cómo se usa?").
- Cada vez que se suben cambios, GitHub corre las pruebas del motor, de la pantalla y de la web en un navegador.

## Varios artes y hoja a mano

- "Varios artes con estos ajustes": hasta 20 de una vez, a un ZIP o directo a la hoja. Avisa cuáles conviene revisar.
- En la hoja se arrastran y giran las estampas (también con las flechas y la tecla R). Las montadas salen en rojo y no dejan descargar.
- "Volver al acomodo automático" deshace lo movido a mano.
- Topes para que no se congele: 300 estampas por pedido, imágenes de hasta 80 megapíxeles y medidas de hoja dentro de rango.

## Comodidades del día a día

- "Ver en camiseta": el diseño puesto sobre una camiseta del color elegido, a escala por talla.
- Botones de medida por producto (pecho, bolsillo, espalda, manga, gorra, bolso).
- Arrastrar una imagen encima abre el arte (o la agrega a la hoja).
- El archivo descargado dice diseño, ancho y tela.

## Guardar trabajo, costo completo y deshacer

- El trabajo se guarda solo: al volver a abrir siguen el arte, el recorte, las zonas, los ajustes, la hoja y los precios.
- Costo completo: camiseta, estampado y empaque se suman al film; muestra cuánto cuesta, precio sugerido y ganancia.
- Deshacer y rehacer los ajustes (botones o Ctrl+Z / Ctrl+Y).
- "Vaciar la hoja" quita todos los diseños de una vez.

## Hoja de film

- Se ve cómo queda cada hoja antes de descargarla, con su largo y cuánto se aprovecha.
- Acomodo nuevo que gasta menos film (sobre todo con pocos diseños).
- "Enviar a la hoja de film" desde el arte que estás preparando.
- La hoja y los costos se actualizan solos al cambiar copias, anchos o medidas.

## Pocas tintas, duotono y bordes nuevos

- Paso 4: "Cuántos colores" permite dejar el arte en 2 a 8 tintas planas (cada una se puede cambiar por otro color) o en dos colores (duotono).
- Paso 5: bordes nuevos: papel rasgado, humo, pincelada redonda, marco y "Mi forma" (con un dibujo que subes tú).
- La exportación para Vector Magic sale con los mismos colores elegidos.

## Grano natural

- Trama nueva de puntos al azar, sin cuadrícula ni patrón repetido, para pieles y degradados. También en las zonas.
- El mismo arte con los mismos ajustes da siempre el mismo archivo.

## Tramas nuevas

- Seis tramas más: líneas de grabado que engordan con la luz del arte, líneas cruzadas, círculos, ladrillo, estrellas y cruz latina.
- También sirven en las zonas. Las estrellas, las cruces y los círculos no se inclinan.
- Falta confirmar en impresión DTF qué grosor sale bien con cada una.

## Trama por zonas

- Paso 4: se marca una parte del arte (varita o a mano) y esa parte lleva otra forma y tamaño de punto, o queda a color lleno.
- Hasta 6 zonas, cada una con su trama; donde se cruzan manda la última.
- Las zonas no se guardan en los preajustes: pertenecen a cada arte.

## Quitar fondo con un clic

- Paso 2: botón "Quitar fondo" para fondos de un solo color (negro, blanco, amarillo...). No entra en las formas cerradas y se deshace en "Editar recorte".
- Se probó un modelo de IA (ISNet) y se descartó: en ilustraciones borraba personajes y letreros.

## Un solo programa y un icono propio

- "Ejecutar Espadan.bat" abre la misma ventana que el icono del escritorio (antes abría la pantalla vieja) y llama al instalador si falta algo.
- Icono nuevo en el escritorio, la ventana, la barra de tareas y la web.
- README: se quitó la descarga del .exe del proyecto original.

## Contorno

- Paso 5: borde de color alrededor del diseño, de 1 a 8 mm, con esquinas redondas. Va incluido en el ancho.
- Corregido: "Cargar configuración" no traía el color y contraste guardado.

## Color y contraste

- Paso 4: brillo, contraste, intensidad del color y "Mejorar solo" para artes apagados.
- Solo cambia el color de la tinta: lo que se imprime y lo que se quita queda igual.
- Se aplica al archivo final y al de vectorizar, y se guarda en los preajustes.

## Subir mi propia textura

- "Mi textura": una foto o escaneo tuyo se usa como desgaste; sus manchas se comen la tinta.
- Las texturas se guardan en cada equipo (sin cuentas). Descargar y Subir las pasa a otro.
- El preajuste recuerda cuál usa y avisa si no está en el equipo.

## Desgaste en todo el arte

- Paso 5: polvo, tinta gastada, grietas, rayones y tela asomada, con fuerza, tamaño y "otra variación".
- Las marcas se dibujan en milímetros: la vista y el archivo final muestran lo mismo.
- Se guarda en los preajustes.

## Prueba: ventana de PC con la pantalla de la web

- "Poner Espadan en el escritorio.bat" crea un icono que abre la ventana sin consola; si falla, muestra un aviso.
- En un PC nuevo: descargar el proyecto y abrir "Instalar Espadan.bat". Pone Python si falta, los componentes y el icono del escritorio.
- El icono abre la ventana sin consola; si algo falla, muestra un aviso.

## 0.012 (fase 1: que nada se arruine al imprimir)
- El recorte de orilla deja enteras las letras y rayas de menos de 1 mm (PC y web).
- Todas las tramas respetan el tono: un gris al 50 % cubre el 50 %. Cambia un poco cómo se ven también Puntos y Líneas en sombras y luces.
- Elipse vuelve a ser puntos en los tonos claros; antes se unía en rayas desde muy temprano.
- Revisión antes de descargar: rayas finas, huecos y puntos sueltos marcados sobre el dibujo.
- Tira de prueba a tamaño real para la maquila.
- Grises de 16 bits y archivos CMYK se abren con su color.
- Un ajuste guardado o una receta ya no cambian el ancho sin avisar; fuera de 3-60 cm la web lo corrige a la vista.
- Web: los errores quedan en pantalla hasta cerrarlos; un archivo dañado no altera el arte abierto.

## 0.011 (correcciones de la auditoría)
- Hoja de film (PC y web): cada diseño entra con el ancho real de su archivo, no con 28 cm, y avisa si lo cambias.
- Tramas Cuadrado, Diamante, Euclidiana y Elipse (PC y web): ahora respetan el tamaño pedido; antes salían más finas.
- Web: un preajuste dañado ya no impide abrir la app; al importar se descarta y se avisa.
- Web: "Para Vector Magic" vuelve a usar la forma que eliges.
- Web: el aviso de calidad del arte se ve junto a la vista previa.

## 0.010 (web)
- En Modo Fácil, controles de la trama en el paso 4: inclinación, tamaño y forma, con botones de uso común o a gusto.
- Borde con control fino: cuánto se mete la rotura y tamaño de las gotas (salpicado).
- Cuatro preajustes más (grabado antiguo, grunge salpicado, desteñido, retro cómic), separados en "Por camiseta" y "Por estilo".
- Preajustes de fábrica de un clic, basados en los ajustes que más se repiten en herramientas, guías y foros de DTF.
- Mis preajustes: guardar, borrar, elegir cuál se carga al abrir, exportar e importar.
- Pasos colapsables con pin; botones "Quitar arte" y "Restablecer ajustes".
- La guía se abre sola solo la primera vez.
- Cambiar de camiseta ya no borra los demás ajustes.

## 0.009 (web)
- Recorte: varita con sensibilidad, mano alzada (sumar/restar), pinceles de borrar y recuperar, conservar, deshacer y zoom.
- Pantalla nueva según el diseño "Pressroom": modos Fácil y Experto, pestañas y vista de celular.
- Tema claro y oscuro.

## 0.008 — Acabado de borde

- Nuevo paso "¿Qué borde?": recto, desgastado, viñeta, brochazos o salpicado, en tres intensidades, con muestra de tu arte.
- Funciona en PC y web, y también en la salida para Vector Magic.

## 0.007 — Más clara, en PC y web

- Todo en español y cada control explica qué hace.
- Los estilos se eligen viendo una muestra de tu propio arte.
- Debajo del resultado dice en palabras qué se le hace al arte.
- Botón "Volver a lo recomendado" y guía rápida.
- La web ahora tiene los ajustes avanzados, recetas, forma propia, guardar y cargar ajustes, ver original, marcar lo que se quita y TIFF.

## Versión web

- El mismo motor corre dentro del navegador (carpeta `web/`), publicable en Vercel. Las imágenes no salen del equipo.

## 0.006 — Acabado, salida para Vector Magic y hoja de film

- Corregido: la limpieza de puntos borraba partes del diseño cada 256 filas y era muy lenta.
- Corregido: las formas `euclidean` y `ellipse` dejaban el diseño casi vacío.
- Nuevo panel "Paso a paso": prenda, estilo y tamaño. Lo demás queda en "Ajustes avanzados".
- Nuevo: quitar solo el fondo, recortar borde (0–3 px), grabado de líneas y ondulado.
- Nuevo: exportar para Vector Magic (limpio o trama gruesa) con lista de colores.
- Nuevo: hoja de film con acomodo automático, costo y precio sugerido.

## 0.005 — Changes since 0.001

Recorded: **2026-11-01**

This entry covers the cumulative changes from the original **0.001** release to **0.005**.

### Added

#### Coverage controls for black and white garments

- Independent white knockout alongside black knockout, with separate tolerance controls.
- **Ink reduction** to create transparent gaps even in fully opaque artwork.
- Reduction targets for the whole design, black areas, white areas, or both.
- RGB channel-distance matching to reduce unintended removal of saturated colors.
- An estimate of alpha coverage reduction relative to the source artwork.

#### Glow and detail protection

- **Preserve glow / soft edges** to protect colored halos and soft alpha transitions.
- Prevention of bright, scattered opaque specks in translucent halos when Glow protection and Smooth edges are enabled.
- **Protect bright highlights** to reduce fewer pixels in bright areas and reflections.
- **Protect fine text / lines** to protect narrow features using local contrast and geometry.
- Independent protection strengths and an approximate fine-stroke width setting.
- Separate **Shadows / Midtones / Highlights** reduction controls with smooth tonal transitions.

#### Preview and print sizing

- Black, white, and transparent checkerboard preview backgrounds, excluded from export.
- Checkerboard cells that remain the same display size while zooming.
- Side-by-side **Before / After** comparison with synchronized zoom and pan.
- **Fit** and **100%** view controls.
- Print width in centimeters and output DPI, with the original aspect ratio preserved.
- Lanczos resampling to convert physical print dimensions into output pixel dimensions.
- Pattern density in **LPI**, with cell size calculated from DPI.
- TIFF input alongside PNG and JPEG.
- EXIF orientation handling when loading artwork.

#### Presets

- **Clean start**, **Black fabric · breathable**, **White fabric · breathable**, **Glow & neon**, and **Fine text & linework** presets.
- Save and restore settings as JSON.
- Preset type and range validation before applying settings.
- Custom-mask file references in presets, without embedding the source artwork.

### Interface changes

- A redesigned main interface with three sections: presets, coverage, and detail protection.
- Simple checkboxes for glow, highlight, and fine-detail protection.
- Precise controls moved into **Advanced settings**, collapsed by default.
- **Pattern / Print size / Protection** tabs for advanced controls.
- Clear disabled-control states and an indication when tonal coverage is active.
- Open design and Export PNG in the header, with display controls above the preview.
- Render status, output dimensions, DPI, and active protections displayed below the preview.
- **Pro Edition** and the version number included in the window title.
- A clearly styled **About / Support** button fixed below the settings panel, independent of scrolling.
- Gray **GitHub** and yellow **Donate (PayPal)** buttons in the About dialog, matching the original release's distinction.

### Fixed

- Transparency is preserved in grayscale output instead of replacing alpha with a fully opaque channel.
- Black/white knockout affects alpha in grayscale output.
- The **diamond** pattern range is corrected so it no longer disappears completely at some alpha levels.
- DPI is preserved during processing and PNG export; existing embedded color-profile metadata is retained.
- Replacing a custom mask refreshes the result even when custom is already selected.
- Rendering and export are paused when custom is selected without a valid mask.
- Transparent mask backgrounds are treated as white thresholds rather than unintended printed regions at intermediate alpha levels.
- The preview is fitted again when a new design is loaded.
- Image, mask, preset, and export errors are reported to the user.
- Export of an outdated result is disabled until the latest settings finish rendering.
- Coverage estimates use mean alpha so comparisons remain meaningful after resizing.

### Processing and project tooling

- Rendering moved from the main UI thread to a background thread.
- A short debounce groups rapid setting changes and reduces repeated work during slider movement.
- Outdated results are discarded; old rendering is interrupted when settings change or the application closes.
- Strip-based processing bounds intermediate calculation memory. Fine-detail detection still accesses the full image.
- The source image is cached in memory instead of reopening the file for every setting change.
- Added `requirements.txt`, README documentation, tests, and `build.ps1`.
- Final executables are kept in `OUTPUT/build`.
- PyInstaller intermediates and review images are stored in `.artifacts`, with this convention recorded in `AGENTS.md`.
- Separate versioned executable builds preserve earlier releases.

### Validation

- 19 processing, preset, and UI behavior tests passed for 0.004, the processing base of the current release.
- The 0.005 presentation changes were checked separately: Pro Edition titles, About-button visibility at small window sizes and after scrolling, and GitHub/PayPal labels and URLs.
- Basic, advanced, side-by-side, and 950 × 650 window layouts were visually reviewed.
- `ESPADAN-DTF-STUDIO-V0.005.exe` was built successfully.

### Scope

Glow and detail protection are image-based heuristics. This release does not recognize text, generate luminous or metallic ink, or directly control a RIP's white underbase. Coverage estimates do not measure ink usage or fabric breathability. The RIP must preserve transparent gaps in the underbase, and the result should be checked with sample prints.

See [README.md](README.md) for usage and settings.

---

## 0.006 (mejoras-dtprep) — Features inspired by DTPrep (clean-room)

Branch: `mejoras-dtprep`. All additions are original implementations; no DTPrep code or brand was copied.

### Added
- **Garment color knockout**: remove any garment color (not just black/white), with color picker, tolerance slider, and glow protection. Presets store `garment_color` and `garment_tolerance`.
- **Clean semi-transparent haze**: remove stray low-alpha pixels that cause white haze, with adjustable threshold.
- **Shadow color boost**: restore color intensity in shadow areas (0-100%).
- **Minimum dot size**: remove connected components smaller than N×N pixels (area-based, 4-connectivity).
- **Halftone entire design**: apply halftone to solid/opaque areas too, for a softer feel.
- **Export QA**: `validate_result()` checks dimensions, mode, DPI, fully-transparent output, and warns in the status bar.
- Tests: 48 automated tests across phases 1-6 (core + presets + QA). `.gitignore` for venv, pycache, and generated PNGs. `Ejecutar Espadan.bat` launcher.

### Changed
- `process_image()` extended with new optional parameters (all default to no-op for backward compatibility).
- Presets schema extended; old presets without new keys still validate.

## 0.007 (mejoras-dtprep) — Fases 7-9 (formas, preview, extras)

### Added
- New halftone shapes: **euclidean** and **ellipse** (PatternLibrary + UI + presets + tests).
- **Knockout mask overlay** preview (toolbar checkbox) to visualize removed areas.
- **TIFF export** alongside PNG (auto-detected by extension, DPI/ICC preserved).
- Extended **QA validation**: warns on excessive semi-transparent pixels and on >85% coverage removal vs. source.
- New built-in presets: Colored garment · knockout, Haze cleanup, Soft shadows, Full halftone texture, Noisy detail cleanup, Euclidean dots, Ellipse dots.

### Tests
- 76 automated tests total (all passing).

## 0.008 (mejoras-dtprep) — Fases 10-11 (dithering, tooltips)

### Added
- **Optional dithering** (isolated, default off): Floyd-Steinberg and Bayer ordered modes in `process_image(..., dither_method=...)`, with PatternLibrary untouched. `dither_method=None` keeps the classic screening behavior.
- **Professional tooltips** on every control (sliders, checkboxes, combos, buttons) explaining what each one does and what happens when you increase/decrease it.
- **Quick guide** button (`? Guía rápida`) with a plain-language summary of all sections.
- Tests: 93 automated tests total (dithering + UI tooltip coverage via offscreen Qt).

### Tests
- All 93 tests passing.
