"""Cliente Modbus TCP de solo lectura (FC03); sin dependencias externas."""
import socket
import struct
import secrets
from configuracion import NAMES


def decode(registers):
    if len(registers) != 5:
        raise ValueError('Se esperan cinco registros')
    values = []
    for i, raw in enumerate(registers):
        if not 0 <= raw <= 65535:
            raise ValueError('Registro fuera de rango')
        if raw == (0x8000 if i == 0 else 0xffff):
            values.append(None)
        elif i == 0:
            values.append((raw - 65536 if raw >= 32768 else raw) / 100)
        else:
            values.append(raw / 100 if i in (1, 3) else raw)
    if values[1] is not None and not 0 <= values[1] <= 14:
        values[1] = None
    return dict(zip(NAMES, values))


def recv_exact(sock, n):
    data = bytearray()
    while len(data) < n:
        chunk = sock.recv(n - len(data))
        if not chunk:
            raise ConnectionError('El ESP32 cerró la conexión')
        data.extend(chunk)
    return bytes(data)


def leer(host, port=502, unit=1, timeout=2):
    tx = secrets.randbelow(65536)
    request = struct.pack('>HHHBBHH', tx, 0, 6, unit, 3, 0, 5)
    with socket.create_connection((host, port), timeout=timeout) as sock:
        sock.settimeout(timeout)
        sock.sendall(request)
        tid, proto, length, uid = struct.unpack('>HHHB', recv_exact(sock, 7))
        if tid != tx or proto != 0 or uid != unit or not 2 <= length <= 254:
            raise ValueError('Cabecera Modbus inválida (comprueba Unit ID)')
        pdu = recv_exact(sock, length - 1)
        if pdu[0] == 0x83 and len(pdu) == 2:
            raise ValueError(f'Excepción Modbus 0x{pdu[1]:02X}')
        if len(pdu) != 12 or pdu[:2] != b'\x03\x0a':
            raise ValueError('Respuesta Modbus incorrecta: se requieren registros 0–4')
        return decode(struct.unpack('>5H', pdu[2:]))
