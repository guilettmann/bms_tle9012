"""Compila o bootloader para as duas placas: bin/bms_boot_master.elf e bin/bms_boot_tms.elf.

Uso:  python compila.py      (usa o GCC do STM32CubeIDE e os Drivers do projeto bms_tle9012)
"""
import glob
import os
import subprocess

AQUI = os.path.dirname(os.path.abspath(__file__))
DRV = os.path.normpath(os.path.join(AQUI, '..', 'bms_tle9012', 'Drivers'))
HAL = os.path.join(DRV, 'STM32G4xx_HAL_Driver')
GCC = sorted(glob.glob('C:/ST/STM32CubeIDE_*/STM32CubeIDE/plugins/'
                       'com.st.stm32cube.ide.mcu.externaltools.gnu-tools-for-stm32*/tools/bin'))[-1]
MODULOS = ['', '_cortex', '_rcc', '_rcc_ex', '_gpio', '_fdcan', '_flash', '_flash_ex', '_flash_ramfunc', '_pwr', '_pwr_ex']
INC = [os.path.join(AQUI, 'Core', 'Inc'), os.path.join(HAL, 'Inc'), os.path.join(HAL, 'Inc', 'Legacy'),
       os.path.join(DRV, 'CMSIS', 'Device', 'ST', 'STM32G4xx', 'Include'), os.path.join(DRV, 'CMSIS', 'Include')]
CPU = ['-mcpu=cortex-m4', '-mthumb', '-mfpu=fpv4-sp-d16', '-mfloat-abi=hard']

src = (glob.glob(os.path.join(AQUI, 'Core', 'Src', '*.c')) + glob.glob(os.path.join(AQUI, 'Core', 'Startup', '*.s')) +
       [os.path.join(HAL, 'Src', 'stm32g4xx_hal%s.c' % m) for m in MODULOS])
os.makedirs(os.path.join(AQUI, 'bin'), exist_ok=True)
for nome, placa in (('master', 'BOOT_BOARD_MASTER'), ('tms', 'BOOT_BOARD_TMS')):
    elf = os.path.join(AQUI, 'bin', 'bms_boot_%s.elf' % nome)
    r = subprocess.run([os.path.join(GCC, 'arm-none-eabi-gcc.exe'), *CPU, '-std=gnu11', '-Os', '-g', '-Wall', '-Wextra',
                           '-Wno-unused-parameter', '-ffunction-sections', '-fdata-sections', '-DUSE_HAL_DRIVER',
                           '-DSTM32G491xx', '-DBOOT_BOARD=' + placa, *['-I' + i for i in INC], *src,
                           '-T' + os.path.join(AQUI, 'STM32G491RETX_FLASH.ld'), '-Wl,--gc-sections',
                           '--specs=nano.specs', '--specs=nosys.specs', '-o', elf], capture_output=True, text=True)
    # fora o aviso conhecido da newlib (_close, _read... nao implementadas: o boot nao usa)
    print('\n'.join(l for l in r.stderr.splitlines() if 'arm-none-eabi' not in l and 'newlib' not in l), end='')
    if r.returncode:
        raise SystemExit(r.stderr)
    tam = subprocess.check_output([os.path.join(GCC, 'arm-none-eabi-size.exe'), elf], text=True).splitlines()[-1].split()
    print('%-7s flash %d bytes de 32768, RAM %d bytes' % (nome, int(tam[0]) + int(tam[1]), int(tam[1]) + int(tam[2])))
