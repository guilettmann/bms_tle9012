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

## Aba Bateria

O modelo da célula (OCV, R0, R1, C1, R2, C2 e capacidade). Clique num componente para mudar o
valor, ou carregue o arquivo do ensaio. Os valores são de **uma célula**; a conversão para o grupo
de 3 em paralelo é automática. Precisa do firmware 2.3.0 ou mais novo.

Arquivos aceitos (`.csv` ou `.txt`, com nome nas colunas, vírgula ou ponto decimal):

| Arquivo | Colunas |
|---|---|
| Curva OCV | `SOC` e `OCV` (V ou mV) |
| Tabela do HPPC | `SOC`, `R0` (ou `Rs`), `R1`, `C1` (ou `tau1`), `R2`, `C2` (ou `tau2`); `T` se tiver mais de uma temperatura |

Resistência em Ω ou em mΩ (nesse caso, com `mohm` no nome da coluna), capacitor em F, tau em s. O
BMS usa um valor só de cada R e C: a média dos pontos de SOC. A curva OCV vai inteira, de 5 em 5 %.

Ordem: carregar, **Enviar ao BMS**, **Salvar na flash** e, com o pack parado há 30 min ou mais,
**Recomeçar SOC**.

## Testar uma proteção (aba Parâmetros)

Valor fora da faixa normal pede confirmação, por exemplo para provocar a sobretensão na inspeção. O
BMS só aceita ir além da faixa para o lado que desarma antes, e só em OV, UV, OT, UT e corrente. O
valor vale até desligar: não vai para a flash. Precisa do firmware 2.4.0 ou mais novo.

Depois do teste: volte o valor e clique em **Reset de falhas travadas**.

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
