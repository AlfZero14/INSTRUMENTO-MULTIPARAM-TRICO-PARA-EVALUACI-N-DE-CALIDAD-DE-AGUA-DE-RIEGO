"""Configuración de variables, límites y colores de AQUA SCADA."""
VARIABLES = {
    'Temperatura': dict(sensor='PT100', unit='°C', color='#38bdf8', digits=2, low=22., high=28., source='ECA D1: Δ3 °C; referencia inicial configurable 25 °C'),
    'pH': dict(sensor='Electrodo de pH', unit='pH', color='#34d399', digits=2, low=6.5, high=8.5, source='ECA D1: 6.5–8.5'),
    'Conductividad': dict(sensor='Sensor EC', unit='µS/cm', color='#fbbf24', digits=0, low=None, high=2500., source='ECA D1: máximo 2500 µS/cm'),
    'Turbidez': dict(sensor='Sensor óptico', unit='NTU', color='#22d3ee', digits=2, low=None, high=10., source='Umbral operativo de ejemplo, no ECA'),
    'TDS': dict(sensor='Sensor TDS', unit='mg/L', color='#a78bfa', digits=0, low=None, high=1000., source='Umbral operativo de ejemplo, no ECA'),
}
NAMES = list(VARIABLES)
BG='#0b1423'; PANEL='#142338'; BORDER='#263a51'; FG='#e6edf5'; MUTED='#9fb0c3'; BLUE='#38bdf8'
COLORS={'NORMAL':'#4ade80','PRECAUCIÓN':'#facc15','FUERA DE RANGO':'#fb7185','SIN DATOS':'#94a3b8'}

def status(value, spec):
    if value is None: return 'SIN DATOS'
    lo,hi=spec['low'],spec['high']
    if (lo is not None and value<lo) or (hi is not None and value>hi): return 'FUERA DE RANGO'
    margin=(hi-lo)*.1 if lo is not None and hi is not None else abs(hi or lo or 1)*.1
    if (lo is not None and value<=lo+margin) or (hi is not None and value>=hi-margin): return 'PRECAUCIÓN'
    return 'NORMAL'

def range_text(spec):
    lo,hi=spec['low'],spec['high']
    return f'{lo:g} – {hi:g} {spec["unit"]}' if lo is not None and hi is not None else f'≤ {hi:g} {spec["unit"]}'
