import io
f = r"C:\Users\Win 10\Downloads\bms_tle9012\docs\relatorio_estrutura_software_bms.html"
s = io.open(f, encoding="utf-8").read()

sec = """<h3>Layout da slave</h3>
<p>Passei o projeto do Altium para o KiCad 10 (pasta <code>bms-amp-227</code>) e fiz a primeira versão do
posicionamento. A placa tem <strong>155 &times; 65 mm, 4 camadas e 1,6 mm</strong>, com quatro furos M3 nos cantos e
3 mm sem cobre em volta de cada um. As quatro CSCs ficam lado a lado, uma coluna de 32,5 mm para cada, na mesma
ordem do módulo (CSC0 à esquerda).</p>
<table>
<thead><tr><td>Lado</td><td>O que fica, de cima para baixo em cada coluna</td></tr></thead>
<tbody>
  <tr><td>Cima</td><td>Rótulo CSCx e LED; TLE9012 girado 180° (pinos de célula para baixo); fila de C_F e C_FB colados
      nesses pinos; fila de R_F; fila de PMOS; R_BAL em pé, o par de cada grupo na coluna do seu PMOS, com o NTC de
      placa entre as duas fileiras; conectores de tensão e de NTC na borda de baixo</td></tr>
  <tr><td>Baixo</td><td>Filtros dos NTCs (um canal por coluna) e pull-downs à direita do CI; iso UART (uma linha por
      coluna: 39 Ω, 220 pF, 1 nF) e desacoplamento de VDDC, VREGOUT e VS à esquerda; filtros de VS e U12P logo
      abaixo; R_B embaixo de cada PMOS. Embaixo do pad exposto e dos R_BAL não vai componente: esse cobre é para o
      calor</td></tr>
</tbody>
</table>
<p>A ordem segue o caminho do sinal: conector &rarr; R_BAL e PMOS &rarr; R_F &rarr; C_F &rarr; pino. Os R_BAL ficam
longe do CI e o dreno de cada PMOS desce reto para o seu par. A entrada da iso UART (J6 e o transformador) fica na
borda esquerda e a saída (J7) na direita. Os designadores ficam na camada de montagem (Fab) e a serigrafia leva só
rótulos: CSC0 a CSC3, IN, OUT e o conteúdo de cada conector.</p>
<p>As regras de projeto estão no arquivo <code>bms-amp-227.kicad_dru</code>:</p>
<table>
<thead><tr><td>Regra</td><td>Valor</td><td>Por quê</td></tr></thead>
<tbody>
  <tr><td>Entre pinos do TLE9012</td><td>0,2 mm</td><td>Passo de 0,5 mm do CI</td></tr>
  <tr><td>Entre CSCs não vizinhas</td><td>0,6 mm</td><td>Até 88,2 V entre elas; IPC-2221B, Tab. 6-1, B2, 31 a 100 V
      (valor de memória, a conferir na norma)</td></tr>
  <tr><td>Lado do cabo da iso UART (WIRE_IN) até o resto</td><td>4,0 mm de isolamento e de creepage</td><td>Barreira
      galvânica, abaixo</td></tr>
  <tr><td>Trilhas de balanceamento (tomadas e dreno)</td><td>mínimo 0,4 mm</td><td>~0,44 A</td></tr>
</tbody>
</table>

<div class="decisao">
  <div class="rot">Decisão</div>
  <div class="peca">Barreira galvânica de 4,0 mm e verniz na slave</div>
  <p>O transformador separa o lado do cabo, que fica no potencial do módulo vizinho, do resto da placa. Marquei essa
  separação na serigrafia (linha tracejada, cota e o texto "BARREIRA GALV. &ge; 4,0 mm (EV.7.5.7)") e criei uma área
  de regra em todas as camadas de cobre, onde não passa trilha, via nem plano.</p>
  <p>A tabela da EV.7.5.7 é para TS e GLV na mesma placa <span class="cit">[FSAE, EV.7.5.7, p. 104]</span>; aqui os dois
  lados são TS, de módulos diferentes. Usei a linha mais exigente, de 300 a 600 V, porque numa falha de isolação o cabo
  pode chegar à tensão do pack. Ela pede 20 mm de creepage sem verniz e 4,0 mm com verniz. O próprio transformador
  deixa 13,7 mm entre os pads dos dois lados <span class="cit">[TRAFO, folha 3]</span>, então os 20 mm não cabem:
  <strong>a slave leva verniz isolante</strong>, e com ele valem os 4,0 mm.</p>
</div>

"""
anchor = "<h3>Fusíveis de sensoriamento</h3>"
assert anchor in s
s = s.replace(anchor, sec + anchor, 1)

i = s.index('<tr><td class="id">D44</td>')
j = s.index("</tr>", i) + 5
s = (s[:j]
     + '\n  <tr><td class="id">D45</td><td>Layout da slave no KiCad 10: 155 &times; 65 mm, 4 camadas, 1,6 mm; uma coluna por CSC; potência (CI, PMOS, R_BAL em pé, NTC de placa) em cima e passivos pequenos embaixo; nada sob o pad exposto e sob os R_BAL</td>'
       '<td>Caminho do sinal em linha reta e calor longe do CI; peças nos dois lados para caber na placa</td><td>nov/2026</td></tr>'
     + '\n  <tr><td class="id">D46</td><td>Barreira galvânica de 4,0 mm no lado do cabo do transformador, marcada na serigrafia e como área de regra; slave com verniz isolante</td>'
       '<td>EV.7.5.7, 300 a 600 V: 4,0 mm com verniz; sem verniz seriam 20 mm e o transformador só tem 13,7 mm <span class="cit">[FSAE, EV.7.5.7, p. 104; TRAFO, folha 3]</span></td><td>nov/2026</td></tr>'
     + s[j:])
io.open(f, "w", encoding="utf-8", newline="\n").write(s)
print("ok")
