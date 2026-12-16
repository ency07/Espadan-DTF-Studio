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
