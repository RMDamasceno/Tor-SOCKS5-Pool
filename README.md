# Tor SOCKS5 Pool

Pool local de clientes Tor com um Dispatcher SOCKS5, balanceamento por menor número de sessões ativas, isolamento por credenciais SOCKS e acompanhamento do ciclo de vida de circuitos.

O projeto foi desenvolvido para Docker Desktop com containers Linux no Windows. O caminho de referência dos scripts PowerShell é `D:\Works\tor-proxy`.

> **Limite de privacidade:** esta solução encaminha conexões SOCKS5 pelo Tor. Ela não é uma VPN, não intercepta todo o tráfego do sistema, não garante anonimato e não garante um endereço IP de saída exclusivo por conexão.

## O que a implementação entrega

- Oito processos clientes Tor independentes, cada um em seu próprio container e volume de dados.
- Um Dispatcher Python assíncrono, baseado em `asyncio`.
- Uma entrada SOCKS5 local em `127.0.0.1:9050` no host.
- Seleção de backend por menor número de sessões ativas, com desempate round-robin.
- Limite configurado de cinco sessões ativas por backend.
- Capacidade teórica de até 40 sessões simultâneas quando os oito backends estiverem saudáveis e houver somente uma instância do Dispatcher.
- Credenciais SOCKS aleatórias por conexão cliente, encaminhadas ao Tor por autenticação RFC 1929.
- `IsolateSOCKSAuth` e `IsolateClientAddr` na configuração dos clientes Tor.
- Monitoramento de bootstrap, ControlPort e disponibilidade TCP do SOCKSPort.
- Acompanhamento dos eventos Tor `STREAM` e `CIRC`.
- Solicitação de fechamento de circuito com `CLOSECIRCUIT <id> IfUnused` quando o último stream acompanhado encerra.
- API HTTP local para saúde, prontidão, estado do pool e métricas Prometheus.
- Falha fechada: sem backend elegível, o Dispatcher rejeita a conexão SOCKS em vez de abrir uma conexão direta.

## O que não entrega

- Não assegura oito IPs de saída distintos.
- Não força rotação de IP a cada requisição HTTP.
- Não garante que o Tor encerre um circuito enquanto ele ainda estiver em uso.
- Não implementa SOCKS5 `BIND` nem `UDP ASSOCIATE`.
- Não implementa proxy HTTP, inspeção TLS ou descriptografia HTTPS.
- Não distribui requisições HTTP individuais dentro de uma conexão SOCKS/TCP.
- Não oferece autenticação para clientes locais nem para a API HTTP.
- Não implementa fila, retry automático ou migração de uma sessão ativa para outro backend.
- Não aplica proxy transparente ao sistema operacional.
- Não oferece SLA, alta disponibilidade do Dispatcher ou garantia de latência.

Leia [Garantias e limitações](docs/06-GARANTIAS-E-LIMITACOES.md) antes de interpretar os resultados como garantias operacionais.

## Arquitetura resumida

```mermaid
flowchart TB
    APP["Aplicação local<br/>FreeLLMAPI, curl ou outro cliente"]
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
```

A topologia, o fluxo de conexão, os limites e os estados internos estão detalhados em [Arquitetura](docs/01-ARQUITETURA.md).

## Requisitos

- Windows 11.
- Docker Desktop com containers Linux habilitados.
- Docker Compose v2.
- PowerShell 5.1 ou PowerShell 7.
- Acesso de saída à Internet para o bootstrap dos clientes Tor.
- Recomenda-se reservar pelo menos 4 GB de memória para o Docker. Esse valor é uma referência operacional, não um limite medido ou uma garantia de consumo.

## Instalação rápida

Extraia o projeto em `D:\Works\tor-proxy` e execute:

```powershell
Set-Location D:\Works\tor-proxy
.\setup.ps1
.\start.ps1
```

`setup.ps1` verifica o Docker e cria `.env` com uma senha aleatória para os ControlPorts, caso o arquivo ainda não exista. O script preserva um `.env` existente.

A inicialização dos clientes Tor costuma levar alguns minutos. Acompanhe:

```powershell
docker compose ps
docker compose logs -f dispatcher
docker compose logs -f tor01
```

Verifique o estado:

```powershell
.\status.ps1
.\verify.ps1
```

`verify.ps1` confirma que existe ao menos um backend pronto e realiza uma requisição de saída pelo Tor. Ele não comprova que os oito backends estão prontos. Para conferir todos:

```powershell
$s = Invoke-RestMethod http://127.0.0.1:9080/status
$s.backends | Format-Table name, healthy, bootstrapped, active_connections, max_connections
```

Consulte [Operação](docs/07-OPERACAO.md) para os procedimentos completos.

## Endereços locais

| Serviço | Endereço no host | Finalidade |
|---|---|---|
| SOCKS5 | `socks5h://127.0.0.1:9050` | Encaminhamento TCP pelo Tor |
| Health | `http://127.0.0.1:9080/healthz` | Processo da API ativo |
| Readiness | `http://127.0.0.1:9080/readyz` | Ao menos um backend pronto |
| Status | `http://127.0.0.1:9080/status` | Estado detalhado do pool |
| Metrics | `http://127.0.0.1:9080/metrics` | Métricas em formato Prometheus |

Use `socks5h://` quando o cliente oferecer essa forma. O sufixo `h` solicita que o hostname seja encaminhado ao proxy para resolução remota. Com `socks5://`, alguns clientes resolvem o nome localmente antes de abrir o túnel.

## Integração com FreeLLMAPI

Na configuração de proxy de saída do FreeLLMAPI:

| Campo | Valor |
|---|---|
| Enabled | `ON` |
| Mode | `forward` |
| Proxy URL | `socks5h://127.0.0.1:9050` |

Configure o proxy nos provedores que devem seguir pelo Tor. O endereço publicado pelo Compose fica vinculado ao loopback do host, não à interface LAN.

## Documentação técnica

| Documento | Conteúdo |
|---|---|
| [01. Arquitetura](docs/01-ARQUITETURA.md) | Componentes, topologia, fluxos, seleção e capacidade |
| [02. Configuração](docs/02-CONFIGURACAO.md) | YAML, `.env`, Docker Compose, portas e alteração de parâmetros |
| [03. Protocolo SOCKS5](docs/03-PROTOCOLO-SOCKS5.md) | Handshake, autenticação, CONNECT, DNS e códigos de resposta |
| [04. Ciclo de vida dos circuitos](docs/04-CICLO-DE-VIDA-DOS-CIRCUITOS.md) | Isolamento, eventos Stem, associação stream/circuito e fechamento |
| [05. API e métricas](docs/05-API-E-METRICAS.md) | Endpoints, respostas HTTP e semântica dos indicadores |
| [06. Garantias e limitações](docs/06-GARANTIAS-E-LIMITACOES.md) | O que o código assegura, o que depende do Tor e o que não oferece |
| [07. Operação](docs/07-OPERACAO.md) | Instalação, inicialização, parada, atualização e rotina operacional |
| [08. Segurança](docs/08-SEGURANCA.md) | Fronteiras de confiança, segredos, exposição de portas e riscos |
| [09. Testes e validação](docs/09-TESTES-E-VALIDACAO.md) | Testes unitários, integração, evidências e lacunas de cobertura |
| [10. Solução de problemas](docs/10-SOLUCAO-DE-PROBLEMAS.md) | Diagnóstico por sintoma, logs e correções |
| [11. Desenvolvimento](docs/11-DESENVOLVIMENTO.md) | Organização do código, dependências e evolução |
| [12. Referência de arquivos](docs/12-REFERENCIA-DE-ARQUIVOS.md) | Responsabilidade de cada arquivo do repositório |
| [Changelog](CHANGELOG.md) | Histórico das alterações documentadas |

## Testes unitários

Com Docker:

```powershell
docker compose run --rm --no-deps dispatcher python -m unittest discover -s /app/tests -v
```

Com Python local:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r .\dispatcher\requirements.txt
$env:PYTHONPATH = (Get-Location).Path
python -m unittest discover -s .\tests -v
```

Os testes de integração ficam na raiz do projeto. Eles exigem o stack em execução. Consulte [Testes e validação](docs/09-TESTES-E-VALIDACAO.md).

## Segurança e licença

Os listeners internos usam `0.0.0.0` dentro dos containers. O Compose publica SOCKS5 e API no host por `127.0.0.1`. Não altere o bind do host para `0.0.0.0` sem implementar autenticação, controle de acesso e regras de firewall.

O SOCKS5 local não exige autenticação. Qualquer processo local com acesso ao loopback consegue solicitar conexões. A API também não possui autenticação.

O repositório ainda não contém um arquivo `LICENSE`. A ausência desse arquivo não concede permissão de redistribuição ou uso sob uma licença open source específica.
