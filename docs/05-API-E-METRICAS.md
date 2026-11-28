# 05. API e métricas

## 1. Endereço e exposição

Dentro do container:

- API: `0.0.0.0:8080`

No host Windows, pelo Compose:

- API: `127.0.0.1:9080`

A API não possui autenticação, TLS ou autorização por endpoint. A exposição no host fica limitada ao loopback pela configuração atual do Compose.

## 2. Endpoints

Todos os endpoints aceitam somente `GET`.

| Endpoint | HTTP | Significado |
|---|---:|---|
| `/` | 200 | API respondeu |
| `/healthz` | 200 | Processo HTTP está ativo |
| `/readyz` | 200 ou 503 | Ao menos um backend está pronto |
| `/status` | 200 ou 503 | Estado detalhado do pool |
| `/metrics` | 200 | Métricas em formato Prometheus |

### `/healthz`

Responde:

```json
{"status":"ok"}
```

Esse endpoint confirma que o servidor HTTP respondeu. Ele não exige que o pool Tor esteja pronto.

### `/readyz`

Quando pelo menos um backend estiver saudável e com bootstrap concluído:

```json
{"ready":true}
```

Quando nenhum backend estiver pronto, responde HTTP 503 e:

```json
{"ready":false}
```

A prontidão é parcial: um único backend pronto é suficiente. O endpoint não exige 8/8.

### `/status`

Exemplo estrutural:

```json
{
  "timestamp": 1795840000.0,
  "ready": true,
  "total_connections": 12,
  "failed_connections": 1,
  "max_connections_per_backend": 5,
  "backends": [
    {
      "name": "tor01",
      "host": "tor01",
      "healthy": true,
      "bootstrapped": true,
      "active_connections": 2,
      "max_connections": 5,
      "last_error": null
    }
  ]
}
```

O exemplo é ilustrativo. Valores e quantidade de backends refletem o estado do processo no momento da consulta.

Campos:

| Campo | Semântica |
|---|---|
| `timestamp` | Epoch Unix no instante de geração da resposta |
| `ready` | `true` quando ao menos um backend satisfaz a propriedade de prontidão |
| `total_connections` | Reservas de sessão atribuídas a backends desde o início do processo |
| `failed_connections` | Falhas contabilizadas pelo pool desde o início do processo |
| `max_connections_per_backend` | Limite configurado |
| `backends[].name` | Nome lógico do serviço Tor |
| `backends[].host` | Host Docker configurado |
| `backends[].healthy` | ControlPort conectado e SOCKSPort acessível por TCP no último ciclo de monitoramento |
| `backends[].bootstrapped` | Estado de bootstrap informado pelo ControlPort |
| `backends[].active_connections` | Reservas ativas mantidas pelo Dispatcher |
| `backends[].max_connections` | Limite por backend |
| `backends[].last_error` | Último erro do monitor, truncado pelo código |

Atenção: `healthy` e `bootstrapped` são campos distintos. A propriedade de prontidão usada pelo pool exige ambos.

Quando o pool não está pronto, `/status` responde HTTP 503 mesmo que devolva um corpo JSON com os dados disponíveis. Clientes PowerShell podem lançar exceção ao receber 503.

## 3. Métricas Prometheus

`GET /metrics` devolve texto no formato Prometheus 0.0.4.

Métricas implementadas:

| Métrica | Tipo | Semântica |
|---|---|---|
| `tor_dispatcher_backend_active_connections{backend="..."}` | Gauge | Reservas de sessões ativas por backend |
| `tor_dispatcher_backend_healthy{backend="..."}` | Gauge | Estado de conectividade do ControlPort e SOCKSPort |
| `tor_dispatcher_total_connections` | Counter | Sessões atribuídas a um backend desde o início do processo |
| `tor_dispatcher_failed_connections` | Counter | Falhas após alocação ou rejeições por ausência de backend |

### Semântica dos contadores

`total_connections` é incrementado em `TorPool.acquire()`. Isso ocorre depois que o Dispatcher validou a solicitação SOCKS e selecionou um backend. Não é um contador de todos os sockets TCP aceitos.

`failed_connections` é incrementado quando não há backend elegível ou quando uma sessão já alocada termina com `failed=True`. Erros de protocolo que acontecem antes da reserva do backend não entram necessariamente nesse contador.

`active_connections` conta reservas de sessão no pool, não circuitos Tor, streams HTTP, requests HTTP ou bytes transferidos.

Os contadores são mantidos em memória e reiniciam com o Dispatcher.

## 4. Métricas ausentes

A implementação atual não expõe:

- gauge específico de `bootstrapped`;
- latência de conexão;
- tempo de bootstrap;
- bytes transmitidos;
- duração das sessões;
- circuitos criados, reutilizados ou encerrados;
- tentativas de `CLOSECIRCUIT`;
- falhas de associação stream-circuito;
- taxa de erro por destino;
- métricas de CPU ou memória;
- métricas internas da rede Tor.

O estado de bootstrap está disponível em `/status`, mas não há uma série Prometheus própria para esse campo.

## 5. Exemplo PowerShell

```powershell
$ready = Invoke-RestMethod http://127.0.0.1:9080/readyz
$status = Invoke-RestMethod http://127.0.0.1:9080/status

$status.backends |
    Format-Table name, healthy, bootstrapped, active_connections, max_connections

Invoke-WebRequest http://127.0.0.1:9080/metrics
```

Contagem de backends prontos:

```powershell
$s = Invoke-RestMethod http://127.0.0.1:9080/status
@($s.backends | Where-Object { $_.healthy -and $_.bootstrapped }).Count
```

## 6. Uso com Prometheus

Exemplo de scrape local:

```yaml
scrape_configs:
  - job_name: tor-socks-dispatcher
    metrics_path: /metrics
    static_configs:
      - targets:
          - dispatcher:8080
```

Nesse exemplo, o Prometheus também precisa estar conectado à rede Docker `tor-net`, pois acessa o serviço pelo DNS interno do Compose. Se o Prometheus estiver fora do Docker, consulte `127.0.0.1:9080` a partir do host. Não abra a API para a LAN sem autenticação e regras de acesso.
