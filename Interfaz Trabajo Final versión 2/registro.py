"""Exportación de lecturas recibidas a Excel."""
from statistics import mean, pstdev
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from configuracion import NAMES, status, range_text

def exportar(path, rows, specs):
    wb=Workbook(); ws=wb.active; ws.title='Lecturas WiFi'
    ws.append(['N°','Fecha y hora local','Tiempo (s)','Origen','Equipo Modbus']+[f'{n} ({specs[n]["unit"]})' for n in NAMES]+[f'Estado {n}' for n in NAMES])
    for r in rows:
        ws.append([r['id'],r['fecha'],r['t'],'Modbus TCP',r['endpoint']]+[r[n] for n in NAMES]+[status(r[n],specs[n]) for n in NAMES])
        ws.cell(ws.max_row,2).number_format='yyyy-mm-dd hh:mm:ss.000'
    st=wb.create_sheet('Estadísticas'); st.append(['Variable','Unidad','N','Media','Mínimo','Máximo','Desv. estándar pobl.','Fuera de rango','Precaución'])
    for n in NAMES:
        a=[r[n] for r in rows if r[n] is not None]; spec=specs[n]
        st.append([n,spec['unit'],len(a),mean(a) if a else None,min(a) if a else None,max(a) if a else None,pstdev(a) if a else None,sum(status(v,spec)=='FUERA DE RANGO' for v in a),sum(status(v,spec)=='PRECAUCIÓN' for v in a)])
    cfg=wb.create_sheet('Criterios'); cfg.append(['Variable','Rango aplicado','Referencia'])
    for n in NAMES: cfg.append([n,range_text(specs[n]),specs[n]['source']])
    cfg.append(['Origen','Registros recibidos por WiFi; sin dato = celda vacía','No certifica la calidad integral del agua'])
    cfg.append(['Norma','D.S. 004-2017-MINAM, categoría 3 D1','https://www.minam.gob.pe/wp-content/uploads/2017/06/DS-004-2017-MINAM.pdf'])
    for sheet in wb:
        sheet.freeze_panes='A2'; sheet.auto_filter.ref=sheet.dimensions
        for c in sheet[1]: c.fill=PatternFill('solid',fgColor='173650'); c.font=Font(color='FFFFFF',bold=True); c.alignment=Alignment(wrap_text=True,vertical='center')
        sheet.row_dimensions[1].height=32
        for col in sheet.columns:
            width=max(len(str(c.value or '')) for c in col)
            sheet.column_dimensions[get_column_letter(col[0].column)].width=min(80,max(14,width+3))
    for row in st.iter_rows(min_row=2,min_col=4,max_col=7):
        for c in row: c.number_format='0.000'
    wb.save(path)
