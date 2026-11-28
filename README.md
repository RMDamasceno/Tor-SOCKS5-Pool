# Tor SOCKS5 Pool

Pool local de clientes Tor com Dispatcher SOCKS5, balanceamento por menor número de sessões ativas, isolamento por credenciais SOCKS, acompanhamento do ciclo de vida dos circuitos e API de monitoramento.

A solução é independente de aplicação, provedor, linguagem ou serviço consumidor. Qualquer cliente compatível com SOCKS5 TCP pode encaminhar conexões pelo endpoint local.

> **Limite de privacidade:** esta solução encaminha conexões SOCKS5 pelo Tor. Não é uma VPN, não intercepta automaticamente todo o tráfego do sistema, não garante anonimato e não garante um endereço IP de saída exclusivo por conexão.

## Funcionalidades

- Oito processos clientes Tor independentes, cada um em seu próprio container e volume de dados.
- Dispatcher Python assíncrono baseado em asyncio.
- Endpoint SOCKS5 local em 127.0.0.1:9050 no host.
- Seleção de backend por menor número de sessões ativas, com desempate round-robin.
- Limite configurado de cinco sessões ativas por backend.
- Capacidade teórica de até 40 sessões simultâneas com os oito backends saudáveis e uma instância do Dispatcher.
- Credenciais SOCKS aleatórias por conexão, encaminhadas aos clientes Tor por autenticação RFC 1929.
- IsolateSOCKSAuth e IsolateClientAddr na configuração Tor.
- Monitoramento de bootstrap, ControlPort e disponibilidade do SOCKSPort.
- Acompanhamento dos eventos Tor STREAM e CIRC.
- Solicitação de fechamento de circuito com CLOSECIRCUIT [circuit-id] IfUnused quando o último stream acompanhado encerra.
- API HTTP para health, readiness, status e métricas Prometheus.
- Falha fechada: sem backend elegível, o Dispatcher rejeita a conexão SOCKS em vez de abrir uma conexão direta.
- Scripts de operação e validação para Windows, Linux e macOS.

## Limites funcionais

- Não assegura oito IPs de saída distintos.
- Não força rotação de IP a cada requisição HTTP.
- Não garante que o Tor encerre um circuito enquanto ele ainda estiver em uso.
- Não implementa SOCKS5 BIND nem UDP ASSOCIATE.
- Não implementa proxy HTTP, inspeção TLS ou descriptografia HTTPS.
- Não distribui requisições HTTP individuais dentro de uma conexão SOCKS/TCP.
- Não oferece autenticação para clientes locais nem para a API HTTP.
- Não implementa fila, retry automático ou migração de uma sessão ativa para outro backend.
- Não aplica proxy transparente ao sistema operacional.
- Não oferece SLA, alta disponibilidade do Dispatcher ou garantia de latência.

Consulte [Garantias e limitações](docs/06-GARANTIAS-E-LIMITACOES.md) antes de interpretar os resultados de teste como garantias operacionais.

## Arquitetura

~~~mermaid
flowchart TB
    APP["Qualquer aplicação cliente<br/>com suporte a SOCKS5"]
    SOCKS["SOCKS5 Dispatcher<br/>127.0.0.1:9050"]
    API["API de estado<br/>127.0.0.1:9080"]
    POOL["Pool / least connections<br/>máximo 5 sessões por backend"]
    T1["Tor 01"]
    T2["Tor 02"]
    T3["Tor 03"]
    T4["Tor 04"]
    T5["Tor 05"]
    T6["Tor 06"]
    T7["Tor 07"]
    T8["Tor 08"]
    NET["Rede Tor"]

    APP --> SOCKS
    APP -. consulta .-> API
    SOCKS --> POOL
    POOL --> T1
    POOL --> T2
    POOL --> T3
    POOL --> T4
    POOL --> T5
    POOL --> T6
    POOL --> T7
    POOL --> T8
    T1 --> NET
    T2 --> NET
    T3 --> NET
    T4 --> NET
    T5 --> NET
    T6 --> NET
    T7 --> NET
    T8 --> NET
~~~

A topologia, os fluxos, os limites e os estados internos estão detalhados em [Arquitetura](docs/01-ARQUITETURA.md).

## Requisitos por sistema operacional

| Plataforma | Requisitos |
|---|---|
| Windows 10/11 | Docker Desktop com containers Linux, Docker Compose, PowerShell 5.1 ou 7 e curl.exe |
| Linux | Docker Engine, plugin Docker Compose, Bash, curl e Python 3.9 ou superior |
| macOS | Docker Desktop, Docker Compose, Bash, curl e Python 3.9 ou superior |

O Docker Engine precisa estar em execução e o usuário precisa ter permissão para acessá-lo. No Linux, isso normalmente exige associação ao grupo docker ou execução autorizada pelo administrador. No macOS, inicie o Docker Desktop antes de executar os scripts.

A solução não instala nem atualiza Docker automaticamente. Consulte [Plataformas Linux e macOS](docs/13-PLATAFORMAS-LINUX-MACOS.md) para requisitos, permissões e preparação.

## Instalação

### Windows PowerShell

Na pasta raiz do repositório:

~~~powershell
.\check-deps.ps1
.\setup.ps1
.\start.ps1
~~~

Os scripts usam o diretório do próprio projeto. Não exigem instalação em um caminho absoluto específico.

### Linux

Na raiz do repositório:

~~~bash
bash scripts/unix/check-deps.sh
bash scripts/unix/setup.sh
bash scripts/unix/start.sh
~~~

### macOS

Na raiz do repositório:

~~~bash
bash scripts/unix/check-deps.sh
bash scripts/unix/setup.sh
bash scripts/unix/start.sh
~~~

Os mesmos scripts Bash atendem Linux e macOS. O script de dependências identifica o sistema operacional e apresenta mensagens específicas para problemas comuns.

### O que setup faz

- Valida Docker CLI, Docker Engine, Docker Compose e ferramentas locais.
- Cria .env se ainda não existir.
- Gera TOR_CONTROL_PASSWORD com 48 bytes aleatórios.
- Restringe as permissões do .env em sistemas Unix.
- Valida a configuração final com docker compose config.
- Preserva um .env existente.

### O que start faz

- Valida dependências e configuração.
- Constrói as imagens.
- Inicia os oito clientes Tor e o Dispatcher.
- Aguarda a prontidão da API por até cinco minutos.
- Exibe o estado dos containers.

O bootstrap Tor depende da rede e pode levar alguns minutos. A condição Started não significa que o cliente Tor terminou o bootstrap.

## Operação diária

| Ação | Windows | Linux / macOS |
|---|---|---|
| Validar dependências | .\check-deps.ps1 | bash scripts/unix/check-deps.sh |
| Preparar configuração | .\setup.ps1 | bash scripts/unix/setup.sh |
| Iniciar | .\start.ps1 | bash scripts/unix/start.sh |
| Estado | .\status.ps1 | bash scripts/unix/status.sh |
| Validar saída Tor | .\verify.ps1 | bash scripts/unix/verify.sh |
| Logs | .\logs.ps1 | bash scripts/unix/logs.sh |
| Testes unitários | .\test.ps1 | bash scripts/unix/test.sh |
| Parar | .\stop.ps1 | bash scripts/unix/stop.sh |

Para remover também os volumes persistentes Tor, use explicitamente:

~~~powershell
.\stop.ps1 -RemoveVolumes
~~~

~~~bash
bash scripts/unix/stop.sh --volumes
~~~

A remoção dos volumes apaga o estado persistente dos clientes Tor. O comando padrão preserva esses volumes.

## Endpoints locais

| Serviço | Endereço no host | Finalidade |
|---|---|---|
| SOCKS5 | socks5h://127.0.0.1:9050 | Encaminhamento TCP pelo Tor |
| Health | http://127.0.0.1:9080/healthz | Processo da API ativo |
| Readiness | http://127.0.0.1:9080/readyz | Ao menos um backend pronto |
| Status | http://127.0.0.1:9080/status | Estado detalhado do pool |
| Metrics | http://127.0.0.1:9080/metrics | Métricas Prometheus |

Use socks5h quando o cliente oferecer essa forma. O sufixo h solicita que o hostname seja encaminhado ao proxy para resolução remota. Com socks5, algumas aplicações resolvem o nome localmente antes de abrir o túnel.

## Teste de uso independente

Com curl:

~~~bash
curl --proxy socks5h://127.0.0.1:9050 https://check.torproject.org/api/ip
~~~

No PowerShell:

~~~powershell
curl.exe --proxy socks5h://127.0.0.1:9050 https://check.torproject.org/api/ip
~~~

Uma resposta com IsTor igual a true confirma que aquela requisição saiu por um relay Tor. Isso não valida distribuição entre todos os oito backends.

Para aplicações que reconhecem variáveis de ambiente:

~~~bash
export ALL_PROXY='socks5h://127.0.0.1:9050'
~~~

No PowerShell:

~~~powershell
$env:ALL_PROXY = 'socks5h://127.0.0.1:9050'
~~~

O suporte a ALL_PROXY depende de cada cliente. Configure o proxy diretamente na aplicação quando ela não reconhecer essa variável.

## Documentação técnica

| Documento | Conteúdo |
|---|---|
| [01. Arquitetura](docs/01-ARQUITETURA.md) | Componentes, topologia, fluxo, seleção e capacidade |
| [02. Configuração](docs/02-CONFIGURACAO.md) | YAML, .env, Compose, portas e parâmetros |
| [03. Protocolo SOCKS5](docs/03-PROTOCOLO-SOCKS5.md) | Handshake, autenticação, CONNECT, DNS e respostas |
| [04. Ciclo de vida dos circuitos](docs/04-CICLO-DE-VIDA-DOS-CIRCUITOS.md) | Isolamento, eventos Stem, associação e fechamento |
| [05. API e métricas](docs/05-API-E-METRICAS.md) | Endpoints, respostas HTTP e indicadores |
| [06. Garantias e limitações](docs/06-GARANTIAS-E-LIMITACOES.md) | Contrato funcional e não garantias |
| [07. Operação](docs/07-OPERACAO.md) | Instalação e rotina operacional multiplataforma |
| [08. Segurança](docs/08-SEGURANCA.md) | Fronteiras de confiança e hardening |
| [09. Testes e validação](docs/09-TESTES-E-VALIDACAO.md) | Cobertura, comandos e evidências |
| [10. Solução de problemas](docs/10-SOLUCAO-DE-PROBLEMAS.md) | Diagnóstico por sintoma |
| [11. Desenvolvimento](docs/11-DESENVOLVIMENTO.md) | Organização do código e evolução |
| [12. Referência de arquivos](docs/12-REFERENCIA-DE-ARQUIVOS.md) | Responsabilidade de cada arquivo |
| [13. Plataformas Linux e macOS](docs/13-PLATAFORMAS-LINUX-MACOS.md) | Dependências, instalação e diferenças operacionais |
| [Changelog](CHANGELOG.md) | Histórico das alterações |

## Testes unitários

Com Docker:

~~~bash
docker compose run --rm --no-deps dispatcher python -m unittest discover -s /app/tests -v
~~~

Os testes de integração exigem o stack em execução. Consulte [Testes e validação](docs/09-TESTES-E-VALIDACAO.md).

## Segurança

As portas publicadas no host ficam vinculadas a 127.0.0.1. Não altere o bind do host para 0.0.0.0 sem implementar autenticação, controle de acesso e regras de firewall.

O SOCKS5 local não exige autenticação. Qualquer processo local com acesso ao loopback consegue solicitar conexões. A API também não possui autenticação.

O arquivo .env contém o segredo de controle em texto. Não o publique nem o compartilhe. Os ControlPorts não são publicados no host.

## Licença

O repositório ainda não contém um arquivo LICENSE. A ausência desse arquivo não concede permissão de redistribuição ou uso sob uma licença open source específica.
