import io
f = r"C:\Users\Win 10\Downloads\bms_tle9012\docs\relatorio_estrutura_software_bms.html"
s = io.open(f, encoding="utf-8").read()


def rep(a, b):
    global s
    assert a in s, a[:80]
    s = s.replace(a, b, 1)


rep("""  Slave 1 (módulo 1) [CSC 1]--[CSC 2]--[CSC 3]--[CSC 4]     mesma placa: trilha, capacitivo""",
    """  Slave 1 (módulo 1) [CSC0]--[CSC1]--[CSC2]--[CSC3]     mesma placa: trilha, capacitivo""")
rep("""  Slave 2 (módulo 2) [CSC 5]--[CSC 6]--[CSC 7]--[CSC 8]""",
    """  Slave 2 (módulo 2) [CSC0]--[CSC1]--[CSC2]--[CSC3]""")
rep("""  Slave 5 (módulo 5) [CSC 17]-[CSC 18]-[CSC 19]-[CSC 20]   (último nó da cadeia)</div>""",
    """  Slave 5 (módulo 5) [CSC0]--[CSC1]--[CSC2]--[CSC3]     (a CSC3 é o nó 20, o último da cadeia)</div>
<p>Dentro de cada slave, numero as CSCs de 0 a 3, de baixo para cima, igual ao sufixo dos nets no esquemático. Na
cadeia, os nós vão de 1 a 20, na ordem em que a mensagem passa.</p>""")

rep("""tomada de um TLE9012: T0 é o negativo do grupo de baixo, T7 é o positivo do grupo de cima. O T0 de uma CSC
é o T7 da CSC de baixo.</p>""",
    """tomada de um TLE9012: T0 é o negativo do grupo de baixo, T7 é o positivo do grupo de cima. O T0 de uma CSC
é o T7 da CSC de baixo.</p>

<p>No esquemático, as tomadas usam a numeração do módulo, de T00 a T28, que é a mesma da placa de fusíveis. Cada CSC
é uma cópia da mesma folha, só com os nomes trocados:</p>
<table>
<thead><tr><td></td><td>CSC0</td><td>CSC1</td><td>CSC2</td><td>CSC3</td></tr></thead>
<tbody>
  <tr><td>Tomadas</td><td>T00&ndash;T07</td><td>T07&ndash;T14</td><td>T14&ndash;T21</td><td>T21&ndash;T28</td></tr>
  <tr><td>GND local (T0)</td><td>T00</td><td>T07</td><td>T14</td><td>T21</td></tr>
  <tr><td>Sufixo dos nets locais</td><td>_0</td><td>_1</td><td>_2</td><td>_3</td></tr>
  <tr><td>NTCs de célula</td><td>NTC01&ndash;04</td><td>NTC05&ndash;08</td><td>NTC09&ndash;12</td><td>NTC13&ndash;16</td></tr>
  <tr><td>NTC de placa</td><td>NTC_PCB_0</td><td>NTC_PCB_1</td><td>NTC_PCB_2</td><td>NTC_PCB_3</td></tr>
  <tr><td>iso UART, entrada (IFL)</td><td>ISO_IN</td><td>ISO01</td><td>ISO12</td><td>ISO23</td></tr>
  <tr><td>iso UART, saída (IFH)</td><td>ISO01</td><td>ISO12</td><td>ISO23</td><td>ISO_OUT</td></tr>
</tbody>
</table>
<p>Os únicos nets que duas CSCs dividem são as tomadas da fronteira (T07, T14, T21) e a iso UART entre elas
(ISO01, ISO12, ISO23). O GND de cada CSC é a tomada de baixo dela, nunca um símbolo de GND comum.</p>""")

rep("""<p>Entrada da slave &rarr; IFL da CSC 1 &rarr; IFH da CSC 1 &rarr; IFL da CSC 2 &rarr; &hellip; &rarr; IFH da CSC 4 &rarr;""",
    """<p>Entrada da slave &rarr; IFL da CSC0 &rarr; IFH da CSC0 &rarr; IFL da CSC1 &rarr; &hellip; &rarr; IFH da CSC3 &rarr;""")
rep("""cadeia, a CSC 20, e é opcional""", """cadeia, a CSC3 da slave 5, e é opcional""")

i = s.index('<tr><td class="id">D40</td>')
j = s.index("</tr>", i) + 5
s = (s[:j] + '\n  <tr><td class="id">D41</td><td>CSCs numeradas de 0 a 3 dentro da slave; tomadas T00&ndash;T28 no esquemático, '
     'sufixo _0 a _3 nos nets locais, NTC01&ndash;16, NTC_PCB_0&ndash;3, iso UART ISO_IN, ISO01, ISO12, ISO23, ISO_OUT</td>'
     '<td>Número da CSC igual ao sufixo dos nets; tomadas com o mesmo nome da placa de fusíveis</td><td>nov/2026</td></tr>' + s[j:])

io.open(f, "w", encoding="utf-8", newline="\n").write(s)
print("ok")
