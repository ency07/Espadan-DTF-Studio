"""Plain-language names and help. The desktop and web screens both read them."""

STYLE_HELP = {
    'Sólido limpio': 'Colores llenos, sin textura. El mejor si tu arte ya trae su propio grabado.',
    'Semitono suave': 'Puntos finos que dejan respirar la tela. Para degradados y fotos.',
    'Grabado de líneas': 'Rayas en diagonal. Para artes de colores planos.',
    'Grabado ondulado': 'Rayas que ondulan, tipo billete. Para artes de colores planos.',
    'Puntos gruesos': 'Puntos grandes y visibles, estilo retro.',
}

FABRIC_HELP = 'Ese color no se imprime: lo pone la camiseta. Así gastas menos tinta.'
EDGE_HELP = 'Marcado: solo quita el fondo de afuera. Desmarcado: quita ese color en todo el dibujo.'
WIDTH_HELP = 'Qué tan ancho quedará en la camiseta. Un pecho completo suele ir de 25 a 30 cm.'
CHOKE_HELP = 'Come un poquito la orilla para que no se asome el blanco. Las letras y líneas de menos de 1 mm se dejan enteras.'

FINISHES = [('none', 'Recto', 'La imagen tal cual, con sus cuatro esquinas.'),
            ('worn', 'Desgastado', 'Orilla rota, como un afiche viejo.'),
            ('vignette', 'Viñeta', 'Se funde en puntos hacia la camiseta.'),
            ('brush', 'Brochazos', 'Como pintado con brocha.'),
            ('splatter', 'Salpicado', 'Orilla rota con gotas alrededor.'),
            ('paper', 'Papel rasgado', 'Como arrancado a mano, con fibras en la orilla.'),
            ('smoke', 'Humo', 'El arte se deshace en remolinos suaves.'),
            ('round', 'Pincelada redonda', 'Un solo brochazo en círculo.'),
            ('frame', 'Marco', 'Una línea alrededor, separada del dibujo. Para artes de fondo completo.'),
            ('shape', 'Mi forma', 'La silueta que tú subas: escudo, mancha, sello…')]
AMOUNTS = [(1, 'Poco'), (2, 'Medio'), (3, 'Mucho')]
WEARS = [('none', 'Sin desgaste', 'El arte completo, como está.'),
         ('dust', 'Polvo', 'Puntitos faltantes, como estampado con muchos lavados.'),
         ('ink', 'Tinta gastada', 'Manchas grandes donde la tinta quedó débil.'),
         ('cracks', 'Grietas', 'Cuarteado, como un estampado viejo que se abrió.'),
         ('scratches', 'Rayones', 'Líneas finas cruzando el arte.'),
         ('weave', 'Tela asomada', 'Se alcanza a ver el tejido por zonas.'),
         ('own', 'Mi textura', 'Tu propia foto o escaneo: sus manchas se comen la tinta.')]
FINISH_HELP = 'Para que no se vea como un parche cuadrado.'

SHAPES = [('dot', 'Puntos'), ('line', 'Líneas rectas'), ('wave', 'Líneas onduladas'), ('diamond', 'Diamantes'),
          ('square', 'Cuadros'), ('cross', 'Cruces'), ('ellipse', 'Elipses'),
          ('euclidean', 'Euclidiana (puntos que se juntan)'),
          ('swell', 'Grabado: líneas que engordan'), ('crosshatch', 'Líneas cruzadas'), ('rings', 'Círculos'),
          ('brick', 'Ladrillo'), ('star', 'Estrellas'), ('latin', 'Cruz latina'), ('grain', 'Grano natural'), ('custom', 'Mi propia forma')]
DITHERS = [(None, 'No, usar la forma elegida'), ('floyd-steinberg', 'Grano irregular'), ('bayer', 'Grano en cuadrícula')]
TARGETS = [('all', 'Todo el diseño'), ('black', 'Solo lo negro'), ('white', 'Solo lo blanco'),
           ('both', 'Lo negro y lo blanco')]

GROUPS = [('trama', 'La trama (puntos y líneas)'), ('color', 'El color que se quita'),
          ('tinta', 'Gastar menos tinta'), ('detalle', 'Cuidar los detalles'), ('limpieza', 'Limpieza y archivo')]


def _range(group, key, label, help_text, low, high, unit='', step=1, needs=None):
    return dict(group=group, key=key, label=label, help=help_text, type='range', min=low, max=high,
                step=step, unit=unit, needs=needs)


def _check(group, key, label, help_text, needs=None):
    return dict(group=group, key=key, label=label, help=help_text, type='check', needs=needs)


def _choice(group, key, label, help_text, options, needs=None):
    return dict(group=group, key=key, label=label, help=help_text, type='choice',
                options=[list(option) for option in options], needs=needs)


CONTROLS = [
    _choice('trama', 'shape_name', 'Forma de la trama', 'El dibujito que se repite.', SHAPES),
    _range('trama', 'lpi', 'Finura de la trama', 'Más alto: más fina y discreta. Más bajo: más gruesa y visible.',
           10, 60, ' LPI'),
    _range('trama', 'angle', 'Inclinación', 'Gira la trama. Cambia si ves manchas raras (moiré).', 0, 90, '°'),
    _check('trama', 'halftone_entire', 'Poner trama en todo el diseño',
           'Apagado: la trama solo se nota en sombras transparentes y bordes suaves.'),
    _range('trama', 'tone_floor', 'Relleno de las sombras', 'Cuánto se cubre como mínimo en lo oscuro.',
           0, 100, '%', needs='halftone_entire'),
    _check('trama', 'tone_invert', 'Es para camiseta clara', 'Lo oscuro lleva los puntos más grandes.'),
    _choice('trama', 'dither_method', 'Cambiar la forma por grano', 'Textura de arena en vez de formas.', DITHERS),
    _check('trama', 'alpha_halftone', 'Conservar los colores', 'Apagado: sale en escala de grises.'),
    _check('trama', 'antialias', 'Bordes suaves', 'Apagado: puntos duros, que suelen imprimirse más limpios.'),
    _range('trama', 'min_dot_px', 'Borrar puntos diminutos', 'Los puntos más chicos que esto no se imprimen bien.',
           1, 15, ' px'),
    _range('color', 'black_tolerance', 'Cuánto negro quitar', 'Más alto: también quita grises oscuros.', 0, 100, '%'),
    _range('color', 'white_tolerance', 'Cuánto blanco quitar', 'Más alto: también quita grises claros.', 0, 100, '%'),
    _range('color', 'garment_tolerance', 'Cuánto del color quitar', 'Más alto: quita tonos parecidos.', 0, 100, '%'),
    _range('tinta', 'ink_reduction', 'Quitar tinta', 'Hace huecos para que sea más suave. 20 a 30% es normal.',
           0, 100, '%'),
    _choice('tinta', 'reduction_target', '¿En qué parte?', 'Dónde se quita esa tinta.', TARGETS),
    _check('tinta', 'tone_enabled', 'Quitar según lo claro u oscuro',
           'Reemplaza "Quitar tinta" por tres controles separados.'),
    _range('tinta', 'shadow_reduction', 'En las sombras', 'Partes oscuras.', 0, 100, '%', needs='tone_enabled'),
    _range('tinta', 'midtone_reduction', 'En los tonos medios', 'Ni claro ni oscuro.', 0, 100, '%', needs='tone_enabled'),
    _range('tinta', 'light_reduction', 'En las luces', 'Partes claras.', 0, 100, '%', needs='tone_enabled'),
    _range('tinta', 'shadow_boost', 'Avivar colores oscuros', 'Devuelve fuerza a las sombras. 0: sin cambio.',
           0, 100, '%'),
    _check('detalle', 'protect_details', 'Proteger letras y líneas finas', 'Para que no se rompan.'),
    _range('detalle', 'detail_strength', 'Fuerza de esa protección', 'Más alto: cuida más.', 0, 100, '%',
           needs='protect_details'),
    _range('detalle', 'detail_width_mm', 'Grosor de línea a cuidar', 'Las líneas de este grosor o menos.',
           .1, 2, ' mm', .05, needs='protect_details'),
    _check('detalle', 'protect_highlights', 'Proteger brillos', 'Menos huecos en lo más claro.'),
    _range('detalle', 'highlight_strength', 'Fuerza en los brillos', 'Más alto: cuida más.', 0, 100, '%',
           needs='protect_highlights'),
    _check('detalle', 'preserve_glow', 'Proteger resplandores', 'Halos y degradados suaves alrededor.'),
    _range('detalle', 'glow_strength', 'Fuerza en los resplandores', 'Más alto: cuida más.', 0, 100, '%',
           needs='preserve_glow'),
    _check('limpieza', 'clean_haze', 'Limpiar velo blanco', 'Borra restos casi invisibles que salen blancos.'),
    _range('limpieza', 'haze_threshold', 'Qué tanto limpiar', 'Más alto: borra más.', 0, 100, '%', needs='clean_haze'),
    _range('limpieza', 'output_dpi', 'Calidad del archivo', '300 es lo normal para imprimir.', 150, 600, ' DPI', 50),
]

BY_KEY = {control['key']: control for control in CONTROLS}

# Ready-made recipes of the advanced panel (keys match presets.BUILTINS).
RECIPES = {
    'Black fabric · breathable': 'Tela negra, más fresca', 'White fabric · breathable': 'Tela blanca, más fresca',
    'Glow & neon': 'Brillos y neón', 'Fine text & linework': 'Letras y líneas finas',
    'Haze cleanup': 'Limpiar velo blanco', 'Soft shadows': 'Sombras suaves',
    'Full halftone texture': 'Textura de trama completa', 'Noisy detail cleanup': 'Limpiar ruido',
    'Euclidean dots': 'Puntos euclidianos', 'Ellipse dots': 'Puntos en elipse',
}

GUIDE = [
    ('Abre tu arte', 'Ideal un PNG grande. Si sale el aviso rojo, se verá borroso al imprimir.'),
    ('Elige la camiseta', 'El color de la tela no se imprime.'),
    ('Toca un estilo', 'Las muestras son un pedazo de tu propio arte.'),
    ('Pon el ancho', 'Los ajustes avanzados son opcionales. Cambia uno a la vez.'),
    ('Elige el borde y descarga', 'El borde es opcional: quita el aspecto de parche cuadrado.'),
]


def summary(c):
    """What will be done to the art, in order, in plain words."""
    number = f"{c['print_width_cm']:g}".replace('.', ',')
    lines = [f"Queda de {number} cm de ancho a {c['output_dpi']} DPI." if c['print_size_enabled']
             else 'Queda del tamaño original de la imagen.']
    density = f"{c['lpi']:g} LPI" if c['lpi_enabled'] else f"celda de {c['pattern_size']:g} px"
    where = 'solo en el fondo de afuera' if c['edge_only'] else 'en todo el dibujo'
    for key, color in (('knockout_black', 'el negro'), ('knockout_white', 'el blanco'),
                       ('knockout_garment', 'el color de la camiseta')):
        if c[key]:
            lines.append(f'Se quita {color} {where}.')
    shape = dict(SHAPES)[c['shape_name']].lower()
    if c['dither_method']:
        lines.append(f"Textura: {dict(DITHERS)[c['dither_method']].lower()}.")
    elif c['halftone_entire']:
        lines.append(f"Trama de {shape} en todo el diseño ({density}).")
    else:
        lines.append('Colores llenos: la trama solo aparece en bordes suaves y transparencias.')
    if c['tone_enabled'] or c['ink_reduction']:
        lines.append('Se quita parte de la tinta para que quede más suave.')
    kept = [name for key, name in (('protect_details', 'líneas finas'), ('protect_highlights', 'brillos'),
                                   ('preserve_glow', 'resplandores')) if c[key]]
    if kept:
        lines.append('Se protegen: ' + ', '.join(kept) + '.')
    if c.get('edge_style', 'none') != 'none':
        lines.append(f"Borde: {dict((k, n) for k, n, _ in FINISHES)[c['edge_style']].lower()}.")
    if c.get('wear_kind', 'none') != 'none':
        lines.append(f"Desgaste: {dict((k, n) for k, n, _ in WEARS)[c['wear_kind']].lower()}.")
    if c.get('color_auto') or any(c.get(k) for k in ('color_brightness', 'color_contrast', 'color_saturation')):
        lines.append('Se ajusta el color de la tinta.')
    if c.get('contour_mm'):
        lines.append(f"Contorno de {c['contour_mm']} mm alrededor, incluido en el ancho.")
    if c.get('color_mode') == 'inks':
        lines.append(f"Se reduce a {c['ink_count']} tintas planas.")
    elif c.get('color_mode') == 'duo':
        lines.append('Todo el arte queda en dos colores.')
    if c['choke_px']:
        lines.append(f"Se recorta {c['choke_px']} px de la orilla.")
    if c['min_dot_px'] > 1:
        lines.append('Se borran los puntos demasiado pequeños.')
    if c['clean_haze']:
        lines.append('Se limpia el velo blanco.')
    return lines

ZONE_SUMMARY = {'solid': 'color lleno, sin trama', 'dot': 'trama de puntos', 'line': 'trama de líneas',
                'square': 'trama de cuadros', 'diamond': 'trama de rombos',
                'swell': 'líneas de grabado', 'crosshatch': 'líneas cruzadas', 'rings': 'círculos',
                'brick': 'ladrillo', 'star': 'estrellas', 'latin': 'cruces latinas', 'grain': 'grano natural'}
