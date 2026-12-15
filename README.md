# BMS TLE9012

Battery management system for the **AMPERA** Formula SAE electric car (AMP 227).

## What it is

- **Slave board** (`pcb/`): Altium Designer, 4 layers, 105 × 80 mm, 28S. Four
  **TLE9012DQU** cell-supervisor ICs (7 cells each) measure cell voltages and
  temperatures (16 NTCs) and drive external passive balancing (PMOS + one 12 Ω
  resistor per cell group). The four ICs are daisy-chained over capacitively
  isolated **iso UART**, with a transformer at the cable input. Each IC has its
  own floating ground. The cable input has a 4 mm isolation barrier, which
  requires conformal coating. Open `pcb/bms-amp-227.PrjPcb`; the files sent to
  the fab are in `pcb/gerber/`.
- **BMS firmware** (`firmware/bms_tle9012/`): STM32G491 (developed on a
  NUCLEO-G491RE), STM32CubeIDE project. It talks to a daisy chain of
  **TLE9012DQU** cell-supervisor ICs through a **TLE9015DQU** iso UART
  transceiver, and handles protections, passive balancing, SOC, internal
  resistance and open fusible link detection.
- **Bootloader** (`firmware/bms_boot/`): UDS over CAN, built with
  `python compila.py`. Not validated on hardware yet.
- **PC software** (`firmware/bms_gui/`): live monitor, parameters and firmware
  update over CAN.

## License

MIT. See [LICENSE](LICENSE).
