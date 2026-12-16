"""Copia as tabelas de falhas e parametros dos headers do firmware para tabelas.py.

O executavel nao tem os headers do lado, entao usa essa copia. Rodar antes de gerar o
executavel (o construir_exe.py ja roda).
"""
import os
import pprint

import protocolo as P

assert os.path.isdir(P.CFG_DIR), 'headers do firmware nao encontrados em ' + P.CFG_DIR
falhas = P.tabela_falhas()
params = P.tabela_parametros()
forcados = P.tabela_forcada()
assert falhas and params and forcados and all(f[1] for f in falhas), 'tabelas vazias: o formato dos X-macros mudou?'
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tabelas.py'), 'w', encoding='utf-8') as f:
    f.write('"""GERADO por gerar_tabelas.py a partir de cfg_fault.h e cfg_params.h. Nao editar."""\n\n')
    f.write('FALHAS = ' + pprint.pformat(falhas, width=120) + '\n\n')
    f.write('PARAMS = ' + pprint.pformat(params, width=120) + '\n\n')
    f.write('FORCADOS = ' + pprint.pformat(forcados, width=120) + '\n')
print('tabelas.py: %d falhas, %d parametros' % (len(falhas), len(params)))
