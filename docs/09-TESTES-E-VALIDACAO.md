# 09. Testes e validação

## 1. Categorias

O repositório contém:

- testes unitários em `tests/`;
- testes de integração com o stack ativo na raiz;
- script PowerShell de verificação básica;
- verificação de ciclo de vida de circuito usando ControlPort.

Os testes de integração acessam `127.0.0.1:9050` e `127.0.0.1:9080`. Execute-os no host Windows com o stack em execução, salvo o script de ciclo de vida, que é executado dentro do container Dispatcher.

## 2. Testes unitários

### Executar em Docker

```powershell
docker compose run --rm --no-deps dispatcher python -m unittest discover -s /app/tests -v
```

### Executar com Python local

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r .\dispatcher\requirements.txt
$env:PYTHONPATH = (Get-Location).Path
python -m unittest discover -s .\tests -v
```

Dependências:

- PyYAML 6.0.2
- Stem 1.8.2

### Cobertura unitária

| Arquivo | Verificações |
|---|---|
| `tests/test_protocol.py` | Domínio, IPv4, IPv6, rejeição de BIND e porta zero |
| `tests/test_pool.py` | Least-connections, limite, ausência de backend saudável e resolução DNS de nomes Docker |
| `tests/test_socks_dispatcher.py` | Handshake no-auth, autenticação RFC 1929 simulada, CONNECT, túnel echo e liberação |
| `tests/test_stem_api.py` | Importação de `Controller` e `EventType` do Stem |
| `tests/test_api_server.py` | Readiness HTTP, status 503 e semântica das métricas |

Os testes unitários não iniciam uma rede Tor real. O teste SOCKS usa um servidor Tor falso para validar o protocolo e o túnel.

## 3. Teste de concorrência SOCKS5

Arquivo: `test_tor_dispatcher_concurrency.py`

Parâmetros atuais:

- 8 sessões simultâneas;
- destino `example.com:443`;
- permanência do socket por 12 segundos;
- amostragem do endpoint `/status`.

Executar:

```powershell
python .\test_tor_dispatcher_concurrency.py
```

O teste verifica se as sessões CONNECT são aceitas e observa a distribuição entre backends. Com oito backends prontos, a seleção least-connections e o desempate circular devem distribuir as oito sessões iniciais entre os nós durante a janela de observação.

O teste não comprova capacidade para 40 sessões simultâneas e não é um benchmark de throughput.

## 4. Testes HTTPS e limpeza

Arquivos:

- `test_tor_dispatcher_https_cleanup.py`
- `test_tor_dispatcher_https_cleanup_certifi.py`

Os scripts abrem oito conexões HTTPS, validam a resposta e observam a liberação dos contadores.

O script com `certifi` instala explicitamente o bundle Mozilla:

```powershell
python -m pip install certifi
python .\test_tor_dispatcher_https_cleanup_certifi.py
```

Isso é relevante em ambientes Windows nos quais o `curl.exe` usa Schannel e o Python usa um bundle CA diferente.

O teste com `certifi` envia `Connection: close`, lê a resposta até EOF, mantém o socket local aberto por seis segundos para observar a reserva e depois fecha o socket. Ele aguarda os contadores retornarem a zero por até 30 segundos.

## 5. Teste de ciclo de vida de circuito

Arquivo: `verify_tor_circuit_lifecycle.py`

Execute dentro do Dispatcher:

```powershell
Get-Content .\verify_tor_circuit_lifecycle.py -Raw |
    docker compose exec -T dispatcher python -
```

O container já recebe `TOR_CONTROL_PASSWORD` pelo Compose.

O script:

1. Conecta aos oito ControlPorts.
2. Captura os streams e circuitos existentes.
3. Abre uma sessão SOCKS CONNECT.
4. Identifica um stream novo com circuito associado.
5. Fecha o socket cliente.
6. Confirma que o stream desapareceu.
7. Confirma que o circuito desapareceu.
8. Confirma que os contadores ativos retornaram a zero.

O script é uma verificação de uma sessão. Não é um teste de carga nem uma prova de diversidade de exit IP.

## 6. Verificação PowerShell

```powershell
.\verify.ps1
```

Verifica prontidão parcial e uma saída HTTPS pela rede Tor usando `check.torproject.org`.

Ele não exige oito backends prontos. Para validar 8/8, consulte `/status` e conte os registros com `healthy=true` e `bootstrapped=true`.

## 7. Evidências registradas no ambiente de execução

Em 28/11/2026, foram compartilhados estes resultados de execução:

| Verificação | Resultado observado |
|---|---|
| `verify.ps1` | Prontidão e saída pelo Tor aprovadas |
| Concorrência SOCKS5 | 8/8 CONNECT concluídos e 8/8 nodes observados |
| Concorrência HTTPS com certifi | 8/8 HTTPS concluídos |
| Distribuição HTTPS | 8/8 nodes observados, um por node no pico informado |
| Limpeza de sessões HTTPS | Contadores retornaram a zero |
| Ciclo de vida de circuito | STREAM fechado, circuito fechado e contadores em zero |

No teste de ciclo de vida, a associação observada foi no `tor05`. O circuito já existia no processo antes de o teste observar o stream (`circuit_was_preexisting=true`). O teste confirmou que o circuito desapareceu depois do encerramento da sessão.

Essas evidências representam execuções pontuais no ambiente do mantenedor. Não são garantia de disponibilidade contínua nem substituem testes repetidos após alterações de código, imagem, versão Tor ou rede.

## 8. O que ainda não está validado

O conjunto atual não comprova:

- 40 sessões reais simultâneas;
- limite de cinco sessões por backend sob carga real prolongada;
- failover durante uma sessão ativa;
- recuperação de todos os tipos de falha do ControlPort;
- comportamento sob perda de rede prolongada;
- IPv6 ponta a ponta;
- ausência de vazamento DNS em todas as aplicações;
- diversidade de exit IP;
- taxa de sucesso de circuitos sob carga;
- fechamento de circuito em todos os estados de concorrência;
- benchmark de latência ou throughput;
- consumo máximo de memória e CPU;
- comportamento com várias réplicas do Dispatcher;
- segurança sob exposição em rede;
- compatibilidade com todas as versões futuras do Tor e Docker.

Não existe workflow CI no repositório atual. Os testes precisam ser executados manualmente.

## 9. Validação desta revisão documental

Na revisão do pacote enviado:

- `python -m compileall` passou para o código Python e os testes.
- 12 testes passaram nos módulos `test_protocol`, `test_pool`, `test_socks_dispatcher` e `test_api_server`.
- O YAML do `docker-compose.yml` foi carregado e apresentou os nove serviços e os oito volumes esperados.
- `sh -n tor/entrypoint.sh` passou sem erro.
- `tests/test_stem_api.py` não foi executado neste ambiente porque Stem não está instalado nele.
- O Docker CLI não está disponível neste ambiente de revisão. Por isso, não houve rebuild nem teste de integração do stack durante esta revisão.

O Dockerfile contém um smoke check dos imports Stem. O mantenedor também compartilhou anteriormente um build Docker bem-sucedido e os resultados de integração registrados na seção 7.

## 10. Critério de aprovação

Um resultado `PASS` deve ser interpretado dentro do escopo do teste que o produziu.

- Teste unitário aprovado: a lógica coberta passou com mocks ou servidores simulados.
- Teste SOCKS concorrente aprovado: as conexões de teste foram aceitas e distribuídas conforme as condições verificadas.
- Teste HTTPS aprovado: os clientes de teste completaram a negociação TLS e receberam resposta HTTP.
- Teste de ciclo de vida aprovado: a associação observada foi encerrada e os contadores retornaram a zero naquela execução.
- `verify.ps1` aprovado: ao menos um backend estava pronto e uma requisição de saída foi identificada como Tor.

Nenhum desses resultados, isoladamente ou em conjunto, constitui auditoria de anonimato, SLA ou garantia de IP exclusivo.
