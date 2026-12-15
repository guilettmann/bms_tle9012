"""Gera o executavel do Windows: dist/BMS_AMP227.exe (um arquivo so).

Uso:  python construir_exe.py        (precisa de: pip install pyinstaller)
"""
import os
import subprocess
import sys

from PIL import Image

AQUI = os.path.dirname(os.path.abspath(__file__))
os.chdir(AQUI)
subprocess.check_call([sys.executable, 'gerar_tabelas.py'])

# icone: o simbolo do logo (a parte da esquerda), quadrado, em varios tamanhos
logo = Image.open(os.path.join('img', 'logo_ampera.png')).convert('RGBA')
bb = logo.getbbox()
lado = max(bb[3] - bb[1], 1)
ico = Image.new('RGBA', (lado, lado), (0, 0, 0, 0))
ico.paste(logo.crop((bb[0], bb[1], bb[0] + lado, bb[3])), (0, 0))
ico.save(os.path.join('img', 'icone.ico'), sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])

sep = ';'
args = ['--noconfirm', '--clean', '--onefile', '--windowed', '--name', 'BMS_AMP227',
        '--icon', os.path.join('img', 'icone.ico'),
        '--add-data', 'img' + sep + 'img',
        # so o que a interface usa do python-can (o resto puxa dependencias que nao precisamos)
        '--hidden-import', 'can.interfaces.ixxat', '--hidden-import', 'can.interfaces.virtual',
        '--hidden-import', 'can.interfaces.pcan', '--hidden-import', 'can.interfaces.kvaser',
        '--hidden-import', 'can.interfaces.slcan', '--hidden-import', 'tabelas',
        '--exclude-module', 'matplotlib', '--exclude-module', 'tkinter',
        '--exclude-module', 'PyQt5', '--exclude-module', 'PyQt6',
        'bms_gui.py']
if os.path.isdir('fontes') and any(f.lower().endswith(('.otf', '.ttf')) for f in os.listdir('fontes')):
    # so embute a fonte se a licenca da equipe permitir distribuir; senao, deixe fontes/ vazia
    args[args.index('bms_gui.py'):args.index('bms_gui.py')] = ['--add-data', 'fontes' + sep + 'fontes']
subprocess.check_call([sys.executable, '-m', 'PyInstaller', *args])
print('\nPronto:', os.path.join(AQUI, 'dist', 'BMS_AMP227.exe'))
