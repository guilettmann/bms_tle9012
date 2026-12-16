"""BMS falso: manda os mesmos quadros que o firmware, num barramento virtual do python-can.

Serve para testar a interface sem placa. Tensao das celulas com ruido e uma celula mais baixa,
corrente variando, um NTC de placa esquentando com o balanceamento, e responde aos comandos
(reset de falha, balanceamento, parametros).
"""
import math
import random
import struct
import threading
import time

import can

import protocolo as P


class SimuladorBMS(threading.Thread):
    def __init__(self, canal='bms_sim', nos=20, cel_por_no=7, temp_por_no=5):
        super().__init__(daemon=True)
        self.bus = can.Bus(interface='virtual', channel=canal, receive_own_messages=False)
        self.nos, self.cpn, self.tpn = nos, cel_por_no, temp_por_no
        self.parar = threading.Event()
        n = nos * cel_por_no
        rnd = random.Random(7)
        self.offset = [rnd.gauss(0, 0.004) for _ in range(n)]
        self.offset[37] -= 0.025                          # uma celula mais fraca
        self.bal_hab = True
        self.travada = 0
        self.vida = 0
        self.params = {p[0]: 0 for p in P.PARAMS}
        self.id = {p[1]: p[0] for p in P.PARAMS}
        defaults = {'cell_ov_mv': 4190, 'cell_uv_mv': 2550, 'cell_hyst_mv': 200, 'delta_warn_mv': 100,
                    'cell_ot_dc': 550, 'cell_ot_clear_dc': 500, 'cell_ut_dc': -200, 'cell_ut_clear_dc': -150,
                    'board_derate_start_dc': 750, 'board_derate_stop_dc': 900, 'board_cut_dc': 950,
                    'board_resume_dc': 850, 'bal_enable': 1, 'bal_start_mv': 10, 'bal_stop_mv': 5,
                    'bal_min_cell_mv': 3500, 'bal_budget_mw': 3400, 'bal_max_groups': 7,
                    'cur_dis_max_a': 105, 'cur_chg_max_a': 25, 'soc_cap_mah': 8100, 'soc_r0_uohm': 5770, 'link_pct': 125,
                    'soc_r1_uohm': 3100, 'soc_tau1_ds': 180, 'soc_r2_uohm': 3400, 'soc_tau2_ds': 3000}
        defaults.update(zip(['ocv_%03d_mv' % s for s in range(0, 101, 5)],
                            (2540, 3183, 3324, 3426, 3488, 3531, 3572, 3615, 3653, 3689, 3725, 3783, 3834, 3878, 3919,
                             3968, 4025, 4065, 4084, 4105, 4172)))
        self.ids_ocv = [p[0] for p in P.PARAMS if p[1].startswith('ocv_')]
        for p in P.PARAMS:
            self.params[p[0]] = defaults.get(p[1], 0)
        self.defaults = dict(self.params)

    def envia(self, can_id, d):
        try:
            self.bus.send(can.Message(arbitration_id=can_id, data=bytes(d), is_extended_id=False))
        except can.CanError:
            pass

    def run(self):
        t0 = time.time()
        prox = {k: 0.0 for k in ('status', 'pack', 'temp', 'faults', 'bal', 'cur', 'ver', 'mux')}
        fc = ft = fb = 0
        n = self.nos * self.cpn
        nt = self.nos * self.tpn
        while not self.parar.is_set():
            t = time.time() - t0
            # comandos
            while True:
                m = self.bus.recv(timeout=0)
                if m is None:
                    break
                if m.arbitration_id == P.ID_CMD and m.dlc:
                    self.comando(bytes(m.data))
            # modelo
            i_a = 40 * math.sin(t / 8) + 15 * math.sin(t / 1.3)          # + = descarga
            base = 3.80 - 0.0004 * t - 0.0015 * i_a / 10
            cel = [base + self.offset[k] + random.gauss(0, 0.0015) for k in range(n)]
            vmin = min(cel)
            bal = {}
            if self.bal_hab:            # como o firmware: acima de min + bal_start, limitado pelo orcamento por CSC
                inicio = self.params.get(0x21, 10) / 1000.0
                max_g = max(0, int(self.params.get(0x24, 2000) / 1670))      # ~0,44 A x 3,8 V por grupo
                for no in range(self.nos):
                    cand = sorted(((cel[no * self.cpn + k], k) for k in range(self.cpn) if cel[no * self.cpn + k] - vmin > inicio), reverse=True)
                    bal[no] = sum(1 << k for _, k in cand[:max_g])
            gbal = sum(bin(v).count('1') for v in bal.values())
            temps = []
            for no in range(self.nos):
                for z in range(self.tpn):
                    if z == 0:
                        v = 30 + 1.5 * bin(bal.get(no, 0)).count('1') + random.gauss(0, 0.2)
                    else:
                        v = 26 + 4 * math.sin(t / 30 + no) + 0.5 * z + random.gauss(0, 0.15)
                    temps.append(v)
            temps[7] = None                                               # um NTC sem leitura
            tc = [v for g, v in enumerate(temps) if v is not None and g % self.tpn != 0]
            tp = [v for g, v in enumerate(temps) if v is not None and g % self.tpn == 0]
            delta = [f[0] for f in P.FALHAS].index('CELL_DELTA')
            ativas = 1 << delta if max(cel) - vmin > 0.1 else 0              # CELL_DELTA (aviso)
            nomes = [f[0] for f in P.FALHAS]                                 # OV, UV e descarga travam, como no BMS
            lim = {n: self.params[i] for n, i in self.id.items()}
            trip = [n for n, c in (('CELL_OV', max(cel) * 1000 >= lim['cell_ov_mv']), ('CELL_UV', vmin * 1000 <= lim['cell_uv_mv']),
                                   ('PACK_OVERCURRENT', i_a > lim['cur_dis_max_a'])) if c]
            for n_ in trip:
                ativas |= 1 << nomes.index(n_)
                self.travada |= 1 << nomes.index(n_)
            agora = time.time()
            # quadros, nos mesmos periodos do firmware
            if agora >= prox['status']:
                prox['status'] = agora + 0.1
                f = 0x08 | 0x10 | (0x04 if gbal else 0) | (0x40 if self.bal_hab else 0) | (0x02 if self.travada else 0x80)
                self.vida = (self.vida + 1) & 0xFF
                top = nomes.index(trip[0]) if trip else delta if ativas else 0xFF
                self.envia(P.ID_STATUS, struct.pack('<BBBBBBH', f, top, 0, 0, 2, self.vida, bin(ativas).count('1')))
            if agora >= prox['pack']:
                prox['pack'] = agora + 0.1
                kmin, kmax = cel.index(vmin), cel.index(max(cel))
                self.envia(P.ID_PACK, struct.pack('<HHHBB', int(sum(cel) * 10), int(vmin * 1000), int(max(cel) * 1000),
                                                  min(kmin, 255), min(kmax, 255)))
            if agora >= prox['temp']:
                prox['temp'] = agora + 0.5
                self.envia(P.ID_TEMP, struct.pack('<hhhBB', int(max(tc) * 10), int(min(tc) * 10), int(max(tp) * 10), 0, min(len(tc), 255)))
            if agora >= prox['faults']:
                prox['faults'] = agora + 0.5
                self.envia(P.ID_FAULTS, struct.pack('<II', ativas, self.travada))
                for no in range(self.nos):                                   # 0x612 (novo)
                    self.envia(P.ID_BALMASK, struct.pack('<BHBBBBB', no, bal.get(no, 0), 0, 0, 0, 0, 0)[:8])
            if agora >= prox['bal']:
                prox['bal'] = agora + 0.5
                self.envia(P.ID_BALANCE, struct.pack('<BBHHH', gbal, 8 if gbal else 0, int(vmin * 1000), int(gbal * 0.44 * 3.8 * 10), 0))
            if agora >= prox['cur']:
                prox['cur'] = agora + 0.1
                self.envia(P.ID_CURRENT, struct.pack('<hhHBB', int(i_a * 10), int((i_a + random.gauss(0, 2)) * 10),
                                                     int(2500 + i_a * 6.67), 3, 0))
                soc = max(0.0, 80 - t / 30)
                self.envia(P.ID_SOC, struct.pack('<HHHBB', int(soc * 10) - 22, int(soc * 10), int(soc * 10) + 8, 3, 3))
                self.envia(P.ID_RINT, struct.pack('<HHBHB', 6050, 7020, 17, 306, 37))
                self.envia(P.ID_LINK, struct.pack('<HBBBBBB', 116, 17, 125, 0, 0, 0, 0))
            if agora >= prox['ver']:
                prox['ver'] = agora + 1.0
                self.envia(P.ID_VERSION, bytes([2, 4, 0, 2, self.nos, self.cpn, self.tpn, 0]))
            if agora >= prox['mux']:
                prox['mux'] = agora + 0.02
                self.envia(P.ID_CELLR, [fc] + [x for j in range(3) for x in struct.pack('<H', 7020 if 3 * fc + j == 17 else 6050 + 90 * ((7 * (3 * fc + j)) % 9 - 4))])
                for k in range(4):
                    if k % 2 == 0:
                        d = [fc]
                        for j in range(3):
                            g = 3 * fc + j
                            d += list(struct.pack('<H', int(cel[g] * 1000) if g < n else 0))
                        self.envia(P.ID_CELLS, d)
                        fc = (fc + 1) % ((n + 2) // 3)
                    else:
                        d = [ft]
                        for j in range(3):
                            g = 3 * ft + j
                            v = temps[g] if g < nt else None
                            d += list(struct.pack('<h', P.INVALIDO if v is None else int(v * 10)))
                        self.envia(P.ID_TEMPS, d)
                        ft = (ft + 1) % ((nt + 2) // 3)
            time.sleep(0.005)
        self.bus.shutdown()

    def comando(self, d):
        ack = bytearray(8)
        ack[0] = d[0]
        r = 0
        if d[0] == P.CMD_FAULT_RESET:
            self.travada = 0
        elif d[0] == P.CMD_BAL_ENABLE:
            self.bal_hab = bool(d[1])
        elif d[0] == P.CMD_PARAM_GET:
            if d[1] in self.params:
                ack[2] = d[1]
                ack[3:7] = struct.pack('<i', self.params[d[1]])
            else:
                r = 1
        elif d[0] in (P.CMD_PARAM_SET, P.CMD_PARAM_FORCE):
            v = struct.unpack_from('<i', d, 2)[0]
            lim = ({p[0]: (p[4], p[5]) for p in P.PARAMS} if d[0] == P.CMD_PARAM_SET else P.FORCADOS).get(d[1])
            novo = {**self.params, d[1]: v}
            curva = [novo[i] for i in self.ids_ocv]        # igual ao BMS: a curva tem de ser crescente
            if lim and lim[0] <= v <= lim[1] and all(a < b for a, b in zip(curva, curva[1:])) and P.regra_quebrada(novo) is None:
                self.params = novo
            else:
                r = 1
        elif d[0] == P.CMD_PARAM_SAVE:                         # fora da faixa normal nao vai para a flash
            r = int(any(not p[4] <= self.params[p[0]] <= p[5] for p in P.PARAMS))
        elif d[0] == P.CMD_PARAM_DEFAULTS:
            self.params = dict(self.defaults)
        elif d[0] in (P.CMD_CURRENT_ZERO, P.CMD_SOC_RESTART):
            pass
        else:
            r = 0xFF
        ack[1] = r
        self.envia(P.ID_ACK, ack)
