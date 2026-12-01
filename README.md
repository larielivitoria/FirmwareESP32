# 👩🏻‍💻 Código-fonte da Estação Meteorológica 2º/2026 UNIP

O firmware do microcontrolador ESP32 foi desenvolvido em MicroPython (Thonny
IDE), seguindo os requisitos técnicos estabelecidos no plano de ensino da disciplina.

## 🔄 Estruturas de Controle e Repetição
O fluxo de execução emprega laços de repetição como trava de segurança em cascata na inicialização, garantindo que
a coleta só comece após a confirmação do Wi-Fi e da autenticação no broker
MQTT. Em seguida, o firmware entra no loop principal contínuo, que coordena
a aquisição periódica do sensor, gerencia reconexões automáticas e utiliza
blocos try/except para tratar falhas físicas de leitura ou quedas de rede sem
travar o dispositivo.

## 🧮 Lógica Matemática para Validação e Filtragem
Antes da transmissão para
a nuvem, as leituras passam por três etapas de tratamento matemático:
verificação dos limites físicos operacionais do sensor (-40 °C a 80 °C e 0% a
100%), rejeição de outliers (variações bruscas fora do limiar aceitável) e
aplicação de Média Móvel Simples (janela de 3 amostras) para suavizar ruídos
e estabilizar os valores finais. Os valores válidos e arredondados são
serializados em formato JSON e publicados na nuvem; leituras corrompidas
são descartadas localmente.

## 📡 Conectividade Wi-Fi Nativa, Comunicação Serial e Protocolo MQTT
A comunicação serial é mantida ativa para depuração e acompanhamento dos
logs de execução em tempo real. Para a telemetria, utiliza-se a biblioteca nativa
network (modo estação) para conexão à rede sem fio e o protocolo MQTT para
publicar os dados do sensor DHT22 (pino GPIO 4) nos feeds da plataforma em
nuvem Adafruit IO.

📌 Publicação sobre a Estaçao no Linkedin: https://lnkd.in/p/d8DhgdJQ
