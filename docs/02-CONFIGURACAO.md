# 02. Configuração

## 1. Arquivos de configuração

| Arquivo | Responsabilidade |
|---|---|
| .env | Segredo compartilhado dos ControlPorts |
| .env.example | Modelo sem segredo válido |
| docker-compose.yml | Serviços, rede, volumes, healthchecks e portas do host |
| config/settings.yaml | Listener, API, capacidade, timeout, monitoramento e backends |
| tor/entrypoint.sh | Geração do torrc e inicialização do Tor |
| scripts/unix/ | Operação Linux e macOS |
| scripts Windows na raiz | Operação Windows PowerShell |

A configuração YAML é carregada na inicialização do Dispatcher. Não existe hot reload.

## 2. Variáveis de ambiente

### TOR_CONTROL_PASSWORD

Obrigatória para o Dispatcher e para os clientes Tor.

Regras atuais:

- dispatcher/config.py exige no mínimo 20 caracteres.
- .env.example recomenda pelo menos 32 caracteres.
- Os scripts setup geram 48 bytes aleatórios e gravam a representação hexadecimal, resultando em 96 caracteres.
- O Compose injeta o mesmo valor nos oito containers Tor e no Dispatcher.
- O script Tor transforma o valor em hash com tor --hash-password.
- O Dispatcher usa o valor original para autenticar no ControlPort.

O arquivo .env contém o segredo em texto. Ele não é um cofre criptográfico. Restrinja as permissões do arquivo e não o publique.

Geração manual no Linux/macOS:

~~~bash
python3 -c 'import secrets; print("TOR_CONTROL_PASSWORD=" + secrets.token_hex(48))' > .env
chmod 600 .env
~~~

Geração manual no PowerShell:

~~~powershell
$bytes = New-Object byte[] 48
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$rng.GetBytes($bytes)
$rng.Dispose()
$secret = [BitConverter]::ToString($bytes).Replace('-', '')
"TOR_CONTROL_PASSWORD=$secret" | Set-Content -Encoding ascii .env
~~~

Se .env já existir, os scripts setup preservam o conteúdo. A troca da senha exige atualizar o arquivo e recriar os serviços Tor e o Dispatcher de forma coordenada.

## 3. config/settings.yaml

Configuração atual:

~~~yaml
listen_host: 0.0.0.0
listen_port: 9050
api_host: 0.0.0.0
api_port: 8080
max_connections_per_backend: 5
connect_timeout_seconds: 30
health_interval_seconds: 10
backends:
  - { name: tor01, host: tor01, socks_port: 9050, control_port: 9051 }
  - { name: tor02, host: tor02, socks_port: 9050, control_port: 9051 }
  - { name: tor03, host: tor03, socks_port: 9050, control_port: 9051 }
  - { name: tor04, host: tor04, socks_port: 9050, control_port: 9051 }
  - { name: tor05, host: tor05, socks_port: 9050, control_port: 9051 }
  - { name: tor06, host: tor06, socks_port: 9050, control_port: 9051 }
  - { name: tor07, host: tor07, socks_port: 9050, control_port: 9051 }
  - { name: tor08, host: tor08, socks_port: 9050, control_port: 9051 }
~~~

| Campo | Padrão | Descrição |
|---|---:|---|
| listen_host | 0.0.0.0 | Endereço do listener SOCKS dentro do container |
| listen_port | 9050 | Porta SOCKS interna do Dispatcher |
| api_host | 0.0.0.0 | Endereço da API dentro do container |
| api_port | 8080 | Porta HTTP interna da API |
| max_connections_per_backend | 5 | Reservas simultâneas máximas por backend |
| connect_timeout_seconds | 30 | Timeout aplicado às etapas de handshake e conexão descritas abaixo |
| health_interval_seconds | 10 | Intervalo entre ciclos de monitoramento |
| backends | 8 itens | Lista de serviços Tor e respectivas portas |

### Timeout

O valor de connect_timeout_seconds é aplicado ao handshake SOCKS do cliente, leitura da solicitação, conexão TCP ao backend e autenticação SOCKS upstream.

A leitura da resposta SOCKS do backend e o túnel de dados não recebem um timeout de inatividade próprio no código atual. Uma conexão ociosa permanece aberta enquanto o cliente mantiver o socket.

## 4. Alteração do limite por backend

Para alterar o limite, edite:

~~~yaml
max_connections_per_backend: 5
~~~

Depois reconstrua e recrie o Dispatcher:

~~~bash
docker compose build dispatcher
docker compose up -d --no-deps --force-recreate dispatcher
~~~

O limite é por processo Dispatcher, não por host ou por rede Docker.

## 5. Alteração de portas

| Componente | Porta interna | Porta no host |
|---|---:|---:|
| Dispatcher SOCKS | 9050 | 9050 |
| Dispatcher API | 8080 | 9080 |
| Tor SOCKS | 9050 em cada container | Não publicada |
| Tor ControlPort | 9051 em cada container | Não publicada |

Se alterar as portas internas, atualize config/settings.yaml, docker-compose.yml e tor/entrypoint.sh conforme o componente. Se alterar as portas do host, atualize também os scripts de verificação e os testes de integração que usam 127.0.0.1:9050 ou 127.0.0.1:9080.

Não publique ControlPorts no host.

## 6. Alteração do número de instâncias Tor

O número de instâncias não é dinâmico. Para adicionar ou remover um backend, atualize em conjunto:

1. Serviço correspondente em docker-compose.yml.
2. Volume nomeado correspondente em docker-compose.yml.
3. Entrada em config/settings.yaml.
4. Scripts de verificação que assumem oito instâncias.
5. Documentação e testes que usam uma contagem fixa.

Não basta adicionar uma entrada YAML. O serviço Docker precisa existir e compartilhar a rede tor-net.

## 7. Rede e SocksPolicy

O tor/entrypoint.sh gera estas regras:

~~~text
SocksPolicy accept 127.0.0.1/32
SocksPolicy accept 172.16.0.0/12
SocksPolicy reject *
~~~

A faixa 172.16.0.0/12 cobre sub-redes Docker privadas entre 172.16.0.0 e 172.31.255.255.

Se a rede Docker for alterada para uma sub-rede fora dessa faixa, o Tor poderá rejeitar conexões vindas do Dispatcher. Nesse caso, ajuste a política para aceitar a sub-rede privada efetivamente usada. Não substitua por uma regra ampla sem avaliar a exposição.

## 8. Configuração do Tor

O tor/entrypoint.sh gera um torrc com:

| Diretiva | Efeito |
|---|---|
| ClientOnly 1 | Executa o Tor como cliente, não como relay |
| SocksPort ... IsolateSOCKSAuth IsolateClientAddr | Habilita SOCKS e separação por credenciais e endereço cliente |
| SocksPolicy | Restringe os endereços que acessam o SOCKSPort |
| ControlPort | Habilita controle local do processo Tor |
| HashedControlPassword | Exige a senha de controle em forma de hash |
| CookieAuthentication 0 | Desabilita autenticação por cookie |
| DataDirectory /var/lib/tor | Armazena estado persistente do cliente |
| SafeLogging 1 | Ativa o modo de logging seguro do Tor |
| Log notice stdout | Envia logs notice para stdout |

## 9. Integração com aplicações cliente

A solução não contém integração obrigatória com aplicação ou provedor específico. O cliente precisa oferecer suporte a SOCKS5 TCP.

Endpoint local:

~~~text
socks5h://127.0.0.1:9050
~~~

O sufixo h solicita que a resolução do hostname ocorra pelo proxy. Exemplo independente de cliente:

~~~bash
curl --proxy socks5h://127.0.0.1:9050 https://check.torproject.org/api/ip
~~~

Uma aplicação que não ofereça suporte SOCKS5 não encaminhará seu tráfego por este serviço sem uma camada adicional de proxy ou redirecionamento, que não faz parte do projeto.

O Dispatcher não conhece a identidade da aplicação, provedor, endpoint de negócio ou conteúdo HTTP. Ele recebe uma conexão SOCKS5 CONNECT e mantém um túnel TCP.

## 10. Alterações que exigem rebuild

O Dockerfile copia config/settings.yaml para a imagem. Alterações nesse YAML exigem rebuild:

~~~bash
docker compose build dispatcher
docker compose up -d --no-deps --force-recreate dispatcher
~~~

Alterações em tor/entrypoint.sh ou tor/Dockerfile exigem rebuild dos clientes Tor e recriação dos serviços:

~~~bash
docker compose build
docker compose up -d --force-recreate
~~~

Não há recarga automática de configuração.
