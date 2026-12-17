"""One-click choices for the simple panel. Each entry overrides preset defaults."""

FABRICS = {
    'Camiseta negra': dict(knockout_black=True, black_tolerance=25, background='#000000'),
    'Camiseta blanca': dict(knockout_white=True, white_tolerance=20, tone_invert=True,
                            background='#ffffff'),
    'Camiseta de color': dict(knockout_garment=True, garment_tolerance=25),
    'No quitar ningún color': dict(background='transparent'),
}

_HARD = dict(antialias=False, lpi_enabled=True, min_dot_px=3)
STYLES = {
    'Sólido limpio': dict(_HARD, lpi=35.0),
    'Semitono suave': dict(_HARD, shape_name='dot', lpi=30.0, angle=22,
                           halftone_entire=True, tone_floor=50),
    'Grabado de líneas': dict(_HARD, shape_name='line', lpi=22.0, angle=45,
                              halftone_entire=True, tone_floor=30),
    'Grabado ondulado': dict(_HARD, shape_name='wave', lpi=22.0, angle=30,
                             halftone_entire=True, tone_floor=30),
    'Puntos gruesos': dict(_HARD, shape_name='dot', lpi=15.0, angle=22,
                           halftone_entire=True, tone_floor=25),
}

def _look(style, choke=1, finish='none', **advanced):
    return dict(style=style, edge_only=True, choke_px=choke, edge_style=finish, edge_amount=2,
                edge_depth=100, edge_drop=100, advanced=advanced)


# Factory presets: the starting points that repeat across DTF tools, guides and forums.
# 'set' only lists what the preset changes; the print width is always the user's.
FACTORY = [
    dict(group='Por camiseta', id='negra', name='Camiseta negra', help='Lo más usado: el negro no se imprime.',
         set=dict(fabric='Camiseta negra', **_look('Sólido limpio'))),
    dict(group='Por camiseta', id='blanca', name='Camiseta blanca', help='El blanco no se imprime.',
         set=dict(fabric='Camiseta blanca', **_look('Sólido limpio'))),
    dict(group='Por camiseta', id='color', name='Camiseta de color', help='No imprime el color de la tela.',
         set=dict(fabric='Camiseta de color', **_look('Sólido limpio'))),
    dict(group='Por estilo', id='suave', name='Suave al tacto', help='Trama de puntos y menos tinta.',
         set=_look('Semitono suave', lpi=35.0, ink_reduction=20, protect_details=True)),
    dict(group='Por estilo', id='foto', name='Foto y degradados', help='Puntos más finos, cuida las luces.',
         set=_look('Semitono suave', lpi=45.0, min_dot_px=2, protect_details=True, protect_highlights=True)),
    dict(group='Por estilo', id='vintage', name='Vintage gastado', help='Puntos visibles y orilla rota.',
         set=_look('Semitono suave', finish='worn', lpi=27.0)),
    dict(group='Por estilo', id='grabado', name='Grabado antiguo', help='Líneas y orilla gastada.',
         set=_look('Grabado de líneas', finish='worn')),
    dict(group='Por estilo', id='grunge', name='Grunge salpicado', help='Puntos visibles y gotas alrededor.',
         set=_look('Semitono suave', finish='splatter', lpi=22.0)),
    dict(group='Por estilo', id='destenido', name='Desteñido', help='La tela se asoma, como muy lavada.',
         set=_look('Semitono suave', lpi=30.0, ink_reduction=45, protect_details=True)),
    dict(group='Por estilo', id='retro', name='Retro cómic', help='Puntos grandes y orilla recta.',
         set=_look('Puntos gruesos')),
    dict(group='Por estilo', id='letras', name='Letras y logos', help='No come la orilla: cuida líneas finas.',
         set=_look('Sólido limpio', choke=0, protect_details=True, detail_strength=95)),
    dict(group='Por estilo', id='neon', name='Brillos y neón', help='Conserva resplandores sobre negro.',
         set=dict(fabric='Camiseta negra', **_look('Semitono suave', lpi=35.0, ink_reduction=25, tone_enabled=True,
                  preserve_glow=True, protect_highlights=True, protect_details=True))),
]
