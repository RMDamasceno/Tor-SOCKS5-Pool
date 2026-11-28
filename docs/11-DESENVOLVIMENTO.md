# 11. Desenvolvimento

## 1. Stack

| Camada | Tecnologia |
|---|---|
| Dispatcher | Python 3.12 |
| Concorrência | asyncio |
| Controle Tor | Stem 1.8.2 |
| Configuração | PyYAML 6.0.2 |
| Proxy | SOCKS5 sobre TCP |
| Containers | Docker |
| Orquestração local | Docker Compose |
| Tor | Pacote Debian no debian:bookworm-slim |
| Operação Windows | PowerShell 5.1 ou 7 |
| Operação Linux/macOS | Bash, curl e Python 3.9+ |

Dependências Python fixadas em dispatcher/requirements.txt:

~~~text
PyYAML==6.0.2
stem==1.8.2
~~~

## 2. Organização do código

| Arquivo | Responsabilidade |
|---|---|
| dispatcher/main.py | Inicialização, listeners e shutdown |
| dispatcher/config.py | Leitura do YAML e validação básica |
| dispatcher/pool.py | Backends, monitoramento, balanceamento e ciclo de vida de circuitos |
| dispatcher/protocol.py | Parsing e serialização SOCKS5 |
| dispatcher/socks_server.py | Handshake, autenticação upstream e túnel TCP |
| dispatcher/api_server.py | Health, readiness, status e métricas |
| scripts/unix/ | Scripts portáveis de operação Linux/macOS |
| scripts PowerShell na raiz | Scripts de operação Windows |

## 3. Modelo assíncrono

O servidor SOCKS usa asyncio.start_server(). Cada cliente recebe um handler assíncrono.

A reserva do backend ocorre sob asyncio.Lock, evitando que duas corrotinas do mesmo processo leiam o mesmo contador e excedam o limite durante a seleção.

O túnel cria duas tarefas de cópia independentes para preservar o tráfego nos dois sentidos e o half-close TCP.

O código não mantém um registro central de todas as tarefas de cliente para fazer drain completo no shutdown.

## 4. Stem e threads

Stem entrega eventos de controle por callbacks. O Dispatcher encaminha a atualização para o event loop usando call_soon_threadsafe().

Não atualize diretamente as estruturas assíncronas do pool a partir da thread de callback. Preserve o padrão de agendamento usado em _on_tor_event().

## 5. Alteração do protocolo

Ao alterar o parser:

1. Preserve a validação do campo VER.
2. Valide CMD, RSV e ATYP.
3. Leia exatamente o número de bytes do endereço e da porta.
4. Rejeite pacotes truncados e comprimentos inconsistentes.
5. Preserve os códigos de resposta SOCKS apropriados.
6. Adicione testes em tests/test_protocol.py.

O Dispatcher encaminha o pacote CONNECT original ao Tor depois de validar sua estrutura.

## 6. Alteração do pool

Ao alterar TorPool.acquire():

- preserve a atomicidade do incremento;
- preserve o limite por backend;
- não selecione backends sem bootstrap concluído;
- mantenha o desempate determinístico;
- teste o caso sem backend elegível;
- teste falha de conexão depois da reserva;
- garanta liberação no caminho finally.

Ao adicionar campos de estado, atualize BackendState.status(), /status, /metrics e a documentação.

## 7. Alteração do ciclo de circuito

Ao alterar a lógica de eventos:

- considere a ordem assíncrona de STREAM e CIRC;
- não encerre circuito enquanto houver streams acompanhados;
- mantenha IfUnused como proteção contra fechamento forçado;
- trate ControlPort indisponível;
- evite deixar mapas de associação sem limpeza;
- acrescente testes para eventos repetidos e fora de ordem;
- não interprete o retorno do comando como prova de que o circuito desapareceu; consulte o estado Tor quando a confirmação for necessária.

## 8. Construção das imagens

~~~bash
docker compose build dispatcher
docker compose build tor01 tor02 tor03 tor04 tor05 tor06 tor07 tor08
docker compose build
docker compose up -d --force-recreate
~~~

O Dockerfile do Dispatcher verifica a importação de Controller e EventType durante o build.

As imagens base não estão fixadas por digest. O pacote Tor é instalado pelo repositório Debian sem pin de versão explícito. A reprodução byte a byte de uma imagem não é garantida.

## 9. Testes durante desenvolvimento

~~~bash
docker compose run --rm --no-deps dispatcher python -m unittest discover -s /app/tests -v
python -m compileall -q dispatcher tests
~~~

Linux e macOS:

~~~bash
bash scripts/unix/check-deps.sh
bash scripts/unix/test.sh
~~~

Windows:

~~~powershell
.\check-deps.ps1
docker compose run --rm --no-deps dispatcher python -m unittest discover -s /app/tests -v
~~~

Os testes de integração precisam do stack ativo. Consulte docs/09-TESTES-E-VALIDACAO.md.

## 10. Configuração e hot reload

A configuração é lida na inicialização. Não existe endpoint ou sinal para recarregar YAML.

Mudanças em config/settings.yaml exigem rebuild do Dispatcher, pois o arquivo é copiado para a imagem.

## 11. Scripts de operação e dependências

Os scripts devem:

- resolver a raiz do projeto a partir da própria localização;
- falhar com mensagem objetiva quando uma dependência obrigatória estiver ausente;
- validar o acesso ao Docker Engine, não somente a presença do binário;
- verificar que Docker Compose está disponível;
- preservar .env existente;
- não instalar pacotes de sistema nem alterar permissões privilegiadas automaticamente;
- usar códigos de saída diferentes de zero em falhas;
- manter os mesmos nomes de ações nas três plataformas quando aplicável.

Ao adicionar uma dependência, atualize check-deps.ps1, scripts/unix/common.sh, docs/13-PLATAFORMAS-LINUX-MACOS.md e a matriz do README.

## 12. Lacunas para uma evolução de produção

A implementação atual não inclui:

- CI automatizado;
- testes de carga de 40 sessões;
- testes de falha injetada;
- fila de espera;
- retry ou failover transparente;
- drain completo no shutdown;
- autenticação de clientes;
- autenticação e TLS da API;
- métricas de latência, banda e circuitos;
- política de egress restritiva;
- fixação de imagens por digest;
- auditoria de segurança formal;
- versionamento formal por release.

Esses itens devem ser tratados como trabalho futuro, não como capacidades atuais.
