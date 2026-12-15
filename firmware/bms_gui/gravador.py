"""Gravacao do firmware do BMS pela CAN: UDS (ISO 14229) sobre ISO-TP (ISO 15765-2).

Usado pela aba "Gravar firmware" da interface e tambem direto no terminal:
    python gravador.py firmware.elf [--canal 0] [--interface ixxat] [--bitrate 500000]

O outro lado e o bootloader em firmware/bms_boot; os enderecos e codigos abaixo sao os de
bms_boot/Core/Inc/boot_map.h.
"""
import queue
import struct
import time
import zlib

ID_REQ, ID_RESP = 0x7E0, 0x7E8
APP_ADDR, APP_MAX = 0x08008000, 0x73800
INFO_OFFSET, INFO_MAGIC = 0x200, 0x41534D42
PLACAS = {0x4D415354: 'MASTER AMP227', 0x544D5331: 'PLACA TMS'}
MODOS = {0: 'VEICULO', 1: 'BANCADA', 2: 'SIMULACAO'}

NRC = {0x11: 'serviço não suportado', 0x12: 'subfunção não suportada', 0x13: 'tamanho errado', 0x22: 'condições não atendidas',
       0x24: 'fora de sequência', 0x31: 'valor fora da faixa', 0x33: 'acesso negado', 0x35: 'chave errada',
       0x72: 'falha ao gravar a flash', 0x73: 'bloco fora de ordem', 0x7F: 'não vale nesta sessão'}


class Erro(Exception):
    pass


class SemResposta(Erro):
    pass


class Negado(Erro):
    def __init__(self, sid, codigo):
        super().__init__('O BMS recusou o serviço 0x%02X: %s (0x%02X)' % (sid, NRC.get(codigo, 'motivo desconhecido'), codigo))
        self.codigo = codigo


# =====================================================================================================
# Arquivo do firmware
# =====================================================================================================
class Firmware:
    """Le um .elf (o que o CubeIDE gera) ou .bin e confere se serve para o bootloader."""

    def __init__(self, caminho):
        with open(caminho, 'rb') as f:
            bruto = f.read()
        self.dados = self._elf(bruto) if bruto[:4] == b'\x7fELF' else bruto
        self.dados += b'\xff' * (-len(self.dados) % 8)            # a flash grava de 8 em 8 bytes
        if len(self.dados) > APP_MAX:
            raise Erro('Firmware grande demais: %d bytes, cabem %d.' % (len(self.dados), APP_MAX))
        if len(self.dados) < INFO_OFFSET + 16:
            raise Erro('Este arquivo é pequeno demais para ser um firmware do BMS.')
        sp, pc = struct.unpack_from('<II', self.dados)
        magic, self.placa_id, ma, mi, pa, modo = struct.unpack_from('<IIBBBB', self.dados, INFO_OFFSET)
        if magic != INFO_MAGIC or not 0x20000000 < sp <= 0x2001C000 or not APP_ADDR < pc < APP_ADDR + APP_MAX:
            raise Erro('Este arquivo não é um firmware do BMS feito para o bootloader.')
        self.placa = PLACAS.get(self.placa_id, '0x%08X' % self.placa_id)
        self.versao = '%d.%d.%d' % (ma, mi, pa)
        self.modo = MODOS.get(modo, '?')
        self.crc = zlib.crc32(self.dados)

    @staticmethod
    def _elf(b):
        if b[4:6] != b'\x01\x01' or struct.unpack_from('<H', b, 18)[0] != 40:
            raise Erro('Este .elf não é de um micro ARM de 32 bits.')
        phoff, = struct.unpack_from('<I', b, 28)
        phsize, phnum = struct.unpack_from('<HH', b, 42)
        partes = []
        for k in range(phnum):
            tipo, off, _, paddr, filesz = struct.unpack_from('<IIIII', b, phoff + k * phsize)
            if tipo == 1 and filesz:
                # o linker pode incluir o cabecalho do .elf no primeiro segmento: cortar o que vem antes da flash do app
                partes.append((paddr, b[off:off + filesz]))
        if not partes:
            raise Erro('Este .elf está vazio.')
        ini = min(p for p, _ in partes)
        if ini != APP_ADDR:
            raise Erro('Este firmware foi compilado para 0x%08X, e o bootloader espera 0x%08X.\n'
                       'Use um firmware montado para o bootloader.' % (ini, APP_ADDR))
        fim = max(p + len(d) for p, d in partes)
        if fim > APP_ADDR + APP_MAX:
            raise Erro('O firmware passa do espaço reservado para ele.')
        img = bytearray(b'\xff' * (fim - ini))
        for p, d in partes:
            img[p - ini:p - ini + len(d)] = d
        return bytes(img)


# =====================================================================================================
# ISO-TP e UDS
# =====================================================================================================
class Uds:
    """enviar(bytes de 8) manda um quadro em ID_REQ; rx e a fila com os quadros recebidos em ID_RESP."""

    def __init__(self, enviar, rx):
        self.enviar, self.rx = enviar, rx

    def limpa(self):
        while True:
            try:
                self.rx.get_nowait()
            except queue.Empty:
                return

    def _quadro(self, fim):
        try:
            return self.rx.get(timeout=max(0.0, fim - time.perf_counter()))
        except queue.Empty:
            raise SemResposta('O BMS parou de responder.') from None

    def _manda(self, m):
        if len(m) <= 7:
            self.enviar((bytes([len(m)]) + m).ljust(8, b'\xcc'))
            return
        self.enviar(bytes([0x10 | len(m) >> 8, len(m) & 0xFF]) + m[:6])
        off, sn = 6, 1
        while off < len(m):
            fim = time.perf_counter() + 1.0
            while True:
                fc = self._quadro(fim)
                if fc[0] >> 4 == 3:
                    if fc[0] & 15 == 0:
                        break
                    if fc[0] & 15 == 2:
                        raise Erro('A mensagem não cabe no BMS.')
                    fim = time.perf_counter() + 1.0
            bloco, st = fc[1] or 1 << 30, (fc[2] if fc[2] <= 127 else 1) / 1000.0
            while off < len(m) and bloco:
                self.enviar((bytes([0x20 | sn]) + m[off:off + 7]).ljust(8, b'\xcc'))
                off, sn, bloco = off + 7, (sn + 1) & 15, bloco - 1
                if st:
                    time.sleep(st)

    def _recebe(self, prazo):
        fim = time.perf_counter() + prazo
        while True:
            q = self._quadro(fim)
            if q[0] >> 4 == 0 and 0 < q[0] & 15 < len(q):
                return bytes(q[1:1 + (q[0] & 15)])
            if q[0] >> 4 == 1:
                tam, m, sn = (q[0] & 15) << 8 | q[1], bytes(q[2:]), 1
                self.enviar(b'\x30\x00\x00'.ljust(8, b'\xcc'))
                while len(m) < tam:
                    q = self._quadro(time.perf_counter() + 1.0)
                    if q[0] != 0x20 | sn:
                        raise SemResposta('Perdeu um quadro da resposta.')
                    m, sn = m + bytes(q[1:]), (sn + 1) & 15
                return m[:tam]

    def pede(self, m, prazo=0.5):
        m = bytes(m)
        self.limpa()
        self._manda(m)
        while True:
            r = self._recebe(prazo)
            if r[0] == 0x7F and len(r) >= 3 and r[1] == m[0]:
                if r[2] == 0x78:                # "pendente": o BMS ganhou mais 5 s
                    prazo = 5.0
                    continue
                raise Negado(m[0], r[2])
            if r[0] == m[0] + 0x40 and (m[0] not in (0x10, 0x11, 0x22, 0x27, 0x31, 0x36) or r[1] == m[1]):
                return r


def chave(semente):
    """Igual a key_from_seed() do bms_boot."""
    s = semente ^ 0x414D5032
    s = (s << 7 | s >> 25) & 0xFFFFFFFF
    return (s * 0x9E3779B1 + 227) & 0xFFFFFFFF


# =====================================================================================================
# A gravacao
# =====================================================================================================
def _entra(u, diz, espera):
    """Leva o BMS para o bootloader, com o firmware rodando ou, se ele nao responder, pelo religar."""
    try:
        u.pede([0x10, 0x02])
        return
    except Negado as e:
        if e.codigo == 0x22:
            raise Erro('O BMS recusou parar agora: tem corrente passando no pack, ou ele foi gravado sem o bootloader.') from None
        raise
    except SemResposta:
        pass
    diz('O firmware não respondeu. DESLIGUE E LIGUE a placa agora (esperando %d s)...' % espera)
    fim = time.time() + espera
    while time.time() < fim:
        try:
            u.enviar(bytes([2, 0x10, 0x02]).ljust(8, b'\xcc'))
        except Exception:
            time.sleep(0.05)                    # fila cheia: placa desligada, ninguem confirma
        try:
            if u.rx.get(timeout=0.01)[1:3] == b'\x50\x02':
                break
        except queue.Empty:
            pass
    else:
        raise Erro('O bootloader não respondeu. Confira a ligação e se ele já foi gravado nesta placa pelo ST-Link.')
    # os 10 02 que ficaram na fila ainda vao chegar: esperar o barramento calar
    while True:
        try:
            u.rx.get(timeout=0.3)
        except queue.Empty:
            return


def grava(u, fw, diz=print, progresso=lambda f: None, espera=30):
    """Grava o Firmware fw. Levanta Erro com um texto pronto para mostrar. Interromper no meio nao estraga a
    placa: ela fica no bootloader esperando outra gravacao."""
    t0 = time.time()
    diz('Pedindo ao BMS para entrar em gravação...')
    _entra(u, diz, espera)

    try:
        boot = u.pede([0x22, 0xF1, 0x80])[3:].decode('ascii', 'replace')
        placa = u.pede([0x22, 0xF1, 0x91])[3:].decode('ascii', 'replace')
    except Negado:
        raise Erro('Quem respondeu não foi o bootloader do BMS.') from None
    diz('Bootloader %s, placa %s' % (boot, placa))
    if placa != fw.placa:
        u.pede([0x11, 0x01])
        raise Erro('O arquivo é para "%s", mas a placa ligada é "%s". Nada foi apagado.' % (fw.placa, placa))

    semente = int.from_bytes(u.pede([0x27, 0x01])[2:6], 'big')
    if semente:
        u.pede(bytes([0x27, 0x02]) + chave(semente).to_bytes(4, 'big'))

    n = len(fw.dados)
    area = bytes([0x44]) + struct.pack('>II', APP_ADDR, n)
    diz('Apagando %d KB...' % ((n + 1023) // 1024))
    u.pede(bytes([0x31, 0x01, 0xFF, 0x00]) + area)
    r = u.pede(bytes([0x34, 0x00]) + area)
    bloco = int.from_bytes(r[2:2 + (r[1] >> 4)], 'big') - 2

    diz('Gravando a versão %s...' % fw.versao)
    for k, off in enumerate(range(0, n, bloco)):
        m = bytes([0x36, (k + 1) & 0xFF]) + fw.dados[off:off + bloco]
        for tentativa in range(4):
            try:
                u.pede(m, prazo=1.5)
                break
            except SemResposta:                 # quadro perdido: repetir o bloco e seguro
                if tentativa == 3:
                    raise
                diz('Repetindo o bloco %d...' % (k + 1))
                time.sleep(1.1)                 # o BMS descarta a mensagem incompleta em 1 s
        progresso(min(1.0, (off + bloco) / n))
    u.pede([0x37])

    diz('Conferindo o CRC...')
    r = u.pede(bytes([0x31, 0x01, 0xFF, 0x01]) + struct.pack('>II', fw.crc, n), prazo=2.0)
    if r[4] != 0:
        raise Erro('O CRC não bateu: a placa ficou no bootloader. Grave de novo.')
    u.pede([0x11, 0x01])
    diz('Gravado e conferido em %.1f s. Reiniciando o BMS...' % (time.time() - t0))


def main():
    import argparse
    import threading
    import can
    ap = argparse.ArgumentParser(description='Grava o firmware do BMS pela CAN')
    ap.add_argument('arquivo')
    ap.add_argument('--interface', default='ixxat')
    ap.add_argument('--canal', default='0')
    ap.add_argument('--bitrate', type=int, default=500000)
    a = ap.parse_args()
    try:
        fw = Firmware(a.arquivo)
    except (OSError, Erro) as e:
        raise SystemExit('ERRO: %s' % e)
    print('Arquivo: versão %s, modo %s, placa %s, %d bytes' % (fw.versao, fw.modo, fw.placa, len(fw.dados)))
    rx, versao, parar = queue.Queue(), [None], threading.Event()
    with can.Bus(interface=a.interface, channel=int(a.canal) if a.canal.isdigit() else a.canal, bitrate=a.bitrate) as bus:
        def le():
            while not parar.is_set():
                try:
                    m = bus.recv(0.05)
                except Exception:               # erro de linha (placa reiniciando): segue lendo
                    continue
                if m is None or m.is_error_frame or m.is_extended_id:
                    continue
                if m.arbitration_id == ID_RESP and len(m.data) == 8:
                    rx.put(bytes(m.data))
                elif m.arbitration_id == 0x6FE:
                    versao[0] = '%d.%d.%d' % tuple(m.data[:3])
        t = threading.Thread(target=le, daemon=True)
        t.start()
        u = Uds(lambda d: bus.send(can.Message(arbitration_id=ID_REQ, data=d, is_extended_id=False), timeout=1.0), rx)
        ult = [-1]

        def prog(f):
            if int(f * 10) != ult[0]:
                ult[0] = int(f * 10)
                print('  %3d %%' % (f * 100))
        try:
            grava(u, fw, progresso=prog)
            versao[0] = None
            fim = time.time() + 5
            while versao[0] is None and time.time() < fim:
                time.sleep(0.05)
            print('BMS no ar com a versão %s' % versao[0] if versao[0] else 'ERRO: gravou, mas o firmware não voltou a falar.')
        except (Erro, can.CanError) as e:
            raise SystemExit('ERRO: %s' % e)
        finally:
            parar.set()
            t.join(1)


if __name__ == '__main__':
    main()
