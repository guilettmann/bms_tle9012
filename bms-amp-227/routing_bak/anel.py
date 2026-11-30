import io
f = r"C:\Users\Win 10\Downloads\bms_tle9012\docs\relatorio_estrutura_software_bms.html"
s = io.open(f, encoding="utf-8").read()


def rep(a, b):
    global s
    assert a in s, a[:80]
    s = s.replace(a, b, 1)


rep("""<div class="arq">  Master: STM32G491 --UART--> TLE9015
                               |
                          iso UART (transformador)
                               |
  Slave 1 (módulo 1) [CSC0]--[CSC1]--[CSC2]--[CSC3]     mesma placa: trilha, capacitivo
                               |
                          transformador
                               |
  Slave 2 (módulo 2) [CSC0]--[CSC1]--[CSC2]--[CSC3]
                              ...
  Slave 5 (módulo 5) [CSC0]--[CSC1]--[CSC2]--[CSC3]     (a CSC3 é o nó 20, o último da cadeia)</div>
<p>Dentro de cada slave, numero as CSCs de 0 a 3, de baixo para cima, igual ao sufixo dos nets no esquemático. Na
cadeia, os nós vão de 1 a 20, na ordem em que a mensagem passa.</p>""",
    """<div class="arq">  Master: STM32G491 --UART--> TLE9015 (IFL)                      TLE9015 (IFH) &lt;---+
                               |                                                  |
                          transformador                                    transformador
                               |                                                  |
  Slave 1 (módulo 1) [CSC0]--[CSC1]--[CSC2]--[CSC3]     mesma placa: trilha, capacitivo
                               |                                                  |
                          transformador                                           |
                               |                                                  |
  Slave 2 (módulo 2) [CSC0]--[CSC1]--[CSC2]--[CSC3]                                |
                              ...                                                 |
  Slave 5 (módulo 5) [CSC0]--[CSC1]--[CSC2]--[CSC3] -------- volta ao master ------+</div>
<p>A cadeia é um <strong>anel</strong>: a saída da última slave volta para a segunda porta iso UART do TLE9015,
que suporta esse modo <span class="cit">[DS15, p. 1 e 16]</span>. Com um fio partido em qualquer ponto, o master
ainda chega a todos os nós, falando por um lado com os de baixo do corte e pelo outro com os de cima
(PoB e PoT ao mesmo tempo) <span class="cit">[DS15, p. 16]</span>.</p>
<p>Dentro de cada slave, numero as CSCs de 0 a 3, de baixo para cima, igual ao sufixo dos nets no esquemático. Na
cadeia, os nós vão de 1 a 20, na ordem em que a mensagem passa saindo pela porta IFL do TLE9015.</p>""")

rep("""A terminação de 100 Ω com 250 pF só vai no último nó da
cadeia, a CSC3 da slave 5, e é opcional <span class="cit">[UM, Tab. 4, p. 24]</span>.</p>""",
    """A terminação de 100 Ω com 250 pF é para o fim de uma cadeia
em linha <span class="cit">[UM, Tab. 4, p. 24]</span>; no anel não há ponta solta, porque a saída da slave 5 volta ao
master, então ela não entra na slave.</p>
<p>A entrada e a saída da slave usam o mesmo conector, um Micro-Fit 3.0 1x2 (WIRE_IN e WIRE_OUT). Como o
transformador fica só na entrada, inverter os dois plugues numa slave deixaria uma ligação entre módulos sem
transformador, só com os 1 nF de 100 V; por isso a serigrafia e o chicote marcam IN e OUT.</p>""")

rep("""Um na entrada de cada slave e um no master: 6 no pack.</p>""",
    """Um na entrada de cada slave e dois no master, um em cada porta do anel: 7 no pack.</p>""")
rep("""1 por slave e 1 no master (6 no pack)""", """1 por slave e 2 no master (7 no pack, com o anel)""")

rep("""<tr><td class="id">R-79</td><td>Topologia em anel — em aberto</td>""",
    """<tr><td class="id">R-79</td><td>Topologia em anel: o master alcança todos os nós com um fio partido em qualquer ponto da cadeia</td>""")
rep("""  <tr><td>Topologia em anel</td><td>Tolerância a um fio partido na cadeia</td></tr>
""", "")

i = s.index('<tr><td class="id">D42</td>')
j = s.index("</tr>", i) + 5
s = (s[:j] + '\n  <tr><td class="id">D43</td><td>iso UART em anel: a saída da slave 5 volta à segunda porta do TLE9015, com transformador no master (2 no master, 7 no pack); entrada e saída da slave em Micro-Fit 1x2 iguais, marcados IN/OUT; sem terminação na slave</td>'
     '<td>Comunicação continua com um fio partido <span class="cit">[DS15, p. 16]</span></td><td>nov/2026</td></tr>' + s[j:])

io.open(f, "w", encoding="utf-8", newline="\n").write(s)
print("ok")
