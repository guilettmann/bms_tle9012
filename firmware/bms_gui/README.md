# Interface do BMS AMP 227

Mostra ao vivo, pela CAN, tudo que o BMS manda: células, temperaturas, balanceamento,
falhas, histórico. Também lê, altera e salva os parâmetros e envia os comandos.

## Executável (para quem só quer usar)

Baixe `BMS_AMP227.exe` e abra: não precisa instalar Python. Para usar a Ixxat, o
computador precisa do driver VCI 4 da HMS/Ixxat.

Para gerar o executável de novo (depois de mudar a interface ou o firmware):

```
pip install pyinstaller
python construir_exe.py
```

Sai em `dist/BMS_AMP227.exe` (~70 MB, um arquivo só). O script atualiza antes a cópia das
tabelas de falhas e parâmetros (`tabelas.py`) a partir dos headers do firmware.

## Rodar pelo Python (para quem vai mexer no código)

```
pip install -r requirements.txt
python bms_gui.py
```

`python bms_gui.py --sim` abre já ligada a um BMS simulado (não precisa de placa).

## Ixxat

Instale o driver **VCI 4** da HMS/Ixxat. Na interface escolha **Ixxat**, canal `0`,
500000 bit/s e clique em Conectar. Ligue na **CAN2** do BMS (a CAN1 é a do carro; as
duas levam a mesma telemetria).

## Fonte

A identidade da AMPERA usa **Gotham**. Coloque os arquivos `.otf`/`.ttf` dela na pasta
`fontes/` (no executável, uma pasta `fontes/` do lado do `.exe`); sem eles a interface usa
Segoe UI. A fonte é paga: não vai no repositório, e só embuta no executável se a licença
da equipe permitir distribuir.

## Acompanha o firmware

As tabelas de falhas e de parâmetros são lidas dos próprios headers do firmware
(`bms_tle9012/Core/Inc/config/cfg_fault.h` e `cfg_params.h`). Incluiu uma falha ou um
parâmetro no firmware? A interface já mostra. Só a descrição em português dos
parâmetros fica em `protocolo.py` (`DESC_PARAM`).
