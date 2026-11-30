import io
f = r"C:\Users\Win 10\Downloads\bms_tle9012\docs\relatorio_estrutura_software_bms.html"
s = io.open(f, encoding="utf-8").read()


def rep(a, b):
    global s
    assert a in s, a[:80]
    s = s.replace(a, b, 1)


rep("(TAP07, TAP14, TAP21)", "(T07, T14, T21)")

rep("""cada
módulo tem o seu chicote, separado dos outros.</p>
""", """cada
módulo tem o seu chicote, separado dos outros.</p>

<p>Os fusíveis ficam numa placa separada, presa junto ao barramento. Os 29 fios chegam do barramento por parafuso e
são soldados na placa (pads de 2,54 mm); antes do fusível o net se chama CEL00 a CEL28 (sem proteção) e depois,
T00 a T28, o mesmo nome da slave. Cada coluna tem o pad de entrada, o fusível e o pad de saída, num passo de 5,08 mm,
e a placa toda cabe em 155 &times; 67 mm. Vizinhos diferem de um grupo (até 4,2 V), então a tabela de espaçamento
da EV.7.5.7 não se aplica (ela é para TS e GLV na mesma placa) <span class="cit">[FSAE, EV.7.5.7, p. 104]</span>;
mesmo assim a placa leva verniz, e com verniz até 50 V a tabela pede 1,0 mm, que os vãos atendem. Placa e fios
ficam a 30 mm de qualquer parte GLV no container, ou separados por barreira isolante
<span class="cit">[FSAE, EV.7.5.5, p. 103]</span>.</p>

<h3>Conectores da slave</h3>
<p>Uso Micro-Fit 3.0 em todos, com um tamanho diferente para cada função. Assim nenhum plugue encaixa no lugar de
outro: um plugue de tensão no conector de NTC poria tensão de célula nas entradas TMP do CI.</p>
<table>
<thead><tr><td>Conector</td><td>Tamanho</td><td>Sinais</td></tr></thead>
<tbody>
  <tr><td>Tensão A</td><td>2x9</td><td>T00 a T14 em sequência (CSC0 e CSC1); pinos 10 a 12 vazios</td></tr>
  <tr><td>Tensão B</td><td>2x7</td><td>T15 a T28 em sequência (CSC2 e CSC3)</td></tr>
  <tr><td>NTC A</td><td>2x8</td><td>NTC1 a NTC8 nos pinos 1 a 8; retornos na frente de cada um: T00 (CSC0) nos pinos 13 a 16 e T07 (CSC1) nos pinos 9 a 12</td></tr>
  <tr><td>NTC B</td><td>2x8</td><td>NTC9 a NTC16; retornos em T14 (CSC2) e T21 (CSC3), na mesma ordem</td></tr>
</tbody>
</table>
<p>Na numeração do Micro-Fit, o pino 1 fica na frente do último, então cada NTC tem o retorno no pino da frente e
os dois fios do termistor ficam lado a lado no plugue. Nos conectores de tensão, pinos frente a frente diferem de 9
grupos no 2x9 (~38 V) e de 7 no 2x7 (~29 V); o chicote em sequência é mais fácil de montar.</p>
<div class="aviso">
  <div class="rot">Ordem de montagem</div>
  <p>O T14, GND da CSC2, está só no conector A, e as outras tomadas da CSC2 estão no B. Com o B ligado e o A solto, a
  CSC2 fica com as células ligadas e o GND aberto. Por isso: <strong>ligar o A antes do B, e desligar o B antes do
  A</strong>.</p>
</div>
""")

i = s.index('<tr><td class="id">D41</td>')
j = s.index("</tr>", i) + 5
s = (s[:j] + '\n  <tr><td class="id">D42</td><td>Conectores Micro-Fit 3.0 na slave: tensão em 2x9 (T00&ndash;T14) e 2x7 (T15&ndash;T28), '
     'NTCs em dois 2x8 com o retorno de cada NTC no pino da frente; ligar o conector A antes do B</td>'
     '<td>Tamanhos diferentes impedem trocar os plugues; T14 só no A para não acrescentar fio, com ordem de montagem definida</td><td>nov/2026</td></tr>' + s[j:])

io.open(f, "w", encoding="utf-8", newline="\n").write(s)
print("ok")
