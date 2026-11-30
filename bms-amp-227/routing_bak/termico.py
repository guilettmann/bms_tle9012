import io
f = r"C:\Users\Win 10\Downloads\bms_tle9012\docs\relatorio_estrutura_software_bms.html"
s = io.open(f, encoding="utf-8").read()


def rep(a, b):
    global s
    assert a in s, a[:80]
    s = s.replace(a, b, 1)


secao = """<h3>Controle térmico do balanceamento</h3>
<p>O hardware define o máximo: com o PMOS ligado, cada grupo puxa ~0,44 A e dissipa ~1,7 W no R_BAL (simulado no
LTspice). Com os 7 grupos de uma CSC ligados seriam ~12 W, e com a slave inteira ~48 W, o que um container fechado a
50 °C não aguenta. Quem decide quanto usar é o firmware, com três controles do próprio TLE9012:</p>
<ul>
  <li><strong>Quais grupos:</strong> BAL_SETTINGS, um bit por célula <span class="cit">[UM, seç. 4.21, p. 87]</span>.</li>
  <li><strong>Quanto tempo ligado:</strong> BAL_PWM, de 100% a 12,5% em passos de 12,5%, com período igual ao round
      robin <span class="cit">[UM, seç. 4.51, p. 120; DS12, PRQ-1363, p. 45]</span>. É um só por TLE9012, então vale para
      todos os grupos daquela CSC.</li>
  <li><strong>Por quanto tempo:</strong> o firmware desliga cada grupo ao atingir o alvo e reveza os grupos quando o
      orçamento não deixa ligar todos.</li>
</ul>
<p>Cada CSC tem um NTC de placa (TMP0) e um BAL_PWM, então cada uma controla a própria temperatura. A cada ciclo:</p>
<div class="arq">ciclo = mínimo( ciclo pelo orçamento de potência da CSC ,
               ciclo pela temperatura da placa (TMP0) )

orçamento:   n_grupos_ligados × V_célula² / R_BAL × ciclo  ≤  W da CSC

placa ≤ 75 °C          → até 100%
placa 75 a 90 °C       → cai linearmente até 12,5%
placa ≥ 90 °C          → 0%   (religa abaixo de 85 °C)</div>
<p>O orçamento evita o pico, porque o NTC demora segundos para perceber o aquecimento; o NTC corrige o acumulado. Os
limites de 75 e 90 °C e o orçamento por CSC são valores iniciais meus e saem do ensaio térmico com a slave no container
fechado. Pela minha estimativa, balancear com 20 a 40 W no pack inteiro (1 a 2 W por CSC) aquece o acumulador na mesma
ordem que as perdas da própria carga, enquanto 80 W ou mais consomem a folga entre 50 °C de ambiente e 60 °C de
limite das células.</p>
<div class="regra">
  <div class="rot">Regras de segurança do controle</div>
  <ul>
    <li>NTC de placa aberto, em curto ou com leitura inválida ou velha: balanceamento da CSC em 0%.</li>
    <li>Qualquer NTC de célula da CSC (TMP1 a TMP4) acima do limite de célula: balanceamento da CSC em 0%, com
        prioridade sobre a temperatura da placa.</li>
    <li>Shutdown aberto: balanceamento desligado em todo o pack <span class="cit">[FSAE, EV.8.3.3, p. 107]</span>.</li>
    <li>Reforço em hardware: o TLE9012 desliga o balanceamento sozinho por sobretemperatura interna
        <span class="cit">[UM, GEN_DIAG.INT_OT, p. 75]</span>, mesmo com o firmware travado.</li>
  </ul>
</div>
<p>No layout, o NTC de placa fica no meio dos R_BAL, sobre o mesmo cobre, para medir os resistores e não o ar.</p>

"""
rep("<h3>Comunicação dentro da slave</h3>", secao + "<h3>Comunicação dentro da slave</h3>")

novos = [
    ("R-103", "Potência de balanceamento limitada por orçamento em watts por CSC", "5", "Teste"),
    ("R-104", "PWM de balanceamento reduzido pelo NTC de placa (75 a 90 °C, religa abaixo de 85 °C)", "4", "Teste"),
    ("R-105", "Balanceamento da CSC desligado se o NTC de placa falhar ou a leitura for inválida", "5", "Demonstração"),
    ("R-106", "Balanceamento da CSC desligado se um NTC de célula passar do limite", "5", "Demonstração"),
]
linhas = "".join(f'\n  <tr><td class="id">{i}</td><td>{t}</td><td>Segurança</td><td>D40</td><td class="num">{n}</td><td>{v}</td></tr>'
                 for i, t, n, v in novos)
i = s.index('<tr><td class="id">R-79</td>')
j = s.index("</tr>", i) + 5
s = s[:j] + linhas + s[j:]
rep("<p>104 requisitos: 67 de regra, 13 de segurança,", "<p>108 requisitos: 67 de regra, 17 de segurança,")

rep("""  <li><strong>Balanceamento</strong>, desligado durante a medição e proibido com o shutdown aberto""",
    """  <li><strong>Balanceamento</strong>, com o controle térmico da seção 14 (orçamento por CSC e NTC de placa), desligado
      durante a medição e proibido com o shutdown aberto""")

i = s.index('<tr><td class="id">D39</td>')
j = s.index("</tr>", i) + 5
s = (s[:j] + '\n  <tr><td class="id">D40</td><td>Controle térmico do balanceamento por CSC: orçamento de potência e PWM reduzido pelo NTC de placa (75 a 90 °C); 0% se o NTC falhar ou uma célula passar do limite</td>'
     '<td>A corrente de 500 mA é o máximo; o firmware decide quanto usar para não aquecer o container fechado</td><td>nov/2026</td></tr>' + s[j:])

rep('R_BAL de ~8,2 Ω e ~2 W por grupo para 500 mA;',
    'R_BAL de ~8,2 Ω e ~2 W por grupo para 500 mA; estimativa de aquecimento do container (~2,6 W/K, ~19 kJ/K) e limites de 75 e 90 °C da placa;')
io.open(f, "w", encoding="utf-8", newline="\n").write(s)
print("ok")
