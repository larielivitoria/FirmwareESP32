import machine
import dht
import time
import network
import ujson
import ntptime
import socket
from umqtt.simple import MQTTClient
from machine import Pin, I2C
import ssd1306
import usocket



# config de rede
wifiRede = "Nome do Wifi"
wifiPass = "Senha do Wifi"


# broker publico Adafruit IO
aioUserName = "Nome de usuário do Adafruit"
aioKey = "aio do Adafruit"
aioFeed = "nome do feed"

mqttBroker = "io.adafruit.com"
mqttPort = 1883
mqttTopic = f"{aioUserName}/feeds/{aioFeed}"
mqttClientId = "ESP32EstacaoMeteorologicaUnip"

# config sensor ( GPIO D4)
sensor = dht.DHT22(machine.Pin(4))

# config OLED I2C (SDA=GPIO21, SCL=GPIO22)
# inicialização correta usando o ID do barramento (0 ou 1)
i2c = I2C(0, scl=Pin(22), sda=Pin(21), freq=400000)

# Inicializa o display OLED
# Passamos explicitamente o endereço 0x3c (que é 60 em decimal)
oled = ssd1306.SSD1306_I2C(128, 64, i2c, addr=0x3c)


# estrutura validação e filtragem matemática
historicoTemp = []
historicoUmid = []
tamanhoJanelaMedia = 3
varMaxTemp = 5.0  # ºC
varMaxUmid = 10.0  # %

# Instância de rede para checagem
wlan_check = network.WLAN(network.STA_IF)


#--------------------------------------FUNÇÕES-------------------------------------------------------------------------------------

def ValidarFiltrarDados(tempBruta, umidBruta, display):
    
    global historicoTemp, historicoUmid
    
    # Validação de limites físicos
    if not (-40.0 <= tempBruta <= 80.0) or not (0.0 <= umidBruta <= 100.0):
        print("\nFILTRO: Leitura fora dos limites físicos do sensor.")
        return None, None
    
    # Filtro Outlier
    if len(historicoTemp) > 0:
        mediaTempAtual = sum(historicoTemp) / len(historicoTemp) # 'SUM' = some / 'LEN' = conte quantos valores tem
        mediaUmidAtual = sum(historicoUmid) / len(historicoUmid)
        
        if abs(tempBruta - mediaTempAtual) > varMaxTemp: # 'ABS' = elimina o sinal e foca na variação
            print(f"\nFILTRO: Ruído de Temperatura Detectado ({tempBruta}ºC). Rejeitado!")
            BarraStatus(oled, "Ruido de Temp!")
            
            return None, None
        
        if abs(umidBruta - mediaUmidAtual) > varMaxUmid:
            print(f"\nFILTRO: Ruído de Umidade Detectado ({umidBruta}%). Rejeitado!")
            BarraStatus(oled, "Ruido de Umid!")
            
            return None, None
    
    # Média Móvel Simples Filtro
    historicoTemp.append(tempBruta)
    historicoUmid.append(umidBruta)
    
    if len(historicoTemp) > tamanhoJanelaMedia:
        historicoTemp.pop(0)
        historicoUmid.pop(0)
    
    tempFiltrada = sum(historicoTemp) / len(historicoTemp)
    umidFiltrada = sum(historicoUmid) / len(historicoUmid)
    
    return tempFiltrada, umidFiltrada
            


def ConectarWifi(display):
    
    wlan = network.WLAN(network.STA_IF)
    wlan.active(False) #reset no estado interno
    time.sleep(1)
    wlan.active(True) #liga o wifi de forma limpa
    time.sleep(1)
    
    if not wlan.isconnected():
        
        print(f"\n Conectando à Rede {wifiRede}...")
        BarraStatus(display, "Conectando Wifi")
        
        wlan.connect(wifiRede, wifiPass)
        timeout = 0
        
        while not wlan.isconnected():
            time.sleep(1)
            timeout += 1
            
            if timeout > 20:
                print("Falha ao conectar no Wi-Fi. Verifique as credenciais")
                BarraStatus(display, "Falha Wifi!")
                
                return False
        
        print("Wi-Fi Conectado com Sucesso. IP:", wlan.ifconfig()[0])
        BarraStatus(display, "Wifi Conectado!")
        time.sleep(3)
            
        return True
    


def VerificarInternet():
    try:
        # Resolve o IP e tenta abrir um socket TCP na porta 53 (DNS do Google)
        addr = usocket.getaddrinfo('8.8.8.8', 53)[0][-1]   #O [0][-1] extrair o IP e a porta de dentro da lista de resultados que a função devolve.
        s = usocket.socket()
        s.settimeout(8)  # 8 segundos de folga para o 4G
        s.connect(addr)
        s.close()
        return True
    except Exception:
        return False
    
    

def ConectarMqtt(display):
    try:
        BarraStatus(display, "Conectando MQTT")
        
        client = MQTTClient(client_id=mqttClientId,
                            server=mqttBroker,
                            port=mqttPort,
                            user=aioUserName,
                            password=aioKey,
                            ssl=False,
                            keepalive=180)
        
        print(f"\n Conectando ao Adafruit IO {mqttBroker}...")
        
        client.connect()
        
        print(f"Conectado ao Adafruit IO com Sucesso!")
        
        BarraStatus(display, "MQTT Conectado!")
        time.sleep(3)
        
        return client
    
    except Exception as e:
        print("Erro ao conectar no Adafruit IO:", e)
        
        BarraStatus(display, "Erro MQTT!")
        time.sleep(3)
        
        return None

#-------------FUNÇÕES OLED-------------------------------------------------------------------------------------------

# Função auxiliar para desenhar texto maior (Zoom 2x)
def desenharTextoGrande(display, texto, x, y):
    # O MicroPython padrão não estica a fonte nativa, então desenhamos 
    # o texto normal e usamos um framebuffer auxiliar ampliado se necessário,
    # ou usamos espaçamento limpo centralizado na tela de 128x64.
    display.text(texto, x, y, 1)
    


def texto_grande(display, texto, x, y, tamanho=2):
    """Desenha texto ampliado e encorpado (estilo Arial Bold) na tela"""
    import framebuf
    largura_letra = 8
    altura_letra = 8
    largura_total = len(texto) * largura_letra
    
    # Cria uma tela virtual temporária para renderizar o texto padrão
    fb_temp = framebuf.FrameBuffer(bytearray(largura_total * altura_letra), largura_total, altura_letra, framebuf.MONO_VLSB)
    fb_temp.text(texto, 0, 0, 1)
    
    # Varre os pixels e desenha blocos maiores para dar o efeito "Bold/Arial"
    for ty in range(altura_letra):
        for tx in range(largura_total):
            if fb_temp.pixel(tx, ty):
                # Desenha um retângulo preenchido para encorpar a letra
                display.fill_rect(x + (tx * tamanho), y + (ty * tamanho), tamanho, tamanho, 1)



def BarraStatus(display, texto):
    display.fill_rect(0, 54, 128, 8, 0)
    display.text(texto, 0, 54, 1)
    display.show()
    time.sleep(3)
    display.fill_rect(0, 54, 128, 8, 0)



def BarraMenu(display):
    # Define os textos de status dinâmicos para o cabeçalho
    if wlan_check.isconnected():
        wifiStatus = "ON"
        if not VerificarInternet():
            print("Conectado ao Wi-Fi, mas sem acesso à internet!")
            BarraStatus(display, "Sem Internet!")
            
    else:
        wifiStatus = "OFF"
        BarraStatus(display, "Conexao Perdida!")
    
    if mqttClient is not None and VerificarInternet():
        mqttStatus = "ON"
        
    else:
        mqttStatus = "OFF"
    
    
    cabecalhoStatus = f"WiFi:{wifiStatus} MQTT:{mqttStatus}"
    
    display.fill_rect(0, 0, 128, 10, 0)
    display.text(cabecalhoStatus, 0, 2, 1)



def BarraLeitura(display):
    display.fill_rect(0, 10, 128, 43, 0)
    display.text("TEMPERATURA:", 10, 20, 1)
    # Usa a nova função para dar o destaque ampliado (tamanho=2 dobra o tamanho)
    texto_grande(display, f"{ultimaTemp:.1f} C", 10, 35, tamanho=2) 
    display.show()
    time.sleep(5)
    
    Transicao(display)
    
    display.fill_rect(0, 10, 128, 43, 0)
    display.text("UMIDADE:", 10, 20, 1)
    # Usa a nova função para dar o destaque ampliado
    texto_grande(display, f"{ultimaUmid:.1f} %", 10, 35, tamanho=2)
    display.show()
    time.sleep(5)
    
    Transicao(display)



def Transicao(display):
    display.fill_rect(0, 10, 128, 43, 0) # Limpa o meio
    BarraMenu(display) # Redesenha o cabeçalho
    display.show()
    time.sleep(1)
    





# INICIALIZAÇÃO (trava de segurança, só conecta no MQTT se estiver conectado no WIFI)----------------------------------------

conectar = ConectarWifi(oled)

while conectar != True:
    print("\n Aguardando Conexão Wi-Fi...")
    time.sleep(2)
    conectar = ConectarWifi(oled)
    

mqttClient = ConectarMqtt(oled)

while mqttClient is None:
    print("\n Aguardando Conexão ao Adafruit IO...")
    time.sleep(2)
    mqttClient = ConectarMqtt(oled)


# LOOP PRINCIPAL (envio de dados e atualização do OLED)
print("\n -----Envio de Dados Iniciado-----")

# Variáveis globais para armazenar a última leitura válida para o OLED
ultimaTemp = 0.0
ultimaUmid = 0.0

while True:
    BarraMenu(oled)
    
        # --- 1. BLOCO EXCLUSIVO DO SENSOR DHT22 ---
    try:
        sensor.measure()
        tempBruta = sensor.temperature()
        umidBruta = sensor.humidity()
        
        print(f"\nLeitura Bruta: {tempBruta:.1f}°C | {umidBruta:.1f}%")
        
    except OSError as e:
        print(f"\n Erro Físico ao Ler o Sensor DHT22 (Timeout/Cabo): {e}")
        BarraStatus(oled, "DHT:Timeout/Cabo.")
        
    except Exception as e:
        print(f"\n Erro inesperado no sensor: {e}")
        BarraStatus(oled, "Sensor:ERRO Inesp.")
        
    #Processamento Validação e Filtragem
    tempFiltrada, umidFiltrada = ValidarFiltrarDados(tempBruta, umidBruta, oled)
    
    if tempFiltrada is not None and umidFiltrada is not None:
        
        # Guarda os valores válidos para atualizar a tela
        ultimaTemp = tempFiltrada
        ultimaUmid = umidFiltrada
        
        # Monta em formato JSON
        payload = ujson.dumps({
            "temperatura": round(tempFiltrada, 1),
            "umidade": round(umidFiltrada, 1)
            })
    
        print(f"\nLeitura Filtrada: {tempFiltrada:.1f}°C | {umidFiltrada:.1f}%")
        
        # --- 3. BLOCO EXCLUSIVO DA REDE MQTT ---
        try:
            if wlan_check.isconnected() and VerificarInternet() and mqttClient:
                    
                mqttClient.publish(mqttTopic, payload)
                    
                mqttClient.check_msg()
                    
                print(f"Dados Filtrados Enviados para o Feed '{mqttTopic}': {payload}")
                BarraStatus(oled, "MQTT:Dados Env.") 
                
            else:    
                print("\n MQTT Desconectado. Tentando Reconectar ao Adafruit IO...")
                BarraStatus(oled, "MQTT Disconect.!")
                time.sleep(1)
                BarraMenu(oled)
                
                mqttClient = ConectarMqtt(oled) # Reconecta ao MQTT
                
        except OSError as net_err:
            print(f"\n Erro de Rede/MQTT (Queda de conexão/Socket): {net_err}")
            BarraStatus(oled, "ERRO Rede/MQTT!")
            time.sleep(1)
            
            mqttClient = None  # Força a reconexão na próxima rodada
            
        except Exception as e:
            print(f"\n Erro na Transmissão MQTT: {e}")
            BarraStatus(oled, "ERRO MQTT!")
            time.sleep(1)
            
            mqttClient = None
        
    else:
        print("Envio Cancelado Devido a Falha na Filtragem.")
        BarraStatus(oled, "Envio Cancelado!")
            
    
    # INTERVALO DE ESPERA COM ALTERNÂNCIA DO OLED (Total: 12 segundos por volta)
    
    for _ in range(1):
        BarraMenu(oled)
        
        BarraLeitura(oled)
        
        
