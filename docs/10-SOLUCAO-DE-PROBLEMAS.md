# 10. Solução de problemas

## 1. Primeira coleta de diagnóstico

Execute:

```powershell
docker compose ps
docker compose logs --tail 150 dispatcher
docker compose logs --tail 100 tor01
Invoke-RestMethod http://127.0.0.1:9080/healthz
```

Se a API responder, consulte:

```powershell
$s = Invoke-RestMethod http://127.0.0.1:9080/status
$s.backends | Format-Table name, healthy, bootstrapped, active_connections, max_connections, last_error
```

`/healthz` responde 200 mesmo quando o pool ainda não está pronto. Para prontidão, consulte `/readyz`.

## 2. `ready=false`

Causas possíveis:

- Tor ainda está em bootstrap;
- ControlPort não aceita conexão;
- senha de controle divergente;
- SOCKSPort não está ouvindo;
- DNS Docker não resolve o serviço;
- política SOCKS rejeita o IP do Dispatcher;
- rede Docker sem acesso de saída.

Diagnóstico:

```powershell
docker compose ps
docker compose logs --tail 200 tor01
docker compose logs --tail 200 dispatcher
```

Confira `last_error` em `/status`. Aguarde alguns minutos no primeiro bootstrap antes de concluir que existe falha permanente.

## 3. `ImportError: cannot import name 'EventType'`

O import correto usado pelo projeto é:

```python
from stem.control import Controller, EventType
```

O `Dockerfile` do Dispatcher executa um smoke check desse import durante o build.

Reconstrua:

```powershell
docker compose build dispatcher
docker compose up -d --no-deps --force-recreate dispatcher
```

## 4. `ValueError: Invalid IP address: tor01`

O Stem `Controller.from_port()` espera um endereço IP literal no argumento `address`. Ele não aceita o nome Docker diretamente.

O código atual resolve o hostname antes de chamar o Stem:

```python
socket.gethostbyname(host)
```

Se o erro voltar, confira se a imagem do Dispatcher foi reconstruída com o código atual:

```powershell
docker compose build dispatcher
docker compose up -d --no-deps --force-recreate dispatcher
```

## 5. `Denying socks connection from untrusted address`

O Tor rejeitou a origem da conexão SOCKS conforme `SocksPolicy`.

A configuração atual aceita loopback e a faixa `172.16.0.0/12`.

Confira a sub-rede da rede Compose:

```powershell
docker network inspect tor-proxy_tor-net
```

Se a sub-rede não estiver em `172.16.0.0/12`, ajuste `SocksPolicy` no `tor/entrypoint.sh` para a sub-rede privada correta, reconstrua as imagens Tor e recrie os containers.

Não remova a política de acesso sem definir uma regra substituta.

## 6. `TOR_CONTROL_PASSWORD` ausente ou inválida

O Dispatcher exige no mínimo 20 caracteres.

Confira se `.env` existe:

```powershell
Get-Item .env
```

Não publique seu conteúdo. Se o arquivo estiver ausente:

```powershell
.\setup.ps1
```

Se alterar a senha, recrie todos os Tor nodes e o Dispatcher para que todos recebam o mesmo valor.

## 7. `Invoke-RestMethod` retorna HTTP 503 em `/status`

Isso ocorre quando nenhum backend está pronto. O endpoint inclui o estado disponível no corpo, mas usa HTTP 503 enquanto `ready=false`.

Use `/healthz` para confirmar que a API HTTP está ativa e `/readyz` para conferir a prontidão do pool.

## 8. `verify.ps1` falha imediatamente após `docker compose up`

Os containers podem estar `Started` antes de o Tor concluir bootstrap.

Consulte `/status` em intervalos de cinco segundos. O healthcheck dos Tor containers verifica portas TCP, não o bootstrap completo.

## 9. Erro `CERTIFICATE_VERIFY_FAILED` em Python

O `curl.exe` no Windows usa Schannel e confia no repositório de certificados do Windows. O Python usa um bundle CA diferente.

Instale certifi:

```powershell
python -m pip install certifi
```

Execute:

```powershell
python .\test_tor_dispatcher_https_cleanup_certifi.py
```

O script cria o contexto TLS com `certifi.where()`. Não desative a validação de certificados.

## 10. HTTP 429 do destino

HTTP 429 é uma resposta do serviço de destino ou de sua camada de proteção.

O Dispatcher não remove limites de taxa. A saída Tor é compartilhada por outros usuários. Serviços aplicam limites por IP, conta, token, fingerprint, cookie ou padrão de tráfego.

Aumentar o número de containers Tor não garante uma saída diferente. Trate 429 na aplicação com backoff e respeito à política do serviço.

## 11. Erro `invalid duration`

Esse erro pertence ao endpoint de destino quando um parâmetro de duração excede o limite aceito pela API. Não é uma falha do protocolo SOCKS nem do balanceador.

Revise os parâmetros da chamada da aplicação.

## 12. `Socks5 proxy rejected connection - HostUnreachable`

Verifique:

1. `/status` e `last_error`;
2. disponibilidade dos oito serviços Tor;
3. logs do Tor selecionado;
4. conectividade de saída do Tor;
5. DNS e disponibilidade do destino;
6. se o destino aceita conexões pela rede Tor.

O Dispatcher não tenta outro backend automaticamente depois que uma sessão foi alocada e falhou.

## 13. Contadores ativos não retornam a zero

Confira se ainda existem clientes mantendo sockets abertos:

```powershell
$s = Invoke-RestMethod http://127.0.0.1:9080/status
$s.backends | Format-Table name, active_connections
```

Um túnel conta como ativo enquanto o handler não conclui as duas direções de cópia e a limpeza. Uma conexão ociosa ainda aberta pelo cliente continua ocupando uma reserva.

Feche os clientes de teste, aguarde a limpeza e consulte os logs.

## 14. Portas já em uso

Confira:

```powershell
Get-NetTCPConnection -LocalPort 9050,9080 -State Listen -ErrorAction SilentlyContinue
```

Se outro processo estiver usando as portas, pare o processo conflitante ou altere os mapeamentos do Compose e os endereços usados pelos testes.

## 15. Teste de circuito não encontra stream

O script precisa observar um stream novo e associá-lo a um circuito.

Verifique:

- se o CONNECT foi aceito;
- se os oito ControlPorts respondem;
- se a senha está correta;
- se os eventos Stem estão ativos;
- se outro tráfego concorrente dificulta a identificação;
- se o Tor concluiu a associação do stream ao circuito.

O teste procura um stream novo nos ControlPorts. Tráfego simultâneo fora do teste dificulta a identificação do stream correto.

## 16. Reinicialização preservando ou apagando estado

Preservar volumes:

```powershell
docker compose down
docker compose up -d
```

Apagar volumes:

```powershell
docker compose down -v
```

A segunda opção apaga o estado local persistente dos clientes Tor. Use-a somente quando a intenção for reinicializar também os dados de cada instância.
