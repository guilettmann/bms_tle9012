import io
f = r"C:\Users\Win 10\Downloads\bms_tle9012\docs\relatorio_estrutura_software_bms.html"
s = io.open(f, encoding="utf-8").read()

sec = """<h3>LED de comunicação</h3>
<p>Cada CSC tem um LED que mostra se ela está conversando com o master. O LED fica no pino PWM0 (21), usado como saída
digital pelo registrador GPIO (bits DIR_PWM0 e OUT_PWM0) <span class="cit">[UM, seç. 4.42, p. 110&ndash;111]</span>:
PWM0 &rarr; 680 Ω &rarr; LED &rarr; GND local, com o pull-down de 33 kΩ que já existia segurando o LED apagado
com o CI dormindo. A saída vem do VIO, ligado ao VREGOUT (3,45 V típ.) <span class="cit">[DS12, PRQ-544, p. 16]</span>,
o que dá uns 2,3 mA num LED verde (cálculo meu), abaixo dos 5 mA do pino
<span class="cit">[DS12, PRQ-829, p. 49]</span>.</p>
<p>O firmware pisca o LED de cada CSC a ~1 Hz, mas só depois de receber dela uma resposta com CRC certo. Piscando quer
dizer comunicação nos dois sentidos. Se a comunicação cai, o LED para; depois de ~2 s sem comando o watchdog põe o CI
para dormir e o LED apaga <span class="cit">[DS12, tWD_max, p. 22]</span>. O LED só é visível com o acumulador aberto;
no carro fechado, o estado vai pela CAN.</p>

"""
anchor = "<h3>Conectores da slave</h3>"
assert anchor in s
s = s.replace(anchor, sec + anchor, 1)

i = s.index('<tr><td class="id">D43</td>')
j = s.index("</tr>", i) + 5
s = (s[:j] + '\n  <tr><td class="id">D44</td><td>LED de comunicação por CSC no PWM0 (680 Ω, ~2,3 mA), piscando só com resposta válida daquela CSC</td>'
     '<td>Mostra em bancada em que ponto a cadeia parou, sem CI a mais</td><td>nov/2026</td></tr>' + s[j:])
io.open(f, "w", encoding="utf-8", newline="\n").write(s)
print("ok")
