# BMS TLE9012

Battery management system for the **AMPERA** Formula SAE electric car (AMP 227).

## What it is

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
