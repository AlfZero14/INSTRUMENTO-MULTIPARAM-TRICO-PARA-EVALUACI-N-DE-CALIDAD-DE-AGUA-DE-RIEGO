"""Pruebas locales. El servidor de prueba solo existe durante este test; no es parte de la interfaz."""
import socket, struct, threading, tempfile
from datetime import datetime
from pathlib import Path
from openpyxl import load_workbook
from comunicacion import leer, decode, recv_exact
from configuracion import VARIABLES, NAMES, status
from registro import exportar

def test():
    raw=(2640,712,850,420,544)
    expected=dict(zip(NAMES,[26.4,7.12,850,4.2,544]))
    assert decode(raw)==expected
    assert decode((0x8000,0xffff,0xffff,0xffff,0xffff))==dict.fromkeys(NAMES)
    assert decode((65535,1500,0,0,0))['Temperatura']==-.01
    assert decode((65535,1500,0,0,0))['pH'] is None
    assert status(8.6,VARIABLES['pH'])=='FUERA DE RANGO'
    assert status(6.5,VARIABLES['pH'])=='PRECAUCIÓN'
    assert status(None,VARIABLES['pH'])=='SIN DATOS'
    with socket.socket() as srv:
        srv.bind(('127.0.0.1',0)); srv.listen(); port=srv.getsockname()[1]
        def reply():
            c,_=srv.accept()
            with c:
                data=recv_exact(c,12); tx,proto,l,u,fc,addr,count=struct.unpack('>HHHBBHH',data)
                assert (proto,l,u,fc,addr,count)==(0,6,1,3,0,5)
                response=struct.pack('>HHHBBB5H',tx,0,13,u,3,10,*raw)
                c.sendall(response[:5]); c.sendall(response[5:])
        th=threading.Thread(target=reply); th.start(); assert leer('127.0.0.1',port)==expected; th.join()
    with tempfile.TemporaryDirectory() as td:
        rows=[dict(expected,id=i+1,fecha=datetime.now(),t=i,endpoint='127.0.0.1:502 / ID 1') for i in range(100)]
        for r in rows: r['TDS']=None
        path=Path(td)/'test.xlsx'; exportar(path,rows,VARIABLES); w=load_workbook(path)
        assert w['Lecturas WiFi'].max_row==101 and w['Lecturas WiFi']['J2'].value is None
        assert w['Estadísticas']['C6'].value==0 and w['Estadísticas']['D6'].value is None
        w.close()
    print('OK: trama TCP, decodificación, alarmas y Excel con 100 filas y valores ausentes.')
if __name__=='__main__': test()
